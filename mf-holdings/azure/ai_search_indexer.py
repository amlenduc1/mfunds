"""
Azure AI Search Indexer for Holdings
Creates and manages holdings search index
"""
import os
from typing import List, Dict, Optional
from datetime import datetime
from loguru import logger

try:
    from azure.search.documents import SearchClient
    from azure.search.documents.indexes import SearchIndexClient
    from azure.search.documents.indexes.models import (
        SearchIndex,
        SimpleField,
        SearchableField,
        SearchFieldDataType,
        ComplexField
    )
    from azure.core.credentials import AzureKeyCredential
    from azure.core.exceptions import ResourceNotFoundError
    AZURE_SEARCH_AVAILABLE = True
except ImportError:
    AZURE_SEARCH_AVAILABLE = False
    logger.warning("⚠️  Azure Search SDK not installed. Run: pip install azure-search-documents")


class HoldingsSearchIndexer:
    """Manage Azure AI Search index for holdings"""
    
    def __init__(
        self,
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
        index_name: str = "mfunds-holdings-detailed"
    ):
        """
        Args:
            endpoint: Azure Search endpoint
            api_key: Azure Search admin API key
            index_name: Name of the holdings index
        """
        if not AZURE_SEARCH_AVAILABLE:
            raise ImportError("Azure Search SDK not available")
        
        self.endpoint = endpoint or os.getenv("AZURE_SEARCH_ENDPOINT")
        self.api_key = api_key or os.getenv("AZURE_SEARCH_API_KEY")
        self.index_name = index_name
        
        if not self.endpoint or not self.api_key:
            raise ValueError("Azure Search endpoint and API key required")
        
        # Initialize clients
        credential = AzureKeyCredential(self.api_key)
        
        self.index_client = SearchIndexClient(
            endpoint=self.endpoint,
            credential=credential
        )
        
        self.search_client = SearchClient(
            endpoint=self.endpoint,
            index_name=self.index_name,
            credential=credential
        )
    
    def create_index(self, delete_existing: bool = False) -> bool:
        """
        Create holdings search index
        
        Args:
            delete_existing: Delete and recreate if exists
        
        Returns:
            True if successful
        """
        try:
            # Delete existing if requested
            if delete_existing:
                try:
                    self.index_client.delete_index(self.index_name)
                    logger.info(f"🗑️  Deleted existing index: {self.index_name}")
                except ResourceNotFoundError:
                    pass
            
            # Define index schema
            fields = [
                SimpleField(
                    name="id",
                    type=SearchFieldDataType.String,
                    key=True,
                    filterable=True
                ),
                SimpleField(
                    name="amc",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    facetable=True
                ),
                SimpleField(
                    name="amc_code",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    facetable=True
                ),
                SearchableField(
                    name="scheme_name",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="scheme_code",
                    type=SearchFieldDataType.String,
                    filterable=True
                ),
                SimpleField(
                    name="report_date",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    sortable=True
                ),
                SearchableField(
                    name="security_name",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="isin",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    facetable=True
                ),
                SearchableField(
                    name="sector",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    facetable=True
                ),
                SimpleField(
                    name="asset_type",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    facetable=True
                ),
                SimpleField(
                    name="quantity",
                    type=SearchFieldDataType.Double,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="market_value",
                    type=SearchFieldDataType.Double,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="weight_pct",
                    type=SearchFieldDataType.Double,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="data_quality_score",
                    type=SearchFieldDataType.Double,
                    filterable=True,
                    sortable=True
                ),
                SimpleField(
                    name="created_at",
                    type=SearchFieldDataType.String,
                    filterable=True,
                    sortable=True
                )
            ]
            
            # Create index
            index = SearchIndex(
                name=self.index_name,
                fields=fields
            )
            
            self.index_client.create_or_update_index(index)
            logger.success(f"✅ Created search index: {self.index_name}")
            
            return True
        
        except Exception as e:
            logger.error(f"❌ Error creating index: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return False
    
    def index_holdings(
        self,
        holdings: List[Dict],
        batch_size: int = 1000
    ) -> Dict[str, int]:
        """
        Index holdings in batches
        
        Args:
            holdings: List of holdings dicts
            batch_size: Number of documents per batch
        
        Returns:
            Dict with success/failure counts
        """
        results = {
            'total': len(holdings),
            'success': 0,
            'failed': 0
        }
        
        try:
            # Process in batches
            for i in range(0, len(holdings), batch_size):
                batch = holdings[i:i + batch_size]
                
                try:
                    # Upload batch
                    upload_results = self.search_client.upload_documents(documents=batch)
                    
                    # Count successes and failures
                    for result in upload_results:
                        if result.succeeded:
                            results['success'] += 1
                        else:
                            results['failed'] += 1
                            logger.warning(f"⚠️  Failed to index document: {result.key}")
                    
                    logger.info(f"   Indexed batch {i//batch_size + 1}: {len(batch)} holdings")
                
                except Exception as e:
                    logger.error(f"❌ Error indexing batch {i//batch_size + 1}: {e}")
                    results['failed'] += len(batch)
            
            logger.success(
                f"✅ Indexing complete: {results['success']} succeeded, "
                f"{results['failed']} failed"
            )
            
            return results
        
        except Exception as e:
            logger.error(f"❌ Error indexing holdings: {e}")
            return results
    
    def search_holdings(
        self,
        query: str,
        filters: Optional[str] = None,
        top: int = 50
    ) -> List[Dict]:
        """
        Search holdings
        
        Args:
            query: Search query
            filters: OData filter expression
            top: Max results to return
        
        Returns:
            List of matching holdings
        """
        try:
            results = self.search_client.search(
                search_text=query,
                filter=filters,
                top=top
            )
            
            return [dict(result) for result in results]
        
        except Exception as e:
            logger.error(f"❌ Error searching holdings: {e}")
            return []
    
    def get_holdings_by_amc(self, amc_code: str, top: int = 100) -> List[Dict]:
        """Get all holdings for a specific AMC"""
        return self.search_holdings(
            query="*",
            filters=f"amc_code eq '{amc_code}'",
            top=top
        )
    
    def get_holdings_by_security(self, isin: str) -> List[Dict]:
        """Get all holdings for a specific security (by ISIN)"""
        return self.search_holdings(
            query="*",
            filters=f"isin eq '{isin}'",
            top=1000
        )
    
    def get_sector_exposure(self, sector: str, top: int = 100) -> List[Dict]:
        """Get holdings for a specific sector"""
        return self.search_holdings(
            query="*",
            filters=f"sector eq '{sector}'",
            top=top
        )
    
    def delete_by_amc_and_date(self, amc_code: str, report_date: str) -> int:
        """
        Delete holdings for a specific AMC and date (for re-indexing)
        
        Args:
            amc_code: AMC code
            report_date: Report date
        
        Returns:
            Number of documents deleted
        """
        try:
            # Search for matching documents
            results = self.search_holdings(
                query="*",
                filters=f"amc_code eq '{amc_code}' and report_date eq '{report_date}'",
                top=10000
            )
            
            if not results:
                logger.info(f"   No documents found to delete")
                return 0
            
            # Delete documents
            doc_ids = [{'id': r['id']} for r in results]
            delete_results = self.search_client.delete_documents(documents=doc_ids)
            
            deleted_count = sum(1 for r in delete_results if r.succeeded)
            logger.info(f"🗑️  Deleted {deleted_count} holdings for {amc_code} on {report_date}")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"❌ Error deleting holdings: {e}")
            return 0
    
    def get_index_stats(self) -> Dict:
        """Get index statistics"""
        try:
            # Get document count
            results = self.search_client.search(
                search_text="*",
                include_total_count=True,
                top=0
            )
            
            return {
                'total_documents': results.get_count(),
                'index_name': self.index_name
            }
        
        except Exception as e:
            logger.error(f"❌ Error getting index stats: {e}")
            return {}


if __name__ == "__main__":
    # Test indexer
    from rich.console import Console
    from rich.table import Table
    
    console = Console()
    
    console.print("\n[cyan]Testing Holdings Search Indexer...[/cyan]\n")
    
    if not AZURE_SEARCH_AVAILABLE:
        console.print("[red]❌ Azure Search SDK not installed[/red]")
        console.print("[yellow]Run: pip install azure-search-documents[/yellow]\n")
    else:
        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        api_key = os.getenv("AZURE_SEARCH_API_KEY")
        
        if not endpoint or not api_key:
            console.print("[yellow]⚠️  Azure Search credentials not set[/yellow]")
            console.print("[dim]Set AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_API_KEY[/dim]\n")
        else:
            try:
                indexer = HoldingsSearchIndexer(
                    endpoint=endpoint,
                    api_key=api_key
                )
                console.print("[green]✅ Indexer initialized successfully[/green]")
                
                # Get stats
                stats = indexer.get_index_stats()
                if stats:
                    console.print(f"\n[cyan]Index Statistics:[/cyan]")
                    console.print(f"  Total documents: {stats.get('total_documents', 'N/A')}")
                
            except Exception as e:
                console.print(f"[red]❌ Error: {e}[/red]\n")
