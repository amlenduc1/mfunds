"""
Yahoo Finance Service
Fetches mutual fund data from Yahoo Finance API
"""
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
from loguru import logger

# Add parent directory to path to import from src
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.data_ingestion.yahoo_finance_client import YahooFinanceClient


class YahooFinanceService:
    """Service for fetching data from Yahoo Finance"""
    
    def __init__(self):
        """Initialize Yahoo Finance client"""
        self.client = YahooFinanceClient()
        logger.info("✅ Yahoo Finance service initialized")
    
    async def get_fund_details(self, scheme_code: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed fund information from Yahoo Finance
        
        Args:
            scheme_code: Fund scheme code
            
        Returns:
            Dictionary with fund details including:
            - Basic info (name, AMC, category)
            - Performance metrics (returns, ratios)
            - Holdings data
            - Sector allocation
        """
        try:
            logger.info(f"Fetching fund details for {scheme_code} from Yahoo Finance")
            
            # Get basic fund info
            fund_info = self.client.get_fund_info(scheme_code)
            if not fund_info:
                return None
            
            # Get holdings
            holdings = self.client.get_holdings(scheme_code)
            
            # Get sector allocation
            sectors = self.client.get_sector_allocation(scheme_code)
            
            # Combine all data
            result = {
                **fund_info,
                "holdings": holdings,
                "sectors": sectors,
                "scheme_code": scheme_code
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error fetching fund details for {scheme_code}: {e}")
            return None
    
    async def fetch_funds(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Fetch multiple funds from Yahoo Finance
        
        Args:
            limit: Maximum number of funds to fetch
            
        Returns:
            List of fund dictionaries
        """
        try:
            logger.info(f"Fetching funds from Yahoo Finance (limit: {limit})")
            
            # Get all fund codes (you'll need to implement this based on your data source)
            # For now, this is a placeholder
            fund_codes = self._get_fund_codes(limit)
            
            funds = []
            for code in fund_codes:
                fund_data = await self.get_fund_details(code)
                if fund_data:
                    funds.append(fund_data)
            
            logger.info(f"✅ Fetched {len(funds)} funds from Yahoo Finance")
            return funds
            
        except Exception as e:
            logger.error(f"Error fetching funds: {e}")
            return []
    
    def _get_fund_codes(self, limit: Optional[int] = None) -> List[str]:
        """
        Get list of fund codes to fetch
        This should integrate with AMFI or your existing fund list
        
        Args:
            limit: Maximum number of codes to return
            
        Returns:
            List of scheme codes
        """
        # TODO: Implement this based on your AMFI integration
        # For now, return empty list
        # You can fetch from AMFI API or use a predefined list
        return []
    
    async def get_holdings(self, scheme_code: str) -> List[Dict[str, Any]]:
        """Get holdings for a specific fund"""
        try:
            holdings = self.client.get_holdings(scheme_code)
            return holdings or []
        except Exception as e:
            logger.error(f"Error getting holdings for {scheme_code}: {e}")
            return []
    
    async def get_sector_allocation(self, scheme_code: str) -> Dict[str, float]:
        """Get sector allocation for a specific fund"""
        try:
            sectors = self.client.get_sector_allocation(scheme_code)
            return sectors or {}
        except Exception as e:
            logger.error(f"Error getting sectors for {scheme_code}: {e}")
            return {}
