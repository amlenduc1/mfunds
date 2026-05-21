"""
Azure AI Search Service
Handles all interactions with Azure AI Search vector database
"""
import os
from typing import Dict, List, Optional, Any
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.models import VectorizedQuery
from openai import AzureOpenAI
from loguru import logger
from dotenv import load_dotenv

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


class AzureSearchService:
    """
    Service for interacting with Azure AI Search
    Single source of truth for all fund data
    """
    
    def __init__(self):
        """Initialize Azure Search and OpenAI clients"""
        if not all([AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_KEY, AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_KEY]):
            logger.warning("Azure Search configuration incomplete")
            self._initialized = False
            return
        
        try:
            # Initialize Search client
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
            # Use minimal parameters to avoid version conflicts
            try:
                self.openai_client = AzureOpenAI(
                    api_key=AZURE_OPENAI_KEY,
                    api_version=AZURE_OPENAI_API_VERSION,
                    azure_endpoint=AZURE_OPENAI_ENDPOINT,
                    http_client=None  # Avoid proxy configuration issues
                )
            except TypeError:
                # Fallback for older openai library versions
                self.openai_client = AzureOpenAI(
                    api_key=AZURE_OPENAI_KEY,
                    api_version=AZURE_OPENAI_API_VERSION,
                    azure_endpoint=AZURE_OPENAI_ENDPOINT
                )
            
            self._initialized = True
            logger.info(f"✅ Azure Search service initialized")
            logger.info(f"   Endpoint: {AZURE_SEARCH_ENDPOINT}")
            logger.info(f"   Index: {AZURE_SEARCH_INDEX_NAME}")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize Azure Search: {e}")
            logger.warning(f"⚠️  Azure Search will not be available - using SQLite fallback")
            self._initialized = False
            # Don't raise - allow app to start without Azure Search
    
    def is_healthy(self) -> bool:
        """Check if Azure Search service is healthy"""
        if not self._initialized:
            return False
        
        try:
            # Try to get index stats
            stats = self.index_client.get_index(AZURE_SEARCH_INDEX_NAME)
            return True
        except:
            return False
    
    async def list_funds(
        self,
        category: Optional[str] = None,
        amc: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        List funds from Azure AI Search with optional filtering
        
        Args:
            category: Filter by category
            amc: Filter by AMC
            limit: Maximum results to return
            
        Returns:
            List of fund dictionaries
        """
        try:
            # Build filter expression
            filters = []
            if category:
                filters.append(f"category eq '{category}'")
            if amc:
                filters.append(f"amc eq '{amc}'")
            
            filter_expr = " and ".join(filters) if filters else None
            
            # Search
            results = self.search_client.search(
                search_text="*",
                filter=filter_expr,
                top=limit,
                select=["scheme_code", "scheme_name", "amc", "category", "aum", "expense_ratio", "return_1y", "return_3y", "return_5y"]
            )
            
            funds = [dict(result) for result in results]
            logger.info(f"Found {len(funds)} funds (category={category}, amc={amc})")
            
            return funds
            
        except Exception as e:
            logger.error(f"Error listing funds: {e}")
            return []
    
    async def search_funds(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        amc: Optional[str] = None,
        min_return_1y: Optional[float] = None,
        max_expense_ratio: Optional[float] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Semantic search across funds using vector embeddings
        
        Args:
            query: Search query (semantic search)
            category: Filter by category
            amc: Filter by AMC
            min_return_1y: Minimum 1-year return
            max_expense_ratio: Maximum expense ratio
            limit: Maximum results
            
        Returns:
            List of matching funds
        """
        try:
            # Build filter
            filters = []
            if category:
                filters.append(f"category eq '{category}'")
            if amc:
                filters.append(f"amc eq '{amc}'")
            if min_return_1y is not None:
                filters.append(f"return_1y ge {min_return_1y}")
            if max_expense_ratio is not None:
                filters.append(f"expense_ratio le {max_expense_ratio}")
            
            filter_expr = " and ".join(filters) if filters else None
            
            if query:
                # Generate embedding for query
                embedding = self._get_embedding(query)
                
                # Vector search
                vector_query = VectorizedQuery(
                    vector=embedding,
                    k_nearest_neighbors=limit,
                    fields="content_vector"
                )
                
                results = self.search_client.search(
                    search_text=query,
                    vector_queries=[vector_query],
                    filter=filter_expr,
                    top=limit,
                    select=["scheme_code", "scheme_name", "amc", "category", "aum", "expense_ratio", "return_1y", "holdings_text", "sectors_text"]
                )
            else:
                # Simple search without vector
                results = self.search_client.search(
                    search_text="*",
                    filter=filter_expr,
                    top=limit
                )
            
            funds = [dict(result) for result in results]
            logger.info(f"Search found {len(funds)} funds (query='{query}')")
            
            return funds
            
        except Exception as e:
            logger.error(f"Search error: {e}")
            return []
    
    async def get_fund_by_code(self, scheme_code: str) -> Optional[Dict[str, Any]]:
        """
        Get fund details by scheme code from Azure Search
        
        Args:
            scheme_code: Fund scheme code
            
        Returns:
            Fund details or None
        """
        try:
            result = self.search_client.get_document(key=scheme_code)
            return dict(result)
        except Exception as e:
            logger.warning(f"Fund {scheme_code} not found in Azure Search: {e}")
            return None
    
    async def bulk_update(self, funds: List[Dict[str, Any]]) -> int:
        """
        Bulk update funds in Azure AI Search
        
        Args:
            funds: List of fund dictionaries
            
        Returns:
            Number of successfully updated funds
        """
        try:
            logger.info(f"Bulk updating {len(funds)} funds to Azure Search")
            
            documents = []
            for fund in funds:
                # Prepare document for search index
                doc = self._prepare_search_document(fund)
                documents.append(doc)
            
            # Upload in batches of 100
            batch_size = 100
            success_count = 0
            
            for i in range(0, len(documents), batch_size):
                batch = documents[i:i + batch_size]
                result = self.search_client.upload_documents(documents=batch)
                
                # Count successes
                success_count += sum(1 for r in result if r.succeeded)
            
            logger.info(f"✅ Bulk update complete: {success_count}/{len(funds)} succeeded")
            return success_count
            
        except Exception as e:
            logger.error(f"Bulk update error: {e}")
            return 0
    
    async def get_index_stats(self) -> Dict[str, Any]:
        """
        Get Azure Search index statistics
        
        Returns:
            Dictionary with index stats
        """
        try:
            index = self.index_client.get_index(AZURE_SEARCH_INDEX_NAME)
            
            # Get document count
            results = self.search_client.search(search_text="*", include_total_count=True)
            doc_count = results.get_count()
            
            return {
                "index_name": index.name,
                "document_count": doc_count,
                "last_updated": None  # Would need to track this separately
            }
            
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            return {
                "index_name": AZURE_SEARCH_INDEX_NAME,
                "document_count": 0,
                "error": str(e)
            }
    
    async def get_all_categories(self) -> List[str]:
        """Get list of all unique fund categories"""
        try:
            # Use facets to get unique categories
            results = self.search_client.search(
                search_text="*",
                facets=["category"],
                top=0
            )
            
            categories = []
            if results.get_facets():
                category_facets = results.get_facets().get("category", [])
                categories = [facet["value"] for facet in category_facets]
            
            return sorted(categories)
            
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return []
    
    async def get_all_amcs(self) -> List[str]:
        """Get list of all unique AMCs"""
        try:
            # Use facets to get unique AMCs
            results = self.search_client.search(
                search_text="*",
                facets=["amc"],
                top=0
            )
            
            amcs = []
            if results.get_facets():
                amc_facets = results.get_facets().get("amc", [])
                amcs = [facet["value"] for facet in amc_facets]
            
            return sorted(amcs)
            
        except Exception as e:
            logger.error(f"Error getting AMCs: {e}")
            return []
    
    def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for text using Azure OpenAI
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        try:
            response = self.openai_client.embeddings.create(
                input=text,
                model=AZURE_OPENAI_EMBEDDING_DEPLOYMENT
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            return []
    
    def _prepare_search_document(self, fund: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare fund data for Azure Search index
        
        Args:
            fund: Fund dictionary from Yahoo Finance
            
        Returns:
            Document formatted for Azure Search
        """
        # Build content text for embedding
        content_parts = [
            f"Fund: {fund.get('scheme_name', '')}",
            f"AMC: {fund.get('amc', '')}",
            f"Category: {fund.get('category', '')}"
        ]
        
        # Add holdings text
        if fund.get('holdings'):
            holdings_text = ", ".join([h.get('stock_name', '') for h in fund['holdings'][:20]])
            content_parts.append(f"Holdings: {holdings_text}")
        
        # Add sectors
        if fund.get('sectors'):
            sectors_text = ", ".join([f"{k}: {v}%" for k, v in fund['sectors'].items()])
            content_parts.append(f"Sectors: {sectors_text}")
        
        content = ". ".join(content_parts)
        
        # Generate embedding
        content_vector = self._get_embedding(content)
        
        # Prepare document
        doc = {
            "id": fund.get('scheme_code'),
            "scheme_code": fund.get('scheme_code'),
            "scheme_name": fund.get('scheme_name'),
            "amc": fund.get('amc'),
            "category": fund.get('category'),
            "aum": float(fund.get('aum', 0) or 0),
            "expense_ratio": float(fund.get('expense_ratio', 0) or 0),
            "return_1y": float(fund.get('return_1y', 0) or 0),
            "return_3y": float(fund.get('return_3y', 0) or 0),
            "return_5y": float(fund.get('return_5y', 0) or 0),
            "holdings_text": holdings_text if fund.get('holdings') else "",
            "sectors_text": sectors_text if fund.get('sectors') else "",
            "content": content,
            "content_vector": content_vector,
            "last_updated": fund.get('last_updated', '')
        }
        
        return doc
