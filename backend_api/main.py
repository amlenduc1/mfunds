"""
MFunds AI Backend API
FastAPI application for Azure Functions
Handles all analytics, data fetching, and caching
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Optional, Any
from pydantic import BaseModel
from datetime import datetime, timedelta
import os
from loguru import logger

from services.yahoo_service import YahooFinanceService
from services.analytics_service import AnalyticsService
from services.cache_service import CacheService
from services.search_service import AzureSearchService

# Initialize FastAPI app
app = FastAPI(
    title="MFunds AI Backend API",
    description="Backend API for mutual fund analytics and data management",
    version="1.0.0"
)

# CORS middleware for Streamlit client
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your Streamlit domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
yahoo_service = YahooFinanceService()
analytics_service = AnalyticsService(yahoo_service)
cache_service = CacheService()
search_service = AzureSearchService()


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class FundSearchRequest(BaseModel):
    query: Optional[str] = None
    category: Optional[str] = None
    amc: Optional[str] = None
    min_return_1y: Optional[float] = None
    max_expense_ratio: Optional[float] = None
    limit: int = 50


class OverlapRequest(BaseModel):
    scheme_code_1: str
    scheme_code_2: str


class SIPPlannerRequest(BaseModel):
    monthly_amount: float
    risk_profile: str  # conservative, moderate, aggressive
    investment_horizon_years: int


class SectorAnalysisRequest(BaseModel):
    scheme_codes: List[str]


class ExposureTrackerRequest(BaseModel):
    scheme_codes: List[str]


class AccumulationTrendsRequest(BaseModel):
    lookback_months: int = 3


class DataRefreshRequest(BaseModel):
    fetch_limit: Optional[int] = 100


# ============================================================================
# HEALTH CHECK
# ============================================================================

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "MFunds AI Backend API",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/api/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "services": {
            "yahoo_finance": "connected",
            "azure_search": search_service.is_healthy(),
            "cache": cache_service.is_healthy()
        },
        "timestamp": datetime.utcnow().isoformat()
    }


# ============================================================================
# FUND DATA ENDPOINTS
# ============================================================================

@app.get("/api/funds")
async def list_funds(
    category: Optional[str] = None,
    amc: Optional[str] = None,
    limit: int = Query(default=100, le=1000)
) -> Dict[str, Any]:
    """
    List all mutual funds with optional filtering
    Data comes from Azure AI Search (single source of truth)
    """
    try:
        cache_key = f"funds_list_{category}_{amc}_{limit}"
        
        # Check cache first
        cached = cache_service.get(cache_key)
        if cached:
            logger.info(f"Cache hit for funds list")
            return cached
        
        # Fetch from Azure AI Search
        funds = await search_service.list_funds(
            category=category,
            amc=amc,
            limit=limit
        )
        
        result = {
            "total": len(funds),
            "funds": funds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Cache for 1 hour
        cache_service.set(cache_key, result, ttl=3600)
        
        return result
        
    except Exception as e:
        logger.error(f"Error listing funds: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/funds/{scheme_code}")
async def get_fund_details(scheme_code: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific fund
    Fetches fresh data from Yahoo Finance and Azure AI Search
    """
    try:
        cache_key = f"fund_details_{scheme_code}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Fetch from Yahoo Finance (real-time)
        fund_data = await yahoo_service.get_fund_details(scheme_code)
        
        if not fund_data:
            raise HTTPException(status_code=404, detail=f"Fund {scheme_code} not found")
        
        # Cache for 5 minutes (fresher data)
        cache_service.set(cache_key, fund_data, ttl=300)
        
        return fund_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fund details for {scheme_code}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/search")
async def search_funds(request: FundSearchRequest) -> Dict[str, Any]:
    """
    Semantic search across funds using Azure AI Search
    """
    try:
        results = await search_service.search_funds(
            query=request.query,
            category=request.category,
            amc=request.amc,
            min_return_1y=request.min_return_1y,
            max_expense_ratio=request.max_expense_ratio,
            limit=request.limit
        )
        
        return {
            "total": len(results),
            "results": results,
            "query": request.query,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@app.post("/api/overlap")
async def calculate_overlap(request: OverlapRequest) -> Dict[str, Any]:
    """
    Calculate portfolio overlap between two funds
    """
    try:
        cache_key = f"overlap_{request.scheme_code_1}_{request.scheme_code_2}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Calculate overlap
        result = await analytics_service.calculate_overlap(
            request.scheme_code_1,
            request.scheme_code_2
        )
        
        # Cache for 6 hours (holdings don't change frequently)
        cache_service.set(cache_key, result, ttl=21600)
        
        return result
        
    except Exception as e:
        logger.error(f"Overlap calculation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sip-planner")
async def plan_sip(request: SIPPlannerRequest) -> Dict[str, Any]:
    """
    AI-powered SIP allocation based on risk profile
    """
    try:
        cache_key = f"sip_{request.monthly_amount}_{request.risk_profile}_{request.investment_horizon_years}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Generate SIP plan
        result = await analytics_service.generate_sip_plan(
            monthly_amount=request.monthly_amount,
            risk_profile=request.risk_profile,
            horizon_years=request.investment_horizon_years
        )
        
        # Cache for 1 hour
        cache_service.set(cache_key, result, ttl=3600)
        
        return result
        
    except Exception as e:
        logger.error(f"SIP planning error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sector-analysis")
async def analyze_sectors(request: SectorAnalysisRequest) -> Dict[str, Any]:
    """
    Analyze sector exposure across multiple funds
    """
    try:
        cache_key = f"sectors_{'_'.join(sorted(request.scheme_codes))}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Analyze sectors
        result = await analytics_service.analyze_sector_exposure(
            request.scheme_codes
        )
        
        # Cache for 6 hours
        cache_service.set(cache_key, result, ttl=21600)
        
        return result
        
    except Exception as e:
        logger.error(f"Sector analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/exposure-tracker")
async def track_exposure(request: ExposureTrackerRequest) -> Dict[str, Any]:
    """
    Track stock exposure across multiple funds
    """
    try:
        cache_key = f"exposure_{'_'.join(sorted(request.scheme_codes))}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Track exposure
        result = await analytics_service.track_stock_exposure(
            request.scheme_codes
        )
        
        # Cache for 6 hours
        cache_service.set(cache_key, result, ttl=21600)
        
        return result
        
    except Exception as e:
        logger.error(f"Exposure tracking error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/accumulation-trends")
async def get_accumulation_trends(request: AccumulationTrendsRequest) -> Dict[str, Any]:
    """
    Track accumulation/reduction trends across funds
    """
    try:
        cache_key = f"accumulation_{request.lookback_months}"
        
        # Check cache
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        # Get trends
        result = await analytics_service.get_accumulation_trends(
            lookback_months=request.lookback_months
        )
        
        # Cache for 1 hour
        cache_service.set(cache_key, result, ttl=3600)
        
        return result
        
    except Exception as e:
        logger.error(f"Accumulation trends error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# DATA MANAGEMENT ENDPOINTS
# ============================================================================

@app.get("/api/data/status")
async def get_data_status() -> Dict[str, Any]:
    """
    Get status of data in Azure AI Search
    """
    try:
        status = await search_service.get_index_stats()
        return {
            "index_name": status["index_name"],
            "document_count": status["document_count"],
            "last_updated": status.get("last_updated"),
            "storage_size_bytes": status.get("storage_size"),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting data status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/data/refresh")
async def refresh_data(request: DataRefreshRequest) -> Dict[str, Any]:
    """
    Refresh data from Yahoo Finance and update Azure AI Search
    This is a long-running operation
    """
    try:
        logger.info(f"Starting data refresh (limit: {request.fetch_limit})")
        
        # Fetch from Yahoo Finance
        fetched_funds = await yahoo_service.fetch_funds(limit=request.fetch_limit)
        
        # Update Azure AI Search
        updated_count = await search_service.bulk_update(fetched_funds)
        
        # Clear cache
        cache_service.clear_all()
        
        return {
            "status": "success",
            "funds_fetched": len(fetched_funds),
            "search_index_updated": updated_count,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Data refresh error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/categories")
async def get_categories() -> Dict[str, Any]:
    """Get list of all fund categories"""
    try:
        cache_key = "all_categories"
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        categories = await search_service.get_all_categories()
        result = {"categories": categories}
        
        cache_service.set(cache_key, result, ttl=86400)  # Cache for 24 hours
        return result
        
    except Exception as e:
        logger.error(f"Error getting categories: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/amcs")
async def get_amcs() -> Dict[str, Any]:
    """Get list of all AMCs"""
    try:
        cache_key = "all_amcs"
        cached = cache_service.get(cache_key)
        if cached:
            return cached
        
        amcs = await search_service.get_all_amcs()
        result = {"amcs": amcs}
        
        cache_service.set(cache_key, result, ttl=86400)  # Cache for 24 hours
        return result
        
    except Exception as e:
        logger.error(f"Error getting AMCs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# AZURE FUNCTIONS COMPATIBILITY
# ============================================================================

# For Azure Functions, we need an ASGI handler
# This will be configured in function_app.py
