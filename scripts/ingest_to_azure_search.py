"""
Ingest Yahoo Finance mutual fund data into Azure AI Search as vector embeddings
This enables semantic search and RAG (Retrieval-Augmented Generation) for Foundry agents
"""
import os
import sys
from pathlib import Path
from typing import List, Dict, Any
import json
from datetime import datetime

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    SimpleField,
    SearchableField
)
from openai import AzureOpenAI
from loguru import logger
from dotenv import load_dotenv

from src.data_ingestion.yahoo_finance_client import YahooFinanceClient
from src.database.queries import DatabaseQueries

# Load environment variables
load_dotenv("c:\\source\\mfunds\\.env.azure")

# Configuration
AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "mfunds-holdings")

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY")
AZURE_OPENAI_EMBEDDING_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview")

# Vector dimensions for text-embedding-3-small (cost-optimized)
VECTOR_DIMENSIONS = 1536


class AzureSearchIngestion:
    """Handles ingestion of mutual fund data into Azure AI Search"""
    
    def __init__(self):
        """Initialize Azure Search and OpenAI clients"""
        if not all([AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_KEY, AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_KEY]):
            raise ValueError(
                "Missing required environment variables. "
                "Run azure-search-setup.ps1 first to provision resources."
            )
        
        self.search_credential = AzureKeyCredential(AZURE_SEARCH_KEY)
        self.index_client = SearchIndexClient(
            endpoint=AZURE_SEARCH_ENDPOINT,
            credential=self.search_credential
        )
        self.search_client = SearchClient(
            endpoint=AZURE_SEARCH_ENDPOINT,
            index_name=AZURE_SEARCH_INDEX_NAME,
            credential=self.search_credential
        )
        
        # Initialize OpenAI client for embeddings
        self.openai_client = AzureOpenAI(
            api_key=AZURE_OPENAI_KEY,
            api_version=AZURE_OPENAI_API_VERSION,
            azure_endpoint=AZURE_OPENAI_ENDPOINT
        )
        
        self.yahoo_client = YahooFinanceClient()
        self.db = DatabaseQueries()
        
    def create_index(self):
        """Create or update Azure AI Search index with vector search capabilities"""
        logger.info(f"📊 Creating/updating index: {AZURE_SEARCH_INDEX_NAME}")
        
        # Define the index schema
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
            SearchableField(name="scheme_code", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SearchableField(name="scheme_name", type=SearchFieldDataType.String, searchable=True),
            SearchableField(name="amc", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SearchableField(name="category", type=SearchFieldDataType.String, filterable=True, facetable=True),
            
            # Fund characteristics
            SimpleField(name="nav", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="nav_date", type=SearchFieldDataType.String, filterable=True, sortable=True),
            SimpleField(name="aum", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="expense_ratio", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="return_1y", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="return_3y", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="return_5y", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            
            # Advanced performance metrics
            SimpleField(name="sharpe_ratio", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="alpha", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="beta", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            SimpleField(name="volatility", type=SearchFieldDataType.Double, filterable=True, sortable=True),
            
            # Holdings data
            SearchableField(name="holdings_text", type=SearchFieldDataType.String, searchable=True),
            SearchableField(name="sectors_text", type=SearchFieldDataType.String, searchable=True),
            
            # Combined text for semantic search
            SearchableField(name="content", type=SearchFieldDataType.String, searchable=True),
            
            # Vector embedding for semantic search
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=VECTOR_DIMENSIONS,
                vector_search_profile_name="default-vector-profile"
            ),
            
            # Metadata
            SimpleField(name="last_updated", type=SearchFieldDataType.DateTimeOffset, filterable=True, sortable=True),
        ]
        
        # Configure vector search
        vector_search = VectorSearch(
            profiles=[
                VectorSearchProfile(
                    name="default-vector-profile",
                    algorithm_configuration_name="hnsw-config"
                )
            ],
            algorithms=[
                HnswAlgorithmConfiguration(name="hnsw-config")
            ]
        )
        
        # Create the index
        index = SearchIndex(
            name=AZURE_SEARCH_INDEX_NAME,
            fields=fields,
            vector_search=vector_search
        )
        
        result = self.index_client.create_or_update_index(index)
        logger.info(f"✅ Index created/updated: {result.name}")
        
    def generate_embedding(self, text: str) -> List[float]:
        """Generate vector embedding for text using Azure OpenAI"""
        try:
            response = self.openai_client.embeddings.create(
                model=AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"❌ Error generating embedding: {e}")
            return [0.0] * VECTOR_DIMENSIONS  # Return zero vector on error
    
    def prepare_fund_document(self, fund_info: Dict[str, Any], holdings: List[Dict], sectors: List[Dict]) -> Dict[str, Any]:
        """Prepare a fund document for indexing with embeddings"""
        
        # Format holdings as text
        holdings_text = ""
        if holdings:
            holdings_list = [
                f"{h['stock_name']}: {h['weightage']:.2f}%" 
                for h in holdings[:10]  # Top 10 holdings
            ]
            holdings_text = ", ".join(holdings_list)
        
        # Format sectors as text
        sectors_text = ""
        if sectors:
            sectors_list = [
                f"{s['sector']}: {s['weightage']:.2f}%" 
                for s in sectors
            ]
            sectors_text = ", ".join(sectors_list)
        
        # Create comprehensive content for semantic search
        content_parts = [
            f"Fund: {fund_info['scheme_name']}",
            f"AMC: {fund_info['amc']}",
            f"Category: {fund_info['category']}",
        ]
        
        if fund_info.get('aum'):
            content_parts.append(f"AUM: ₹{fund_info['aum']:.0f} Cr")
        if fund_info.get('expense_ratio'):
            content_parts.append(f"Expense Ratio: {fund_info['expense_ratio']:.2f}%")
        if fund_info.get('sharpe_ratio'):
            content_parts.append(f"Sharpe Ratio: {fund_info['sharpe_ratio']:.2f}")
        if fund_info.get('alpha'):
            content_parts.append(f"Alpha: {fund_info['alpha']:.2f}")
        if holdings_text:
            content_parts.append(f"Top Holdings: {holdings_text}")
        if sectors_text:
            content_parts.append(f"Sector Allocation: {sectors_text}")
        
        content = ". ".join(content_parts)
        
        # Generate vector embedding
        content_vector = self.generate_embedding(content)
        
        # Create document
        doc = {
            "id": fund_info['scheme_code'],
            "scheme_code": fund_info['scheme_code'],
            "scheme_name": fund_info['scheme_name'],
            "amc": fund_info['amc'],
            "category": fund_info['category'],
            "aum": float(fund_info.get('aum', 0) or 0),
            "expense_ratio": float(fund_info.get('expense_ratio', 0) or 0),
            "return_1y": float(fund_info.get('return_1y', 0) or 0),
            "return_3y": float(fund_info.get('return_3y', 0) or 0),
            "return_5y": float(fund_info.get('return_5y', 0) or 0),
            "sharpe_ratio": float(fund_info.get('sharpe_ratio', 0) or 0),
            "alpha": float(fund_info.get('alpha', 0) or 0),
            "beta": float(fund_info.get('beta', 0) or 0),
            "volatility": float(fund_info.get('volatility', 0) or 0),
            "holdings_text": holdings_text,
            "sectors_text": sectors_text,
            "content": content,
            "content_vector": content_vector,
            "last_updated": datetime.utcnow().isoformat() + "Z"
        }
        
        return doc
    
    def ingest_fund(self, scheme_code: str) -> bool:
        """Ingest a single fund into Azure AI Search"""
        try:
            logger.info(f"📥 Ingesting fund: {scheme_code}")
            
            # Get fund info from database
            fund_info = self.db.get_fund_by_code(scheme_code)
            if not fund_info:
                logger.warning(f"⚠️  Fund {scheme_code} not found in database")
                return False
            
            # Get holdings and sectors
            holdings = self.db.get_holdings(scheme_code)
            sectors = self.db.get_sector_allocation(scheme_code)
            
            # Prepare document
            document = self.prepare_fund_document(fund_info, holdings, sectors)
            
            # Upload to Azure Search
            result = self.search_client.upload_documents(documents=[document])
            
            if result[0].succeeded:
                logger.info(f"✅ Successfully ingested: {fund_info['scheme_name']}")
                return True
            else:
                logger.error(f"❌ Failed to ingest {scheme_code}: {result[0].error_message}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error ingesting fund {scheme_code}: {e}")
            return False
    
    def ingest_all_funds(self, batch_size: int = 10):
        """Ingest all funds from database into Azure AI Search"""
        logger.info("🚀 Starting bulk ingestion...")
        
        # Get all funds from database
        all_funds = self.db.get_all_funds()
        logger.info(f"📊 Found {len(all_funds)} funds in database")
        
        success_count = 0
        error_count = 0
        
        for i, fund in enumerate(all_funds, 1):
            scheme_code = fund['scheme_code']
            logger.info(f"[{i}/{len(all_funds)}] Processing {scheme_code}")
            
            if self.ingest_fund(scheme_code):
                success_count += 1
            else:
                error_count += 1
            
            # Progress update every 10 funds
            if i % 10 == 0:
                logger.info(f"Progress: {i}/{len(all_funds)} | Success: {success_count} | Errors: {error_count}")
        
        logger.info(f"\n✅ Ingestion complete!")
        logger.info(f"   Total: {len(all_funds)}")
        logger.info(f"   Success: {success_count}")
        logger.info(f"   Errors: {error_count}")


def main():
    """Main execution"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Ingest mutual fund data into Azure AI Search")
    parser.add_argument("--create-index", action="store_true", help="Create or update the search index")
    parser.add_argument("--scheme-code", type=str, help="Ingest a specific fund by scheme code")
    parser.add_argument("--all", action="store_true", help="Ingest all funds from database")
    
    args = parser.parse_args()
    
    ingestion = AzureSearchIngestion()
    
    if args.create_index:
        ingestion.create_index()
    
    if args.scheme_code:
        ingestion.ingest_fund(args.scheme_code)
    
    if args.all:
        ingestion.ingest_all_funds()
    
    if not any([args.create_index, args.scheme_code, args.all]):
        logger.info("ℹ️  No action specified. Use --help for options")
        logger.info("\nQuick start:")
        logger.info("  1. python scripts/ingest_to_azure_search.py --create-index")
        logger.info("  2. python scripts/ingest_to_azure_search.py --all")


if __name__ == "__main__":
    main()
