"""
api.mfapi.in API client for fetching mutual fund data
API Documentation: https://www.mfapi.in/docs/

Supported Endpoints:
1. Get Latest NAV: GET /mf/{scheme_code}/latest
   Returns: {"meta": {...}, "data": [{"date": "DD-MM-YYYY", "nav": "123.45"}], "status": "SUCCESS"}

2. Get NAV History: GET /mf/{scheme_code}?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD
   Returns: {"meta": {...}, "data": [{"date": "DD-MM-YYYY", "nav": "123.45"}, ...]}

Note: Date formats differ between request (YYYY-MM-DD) and response (DD-MM-YYYY)
Note: Holdings data is NOT available via this API - must fetch from AMFI India directly
"""
import requests
import time
from typing import Dict, List, Optional
from datetime import datetime
import config
from loguru import logger


class MFDataClient:
    """Client for api.mfapi.in API"""
    
    def __init__(self):
        self.base_url = config.MFAPI_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': config.USER_AGENT
        })
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """Make API request with retry logic"""
        url = f"{self.base_url}/{endpoint}"
        
        for attempt in range(config.MAX_RETRIES):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=config.REQUEST_TIMEOUT
                )
                response.raise_for_status()
                time.sleep(config.API_DELAY_SECONDS)
                return response.json()
            
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{config.MAX_RETRIES}): {e}")
                if attempt < config.MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to fetch from {url} after {config.MAX_RETRIES} attempts")
                    raise
        
        return {}
    
    def search_schemes(self, query: str) -> List[Dict]:
        """Search for mutual fund schemes"""
        try:
            data = self._make_request("search", params={"q": query})
            return data.get("data", [])
        except Exception as e:
            logger.error(f"Error searching schemes: {e}")
            return []
    
    def get_scheme_details(self, scheme_code: str) -> Optional[Dict]:
        """Get detailed information and full NAV history for a scheme
        
        Returns:
            Dict with 'meta' (fund details) and 'data' (NAV history array)
            
            meta contains:
            - fund_house: AMC name (e.g., "SBI Mutual Fund")
            - scheme_type: Type (e.g., "Open Ended Schemes")
            - scheme_category: Category (e.g., "Equity Scheme - Small Cap Fund")
            - scheme_code: Numeric code
            - scheme_name: Full scheme name
            - isin_growth: ISIN for growth option
            - isin_div_reinvestment: ISIN for dividend option (if available)
            
            data contains array of NAV records:
            - date: NAV date in DD-MM-YYYY format (e.g., "29-12-2023")
            - nav: NAV value as string (e.g., "161.23570")
        """
        try:
            data = self._make_request(f"mf/{scheme_code}")
            # API returns: {"meta": {...}, "data": [{"date": "...", "nav": "..."}]}
            return data if data else None
        except Exception as e:
            logger.error(f"Error fetching scheme {scheme_code}: {e}")
            return None
    
    def get_scheme_nav_history(self, scheme_code: str, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict]:
        """Get NAV history for a scheme
        
        Args:
            scheme_code: Mutual fund scheme code
            start_date: Optional start date in YYYY-MM-DD format (e.g., "2023-01-01")
            end_date: Optional end date in YYYY-MM-DD format (e.g., "2023-12-31")
            
        Returns:
            List of NAV records. Each record has:
            - date: NAV date in DD-MM-YYYY format (e.g., "29-12-2023")
            - nav: NAV value as string (e.g., "161.23570")
            
        Example:
            [{"date": "29-12-2023", "nav": "161.23570"}, ...]
        """
        try:
            params = {}
            if start_date:
                params['startDate'] = start_date
            if end_date:
                params['endDate'] = end_date
                
            data = self._make_request(f"mf/{scheme_code}", params=params if params else None)
            # API returns: {"meta": {...}, "data": [{"date": "...", "nav": "..."}]}
            if isinstance(data, dict) and "data" in data:
                return data["data"]
            return []
        except Exception as e:
            logger.error(f"Error fetching NAV history for {scheme_code}: {e}")
            return []
    
    def get_latest_nav(self, scheme_code: str) -> Optional[Dict]:
        """Get the most recent NAV for a scheme
        
        Returns:
            Dict with 'date' and 'nav' fields, or None if not found
            Example: {"date": "13-05-2026", "nav": "190.46400"}
        """
        try:
            response = self._make_request(f"mf/{scheme_code}/latest")
            # API returns: {"meta": {...}, "data": [{"date": "...", "nav": "..."}], "status": "SUCCESS"}
            # Note: data is an array with single element
            if isinstance(response, dict) and "data" in response and len(response["data"]) > 0:
                return response["data"][0]
            return None
        except Exception as e:
            logger.error(f"Error fetching latest NAV for {scheme_code}: {e}")
            return None
    
    def get_scheme_holdings(self, scheme_code: str) -> List[Dict]:
        """Get holdings for a specific scheme
        
        Note: api.mfapi.in does not provide holdings data.
        Holdings must be fetched from AMFI India directly.
        This method is kept for compatibility but will return empty list.
        """
        try:
            logger.warning(f"Holdings not available via api.mfapi.in for scheme {scheme_code}")
            logger.info("Use AMFI scraper to fetch holdings data")
            return []
        except Exception as e:
            logger.error(f"Error fetching holdings for scheme {scheme_code}: {e}")
            return []


# Convenience function
def get_client() -> MFDataClient:
    """Get an instance of MFDataClient"""
    return MFDataClient()


if __name__ == "__main__":
    # Test the client
    client = get_client()
    
    # Search for schemes
    schemes = client.search_schemes("hdfc")
    print(f"Found {len(schemes)} schemes")
    
    if schemes:
        first_scheme = schemes[0]
        scheme_code = first_scheme.get("amfi_code")
        
        print(f"\nScheme: {first_scheme.get('name')}")
        print(f"Code: {scheme_code}")
        
        # Get holdings
        if scheme_code:
            holdings = client.get_scheme_holdings(scheme_code)
            print(f"\nHoldings: {len(holdings)}")
            
            if holdings:
                print("\nTop 5 holdings:")
                for h in holdings[:5]:
                    print(f"  - {h.get('security_name')}: {h.get('weightage')}%")
