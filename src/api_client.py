"""
MFunds Backend API Client
Client library for Streamlit to interact with backend API
"""
import os
import httpx
from typing import Dict, List, Optional, Any
from loguru import logger
from dotenv import load_dotenv

# Load environment
load_dotenv(".env.backend")

# Backend API configuration
BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000")


class BackendAPIClient:
    """
    Client for interacting with MFunds Backend API
    Replaces DatabaseQueries class with API calls
    """
    
    def __init__(self, api_url: Optional[str] = None):
        """
        Initialize API client
        
        Args:
            api_url: Backend API base URL (default from env)
        """
        self.api_url = api_url or BACKEND_API_URL
        self.client = httpx.Client(
            base_url=self.api_url,
            timeout=30.0
        )
        logger.info(f"✅ Backend API client initialized: {self.api_url}")
    
    def health_check(self) -> Dict[str, Any]:
        """Check if backend API is healthy"""
        try:
            response = self.client.get("/api/health")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {"status": "unhealthy", "error": str(e)}
    
    # ========================================================================
    # FUND DATA METHODS (replaces DatabaseQueries methods)
    # ========================================================================
    
    def get_all_funds(self, category: Optional[str] = None, amc: Optional[str] = None) -> List[Dict]:
        """
        Get list of all funds
        Replaces: DatabaseQueries.get_all_funds()
        """
        try:
            params = {}
            if category:
                params["category"] = category
            if amc:
                params["amc"] = amc
            
            response = self.client.get("/api/funds", params=params)
            response.raise_for_status()
            
            data = response.json()
            return data.get("funds", [])
            
        except Exception as e:
            logger.error(f"Error getting funds: {e}")
            return []
    
    def get_fund_by_code(self, scheme_code: str) -> Optional[Dict]:
        """
        Get fund details by scheme code
        Replaces: DatabaseQueries.get_fund_by_code()
        """
        try:
            response = self.client.get(f"/api/funds/{scheme_code}")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error getting fund {scheme_code}: {e}")
            return None
    
    def search_funds(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        amc: Optional[str] = None,
        min_return_1y: Optional[float] = None,
        max_expense_ratio: Optional[float] = None
    ) -> List[Dict]:
        """
        Search funds with filters
        Replaces: DatabaseQueries.search_funds()
        """
        try:
            payload = {
                "query": query,
                "category": category,
                "amc": amc,
                "min_return_1y": min_return_1y,
                "max_expense_ratio": max_expense_ratio
            }
            
            response = self.client.post("/api/search", json=payload)
            response.raise_for_status()
            
            data = response.json()
            return data.get("results", [])
            
        except Exception as e:
            logger.error(f"Error searching funds: {e}")
            return []
    
    def get_schemes_with_holdings(self) -> List[Dict]:
        """
        Get all schemes that have holdings data
        Replaces: DatabaseQueries.get_schemes_with_holdings()
        """
        # All funds in Azure Search have holdings
        return self.get_all_funds()
    
    def get_all_categories(self) -> List[str]:
        """
        Get list of all fund categories
        Replaces: DatabaseQueries.get_all_categories()
        """
        try:
            response = self.client.get("/api/categories")
            response.raise_for_status()
            
            data = response.json()
            return data.get("categories", [])
            
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return []
    
    def get_all_amc_names(self) -> List[str]:
        """
        Get list of all AMC names
        Replaces: DatabaseQueries.get_all_amc_names()
        """
        try:
            response = self.client.get("/api/amcs")
            response.raise_for_status()
            
            data = response.json()
            return data.get("amcs", [])
            
        except Exception as e:
            logger.error(f"Error getting AMCs: {e}")
            return []
    
    def get_database_stats(self) -> Dict[str, Any]:
        """
        Get database/index statistics
        Replaces: DatabaseQueries.get_database_stats()
        """
        try:
            response = self.client.get("/api/data/status")
            response.raise_for_status()
            
            data = response.json()
            
            # Convert to format expected by Streamlit pages
            return {
                "total_funds": data.get("document_count", 0),
                "active_funds": data.get("document_count", 0),
                "total_amcs": len(self.get_all_amc_names()),
                "funds_with_holdings": data.get("document_count", 0),
                "last_updated": data.get("last_updated")
            }
            
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {
                "total_funds": 0,
                "active_funds": 0,
                "total_amcs": 0,
                "funds_with_holdings": 0
            }
    
    # ========================================================================
    # ANALYTICS METHODS
    # ========================================================================
    
    def calculate_overlap(self, scheme_code_1: str, scheme_code_2: str) -> Dict[str, Any]:
        """
        Calculate portfolio overlap between two funds
        Used by: Overlap Analyzer page
        """
        try:
            payload = {
                "scheme_code_1": scheme_code_1,
                "scheme_code_2": scheme_code_2
            }
            
            response = self.client.post("/api/overlap", json=payload)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error calculating overlap: {e}")
            return {"error": str(e), "overlap_percentage": 0}
    
    def generate_sip_plan(
        self,
        monthly_amount: float,
        risk_profile: str,
        investment_horizon_years: int
    ) -> Dict[str, Any]:
        """
        Generate SIP allocation plan
        Used by: SIP Planner page
        """
        try:
            payload = {
                "monthly_amount": monthly_amount,
                "risk_profile": risk_profile,
                "investment_horizon_years": investment_horizon_years
            }
            
            response = self.client.post("/api/sip-planner", json=payload)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error generating SIP plan: {e}")
            return {"error": str(e), "allocations": []}
    
    def analyze_sector_exposure(self, scheme_codes: List[str]) -> Dict[str, Any]:
        """
        Analyze sector exposure across multiple funds
        Used by: Sector Heatmap page
        """
        try:
            payload = {"scheme_codes": scheme_codes}
            
            response = self.client.post("/api/sector-analysis", json=payload)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error analyzing sectors: {e}")
            return {"error": str(e), "sectors": {}}
    
    def track_stock_exposure(self, scheme_codes: List[str]) -> Dict[str, Any]:
        """
        Track stock exposure across multiple funds
        Used by: Exposure Tracker page
        """
        try:
            payload = {"scheme_codes": scheme_codes}
            
            response = self.client.post("/api/exposure-tracker", json=payload)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error tracking exposure: {e}")
            return {"error": str(e), "top_exposures": []}
    
    def get_accumulation_trends(self, lookback_months: int = 3) -> Dict[str, Any]:
        """
        Get accumulation/reduction trends
        Used by: Accumulation Trends page
        """
        try:
            payload = {"lookback_months": lookback_months}
            
            response = self.client.post("/api/accumulation-trends", json=payload)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error getting accumulation trends: {e}")
            return {"error": str(e), "top_accumulated": [], "top_reduced": []}
    
    # ========================================================================
    # DATA MANAGEMENT METHODS
    # ========================================================================
    
    def refresh_data(self, fetch_limit: int = 100) -> Dict[str, Any]:
        """
        Refresh data from Yahoo Finance
        Used by: Data Management page
        """
        try:
            payload = {"fetch_limit": fetch_limit}
            
            response = self.client.post("/api/data/refresh", json=payload, timeout=300.0)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error(f"Error refreshing data: {e}")
            return {"error": str(e), "status": "failed"}
    
    def __del__(self):
        """Cleanup"""
        if hasattr(self, 'client'):
            self.client.close()


# ============================================================================
# ASYNC CLIENT (for async Streamlit operations)
# ============================================================================

class AsyncBackendAPIClient:
    """Async version of BackendAPIClient"""
    
    def __init__(self, api_url: Optional[str] = None):
        """Initialize async API client"""
        self.api_url = api_url or BACKEND_API_URL
        self.client = httpx.AsyncClient(
            base_url=self.api_url,
            timeout=30.0
        )
        logger.info(f"✅ Async Backend API client initialized: {self.api_url}")
    
    async def get_all_funds(self, category: Optional[str] = None) -> List[Dict]:
        """Async version of get_all_funds"""
        try:
            params = {"category": category} if category else {}
            response = await self.client.get("/api/funds", params=params)
            response.raise_for_status()
            
            data = response.json()
            return data.get("funds", [])
            
        except Exception as e:
            logger.error(f"Error getting funds: {e}")
            return []
    
    # Add more async methods as needed...
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self.client.aclose()
