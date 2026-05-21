"""
Yahoo Finance client for fetching mutual fund holdings and sector data
Based on: https://medium.com/@TejasEkawade/getting-and-analyzing-mutual-funds-in-python-c2d0feb09881

Yahoo Finance provides:
1. Top Holdings - Stock-level portfolio data with weightage
2. Sector Weights - Sector allocation percentages
3. Fund Performance - Historical NAV and returns

Note: Requires Yahoo Finance ticker symbols (e.g., '0P0000XW8F.BO' for Indian MFs)
Ticker mapping available at: https://github.com/NayakwadiS/Forecasting_Mutual_Funds/blob/master/codes.json
"""
import requests
import time
from typing import Dict, List, Optional
from datetime import datetime
from yahooquery import Ticker
from loguru import logger
import config


class YahooFinanceClient:
    """Client for fetching mutual fund data from Yahoo Finance"""
    
    # Ticker mapping cache - maps scheme codes to Yahoo Finance tickers
    _ticker_cache: Dict[str, str] = {}
    
    # Manual mapping for popular funds (scheme_code -> Yahoo ticker)
    MANUAL_MAPPINGS = {
        "118989": "0P0000XW8F.BO",  # HDFC Mid-Cap Opportunities Fund
        "120465": "0P0000XUZI.BO",  # ICICI Prudential Bluechip Fund
        "118834": "0P00005V62.BO",  # Aditya Birla Sun Life Equity Fund
        "100127": "0P00009JCI.BO",  # Franklin India Focused Equity Fund
    }
    
    # Rate limiting configuration
    REQUEST_DELAY = getattr(config, 'YAHOO_REQUEST_DELAY', 2.0)  # Seconds between requests
    MAX_RETRIES = getattr(config, 'YAHOO_MAX_RETRIES', 3)  # Maximum retry attempts
    RETRY_BACKOFF = getattr(config, 'YAHOO_RETRY_BACKOFF', 5.0)  # Initial backoff delay
    
    def __init__(self):
        self.ticker_mapping_url = "https://raw.githubusercontent.com/NayakwadiS/Forecasting_Mutual_Funds/master/codes.json"
        self._ticker_cache = self.MANUAL_MAPPINGS.copy()
        self._ticker_objects = {}  # Cache Ticker objects to reuse connections
        self._last_request_time = 0.0  # Track last API call for rate limiting
        self._load_ticker_mapping()
    
    def _load_ticker_mapping(self) -> None:
        """Load scheme code to Yahoo Finance ticker mapping from GitHub
        
        For now, we rely on manual mappings since the GitHub file has ticker->name,
        not scheme_code->ticker. Future: integrate with AMFI scheme code database.
        """
        try:
            logger.info(f"✅ Using {len(self._ticker_cache)} manual ticker mappings")
            return
            
            # GitHub loading disabled - file format is ticker->name, not scheme_code->ticker
            response = requests.get(self.ticker_mapping_url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Handle both list and dict formats
            if isinstance(data, list):
                # Convert list of objects to dict
                github_mappings = {
                    str(item.get('scheme_code', item.get('code', ''))): item.get('ticker', item.get('symbol', ''))
                    for item in data
                    if item.get('scheme_code') or item.get('code')
                }
                self._ticker_cache.update(github_mappings)
            elif isinstance(data, dict):
                # Already in dict format
                github_mappings = {str(k): str(v) for k, v in data.items()}
                self._ticker_cache.update(github_mappings)
            else:
                logger.warning(f"⚠️  Unexpected JSON format: {type(data)}")
            
            logger.info(f"✅ Loaded {len(self._ticker_cache)} ticker mappings from GitHub")
        except Exception as e:
            logger.warning(f"⚠️  Could not load ticker mapping: {e}")
            logger.info("Holdings will only work for schemes with manually added tickers")
            self._ticker_cache = {}
    
    def _rate_limit(self) -> None:
        """Enforce rate limiting between API requests"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.REQUEST_DELAY:
            sleep_time = self.REQUEST_DELAY - elapsed
            logger.debug(f"Rate limiting: sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)
        self._last_request_time = time.time()
    
    def _get_ticker_object(self, ticker_symbol: str) -> Ticker:
        """Get or create cached Ticker object to reuse connections"""
        if ticker_symbol not in self._ticker_objects:
            self._ticker_objects[ticker_symbol] = Ticker(
                ticker_symbol,
                asynchronous=False,
                validate=False,  # Skip validation to reduce requests
                formatted=False
            )
        return self._ticker_objects[ticker_symbol]
    
    def _retry_with_backoff(self, func, *args, **kwargs):
        """Retry function with exponential backoff on failure
        
        Args:
            func: Function to retry
            *args, **kwargs: Arguments to pass to function
            
        Returns:
            Function result or None if all retries fail
        """
        for attempt in range(self.MAX_RETRIES):
            try:
                self._rate_limit()  # Enforce rate limit before each attempt
                return func(*args, **kwargs)
            except Exception as e:
                error_msg = str(e)
                is_rate_limit = '429' in error_msg or 'too many' in error_msg.lower()
                
                if attempt < self.MAX_RETRIES - 1 and is_rate_limit:
                    backoff = self.RETRY_BACKOFF * (2 ** attempt)
                    logger.warning(f"Rate limit hit (attempt {attempt + 1}/{self.MAX_RETRIES}). Retrying in {backoff}s...")
                    time.sleep(backoff)
                else:
                    raise
        return None
    
    def get_ticker_symbol(self, scheme_code: str) -> Optional[str]:
        """Get Yahoo Finance ticker symbol for a scheme code
        
        Args:
            scheme_code: AMFI scheme code (e.g., "118989")
            
        Returns:
            Yahoo Finance ticker symbol (e.g., "0P0000XW8F.BO") or None
        """
        return self._ticker_cache.get(str(scheme_code))
    
    def add_ticker_mapping(self, scheme_code: str, ticker_symbol: str) -> None:
        """Manually add a ticker mapping
        
        Args:
            scheme_code: AMFI scheme code
            ticker_symbol: Yahoo Finance ticker (must end with .BO for Indian funds)
        """
        self._ticker_cache[str(scheme_code)] = ticker_symbol
        logger.info(f"Added ticker mapping: {scheme_code} -> {ticker_symbol}")
    
    def get_all_mapped_scheme_codes(self) -> List[str]:
        """Get all scheme codes that have ticker mappings
        
        Returns:
            List of scheme codes with available ticker mappings
        """
        return list(self._ticker_cache.keys())
    
    def get_top_holdings(self, scheme_code: str) -> List[Dict]:
        """Get top holdings (stocks) for a mutual fund scheme
        
        Args:
            scheme_code: AMFI scheme code
            
        Returns:
            List of holdings with format:
            [
                {
                    "security_name": "Reliance Industries Ltd",
                    "symbol": "RELIANCE.NS",
                    "weightage": 8.5,
                    "holding_percent": 8.5,
                    "shares": 123456,
                    "value": 1234567.89
                },
                ...
            ]
        """
        try:
            ticker_symbol = self.get_ticker_symbol(scheme_code)
            if not ticker_symbol:
                logger.warning(f"No ticker mapping found for scheme {scheme_code}")
                return []
            
            logger.info(f"Fetching holdings for {scheme_code} using ticker {ticker_symbol}")
            
            # Use cached ticker object and retry logic
            def fetch_holdings():
                ticker = self._get_ticker_object(ticker_symbol)
                return ticker.fund_top_holdings
            
            holdings_data = self._retry_with_backoff(fetch_holdings)
            
            if holdings_data is None:
                logger.warning(f"No holdings data returned from Yahoo Finance for {ticker_symbol}")
                return []
            
            # Debug: log structure
            logger.debug(f"Holdings data type: {type(holdings_data)}")
            if isinstance(holdings_data, dict):
                logger.debug(f"Holdings keys: {list(holdings_data.keys())}")
            
            # Extract holdings from DataFrame
            if isinstance(holdings_data, dict):
                if ticker_symbol not in holdings_data:
                    logger.warning(f"Ticker {ticker_symbol} not found in holdings data. Available keys: {list(holdings_data.keys())}")
                    return []
                holdings_df = holdings_data[ticker_symbol]
            else:
                holdings_df = holdings_data
            
            if holdings_df.empty:
                logger.warning(f"Empty holdings data for {ticker_symbol}")
                return []
            
            # Convert to list of dictionaries
            holdings = []
            for idx, row in holdings_df.iterrows():
                holding = {
                    "security_name": row.get('holdingName', idx),
                    "symbol": row.get('symbol', ''),
                    "weightage": float(row.get('holdingPercent', 0)) * 100,  # Convert to percentage
                    "holding_percent": float(row.get('holdingPercent', 0)) * 100,
                    "shares": int(row.get('shares', 0)) if row.get('shares') else None,
                    "value": float(row.get('value', 0)) if row.get('value') else None
                }
                holdings.append(holding)
            
            logger.info(f"✅ Fetched {len(holdings)} holdings for scheme {scheme_code}")
            return holdings
            
        except Exception as e:
            logger.error(f"Error fetching holdings for scheme {scheme_code}: {e}")
            return []
    
    def get_sector_weights(self, scheme_code: str) -> Dict[str, float]:
        """Get sector allocation for a mutual fund scheme
        
        Args:
            scheme_code: AMFI scheme code
            
        Returns:
            Dictionary mapping sector names to percentage weights:
            {
                "Financial Services": 25.5,
                "Technology": 18.2,
                "Healthcare": 12.1,
                ...
            }
        """
        try:
            ticker_symbol = self.get_ticker_symbol(scheme_code)
            if not ticker_symbol:
                logger.warning(f"No ticker mapping found for scheme {scheme_code}")
                return {}
            
            logger.info(f"Fetching sector weights for {scheme_code} using ticker {ticker_symbol}")
            
            # Use cached ticker object and retry logic
            def fetch_sectors():
                ticker = self._get_ticker_object(ticker_symbol)
                return ticker.fund_sector_weightings
            
            sector_data = self._retry_with_backoff(fetch_sectors)
            
            if sector_data is None or (isinstance(sector_data, dict) and ticker_symbol not in sector_data):
                logger.warning(f"No sector data returned from Yahoo Finance for {ticker_symbol}")
                return {}
            
            # Extract sector weights
            sector_series = sector_data[ticker_symbol]
            
            if sector_series.empty:
                logger.warning(f"Empty sector data for {ticker_symbol}")
                return {}
            
            # Convert to dictionary with percentage values
            sector_weights = {
                sector: float(weight) * 100  # Convert to percentage
                for sector, weight in sector_series.items()
            }
            
            logger.info(f"✅ Fetched sector weights for {len(sector_weights)} sectors")
            return sector_weights
            
        except Exception as e:
            logger.error(f"Error fetching sector weights for scheme {scheme_code}: {e}")
            return {}
    
    def get_fund_performance(self, scheme_code: str) -> Optional[Dict]:
        """Get fund performance metrics and historical data
        
        Args:
            scheme_code: AMFI scheme code
            
        Returns:
            Dictionary with performance metrics:
            {
                "nav": 450.23,
                "1y_return": 15.5,
                "3y_return": 18.2,
                "5y_return": 14.8,
                "ytd_return": 8.5,
                "expense_ratio": 0.75,
                "category": "Equity-Large Cap"
            }
        """
        try:
            ticker_symbol = self.get_ticker_symbol(scheme_code)
            if not ticker_symbol:
                logger.warning(f"No ticker mapping found for scheme {scheme_code}")
                return None
            
            logger.info(f"Fetching performance for {scheme_code} using ticker {ticker_symbol}")
            
            # Use cached ticker object and retry logic
            def fetch_profile():
                ticker = self._get_ticker_object(ticker_symbol)
                return ticker.fund_profile
            
            def fetch_performance():
                ticker = self._get_ticker_object(ticker_symbol)
                return ticker.fund_performance
            
            # Get fund profile and performance with retry
            profile = self._retry_with_backoff(fetch_profile)
            time.sleep(1)  # Small delay between different API calls
            performance = self._retry_with_backoff(fetch_performance)
            
            result = {}
            
            # Extract from profile
            if profile and ticker_symbol in profile:
                profile_data = profile[ticker_symbol]
                result.update({
                    "category": profile_data.get('category'),
                    "family": profile_data.get('family'),
                    "expense_ratio": profile_data.get('feesExpensesInvestment', {}).get('annualReportExpenseRatio'),
                })
            
            # Extract from performance
            if performance and ticker_symbol in performance:
                perf_data = performance[ticker_symbol]
                result.update({
                    "1y_return": perf_data.get('trailingReturns', {}).get('oneYear'),
                    "3y_return": perf_data.get('trailingReturns', {}).get('threeYear'),
                    "5y_return": perf_data.get('trailingReturns', {}).get('fiveYear'),
                    "ytd_return": perf_data.get('trailingReturns', {}).get('ytd'),
                })
            
            logger.info(f"✅ Fetched performance metrics for scheme {scheme_code}")
            return result if result else None
            
        except Exception as e:
            logger.error(f"Error fetching performance for scheme {scheme_code}: {e}")
            return None
    
    def get_fund_complete_data(self, scheme_code: str) -> Optional[Dict]:
        """Get complete fund data including holdings, sectors, and performance
        
        Args:
            scheme_code: AMFI scheme code
            
        Returns:
            Dictionary with all available data:
            {
                "scheme_code": "118989",
                "ticker_symbol": "0P0000XW8F.BO",
                "holdings": [...],
                "sector_weights": {...},
                "performance": {...},
                "fetch_date": "2026-05-14"
            }
        """
        ticker_symbol = self.get_ticker_symbol(scheme_code)
        if not ticker_symbol:
            logger.warning(f"No ticker mapping found for scheme {scheme_code}")
            return None
        
        return {
            "scheme_code": scheme_code,
            "ticker_symbol": ticker_symbol,
            "holdings": self.get_top_holdings(scheme_code),
            "sector_weights": self.get_sector_weights(scheme_code),
            "performance": self.get_fund_performance(scheme_code),
            "fetch_date": datetime.now().strftime("%Y-%m-%d")
        }


# Convenience function
def get_yahoo_client() -> YahooFinanceClient:
    """Get an instance of YahooFinanceClient"""
    return YahooFinanceClient()


if __name__ == "__main__":
    # Test the client
    client = get_yahoo_client()
    
    # Example: HDFC Mid-Cap Opportunities Fund
    scheme_code = "118989"
    
    print(f"\n🔍 Testing Yahoo Finance Client for scheme {scheme_code}")
    print("=" * 70)
    
    # Check if ticker mapping exists
    ticker = client.get_ticker_symbol(scheme_code)
    if ticker:
        print(f"✅ Ticker symbol: {ticker}")
        
        # Get holdings
        print(f"\n📊 Fetching top holdings...")
        holdings = client.get_top_holdings(scheme_code)
        if holdings:
            print(f"✅ Found {len(holdings)} holdings")
            print("\nTop 5 Holdings:")
            for h in holdings[:5]:
                print(f"  - {h['security_name']}: {h['weightage']:.2f}%")
        else:
            print("⚠️  No holdings data available")
        
        # Get sector weights
        print(f"\n📈 Fetching sector weights...")
        sectors = client.get_sector_weights(scheme_code)
        if sectors:
            print(f"✅ Found {len(sectors)} sectors")
            print("\nTop 3 Sectors:")
            sorted_sectors = sorted(sectors.items(), key=lambda x: x[1], reverse=True)[:3]
            for sector, weight in sorted_sectors:
                print(f"  - {sector}: {weight:.2f}%")
        else:
            print("⚠️  No sector data available")
        
        # Get performance
        print(f"\n💰 Fetching performance metrics...")
        performance = client.get_fund_performance(scheme_code)
        if performance:
            print("✅ Performance metrics:")
            for key, value in performance.items():
                if value:
                    print(f"  - {key}: {value}")
        else:
            print("⚠️  No performance data available")
    else:
        print(f"❌ No ticker mapping found for scheme {scheme_code}")
        print("\n💡 To add manual mapping:")
        print(f'   client.add_ticker_mapping("{scheme_code}", "YOUR_TICKER.BO")')
