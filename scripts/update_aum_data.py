"""
Script to fetch AUM data from AMFI and update Azure Search
AMFI provides AUM data in their scheme details and fact sheets
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.search_client import AzureSearchClient
from src.data_ingestion.amfi_holdings_scraper import AMFIHoldingsScraper
from loguru import logger
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import os
from dotenv import load_dotenv

load_dotenv("c:\\source\\mfunds\\.env.azure")

def update_aum_from_holdings():
    """Update AUM field in Azure Search based on holdings data"""
    
    search_client = AzureSearchClient()
    
    # Get all funds from Azure Search
    all_funds = search_client.get_all_funds(top=5000)
    logger.info(f"Found {len(all_funds)} funds in Azure Search")
    
    # For now, let's use a public API source for AUM
    # ValueResearchOnline and Moneycontrol provide AUM data
    # Alternative: Use scheme holdings total value as proxy for AUM
    
    updated_count = 0
    
    for fund in all_funds:
        scheme_code = fund.get('scheme_code')
        
        # Try to get AUM from holdings scraper
        # (This is a placeholder - we need an actual AUM data source)
        
        if updated_count % 100 == 0:
            logger.info(f"Processed {updated_count}/{len(all_funds)} funds")
    
    logger.info(f"Updated {updated_count} funds with AUM data")

if __name__ == "__main__":
    print("⚠️  AUM Data Update Script")
    print("=" * 70)
    print("\nCurrent Issue: All funds in Azure Search have AUM = 0")
    print("\nAvailable Options:")
    print("1. Fetch from AMFI monthly holdings (calculate from portfolio value)")
    print("2. Fetch from external APIs (MoneyControl, ValueResearch)")
    print("3. Manual import from CSV/Excel file")
    print("\n" + "=" * 70)
