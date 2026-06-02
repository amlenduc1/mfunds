"""
Quick script to initialize Azure AI Search with sample data
"""
import os
import sys
from loguru import logger
from dotenv import load_dotenv

# Load environment variables
load_dotenv('.env.azure')

# Add backend_api to path
sys.path.insert(0, 'backend_api')

from services.yahoo_service import YahooFinanceService
from services.search_service import AzureSearchService
import asyncio

async def initialize_data(limit=50):
    """
    Fetch data from Yahoo Finance and upload to Azure AI Search
    """
    logger.info(f"Initializing data - fetching {limit} funds...")
    
    # Initialize services
    yahoo_service = YahooFinanceService()
    search_service = AzureSearchService()
    
    try:
        # Fetch funds from Yahoo Finance
        logger.info("Fetching funds from Yahoo Finance...")
        funds = await yahoo_service.fetch_funds(limit=limit)
        logger.info(f"Fetched {len(funds)} funds")
        
        # Upload to Azure AI Search
        logger.info("Uploading to Azure AI Search...")
        result = await search_service.bulk_update(funds)
        logger.info(f"Upload complete: {result}")
        
        # Get index stats
        stats = await search_service.get_index_stats()
        logger.info(f"Index stats: {stats}")
        
        logger.success(f"✅ Successfully initialized {len(funds)} funds!")
        return {
            'status': 'success',
            'funds_updated': len(funds),
            'index_stats': stats
        }
        
    except Exception as e:
        logger.error(f"Error initializing data: {e}")
        return {
            'status': 'error',
            'message': str(e)
        }

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Initialize Azure AI Search with fund data')
    parser.add_argument('--limit', type=int, default=50, help='Number of funds to fetch')
    args = parser.parse_args()
    
    logger.info("Starting data initialization...")
    result = asyncio.run(initialize_data(limit=args.limit))
    
    if result['status'] == 'success':
        logger.success(f"✅ Data initialization complete!")
        logger.info(f"Funds updated: {result['funds_updated']}")
        logger.info(f"Index stats: {result['index_stats']}")
    else:
        logger.error(f"❌ Data initialization failed: {result.get('message')}")
        sys.exit(1)
