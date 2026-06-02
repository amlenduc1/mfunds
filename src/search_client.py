"""
Azure AI Search Client - Single Source of Truth
Provides fund search and discovery across the application
"""
import os
from typing import List, Dict, Optional
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from loguru import logger
from dotenv import load_dotenv

load_dotenv(".env.azure")


class AzureSearchClient:
    """Centralized Azure AI Search client for fund discovery"""
    
    def __init__(self):
        """Initialize Azure AI Search client"""
        self.endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        self.key = os.getenv("AZURE_SEARCH_KEY")
        self.index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "mfunds-holdings")
        
        if not self.endpoint or not self.key:
            raise ValueError(
                "Missing Azure AI Search credentials. "
                "Check AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_KEY in .env.azure"
            )
        
        self.client = SearchClient(
            endpoint=self.endpoint,
            index_name=self.index_name,
            credential=AzureKeyCredential(self.key)
        )
        
        logger.info(f"✅ Azure AI Search client initialized: {self.index_name}")
    
    def search_funds(
        self, 
        query: str = "*", 
        filters: Optional[str] = None,
        top: int = 50,
        order_by: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        Search for mutual funds
        
        Args:
            query: Search query (use "*" for all)
            filters: OData filter expression (e.g., "category eq 'Equity'")
            top: Number of results to return
            order_by: List of fields to sort by (e.g., ["aum desc"])
        
        Returns:
            List of fund documents
        """
        try:
            results = self.client.search(
                search_text=query,
                filter=filters,
                top=top,
                order_by=order_by,
                select=[
                    "scheme_code", "scheme_name", "amc", "category",
                    "nav", "nav_date", "aum", "expense_ratio", 
                    "return_1y", "return_3y", "return_5y",
                    "holdings_text", "sectors_text"
                ]
            )
            
            return [dict(result) for result in results]
        
        except Exception as e:
            logger.error(f"Search error: {e}")
            return []
    
    def get_all_funds(self, top: int = 5000) -> List[Dict]:
        """Get all funds from the index"""
        return self.search_funds(query="*", top=top)
    
    def search_by_name(self, name: str, top: int = 20) -> List[Dict]:
        """Search funds by name"""
        return self.search_funds(query=name, top=top)
    
    def search_by_amc(self, amc: str, top: int = 100) -> List[Dict]:
        """Get all funds from a specific AMC"""
        return self.search_funds(
            query="*",
            filters=f"amc eq '{amc}'",
            top=top
        )
    
    def search_by_category(self, category: str, top: int = 100) -> List[Dict]:
        """Get all funds in a specific category"""
        return self.search_funds(
            query="*",
            filters=f"category eq '{category}'",
            top=top,
            order_by=["aum desc"]
        )
    
    def get_fund_by_code(self, scheme_code: str) -> Optional[Dict]:
        """Get a specific fund by scheme code"""
        try:
            result = self.client.get_document(key=scheme_code)
            return dict(result)
        except Exception as e:
            logger.warning(f"Fund {scheme_code} not found: {e}")
            return None
    
    def get_top_funds_by_aum(self, top: int = 50, category: Optional[str] = None) -> List[Dict]:
        """Get top funds by AUM, optionally filtered by category"""
        filters = f"category eq '{category}'" if category else None
        return self.search_funds(
            query="*",
            filters=filters,
            top=top,
            order_by=["aum desc"]
        )
    
    def get_top_performers(
        self, 
        metric: str = "return_1y",
        top: int = 20,
        category: Optional[str] = None
    ) -> List[Dict]:
        """
        Get top performing funds by returns
        
        Args:
            metric: "return_1y", "return_3y", or "return_5y"
            top: Number of results
            category: Optional category filter
        """
        filters = f"category eq '{category}'" if category else None
        return self.search_funds(
            query="*",
            filters=filters,
            top=top,
            order_by=[f"{metric} desc"]
        )
    
    def get_categories(self) -> List[str]:
        """Get list of all unique categories"""
        # Search with faceting would be ideal, but for now get all and dedupe
        results = self.search_funds(query="*", top=5000)
        categories = sorted(set(r.get("category", "Unknown") for r in results if r.get("category")))
        return categories
    
    def get_amcs(self) -> List[str]:
        """Get list of all unique AMCs"""
        results = self.search_funds(query="*", top=5000)
        amcs = sorted(set(r.get("amc", "Unknown") for r in results if r.get("amc")))
        return amcs
    
    def semantic_search(self, query: str, top: int = 10) -> List[Dict]:
        """
        Semantic search using vector embeddings
        Best for natural language queries like "best small cap funds with low expense ratio"
        """
        try:
            results = self.client.search(
                search_text=query,
                query_type="semantic",
                top=top,
                select=[
                    "scheme_code", "scheme_name", "amc", "category",
                    "aum", "expense_ratio", "return_1y", "return_3y", "return_5y",
                    "holdings_text", "sectors_text", "content"
                ]
            )
            
            return [dict(result) for result in results]
        
        except Exception as e:
            logger.warning(f"Semantic search not available, falling back to text search: {e}")
            return self.search_funds(query=query, top=top)


# Singleton instance
_search_client = None

def get_search_client() -> AzureSearchClient:
    """Get or create the singleton search client"""
    global _search_client
    if _search_client is None:
        _search_client = AzureSearchClient()
    return _search_client
