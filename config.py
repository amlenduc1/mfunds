"""
Configuration settings for MFunds AI application
"""
import os
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(exist_ok=True)

# API Settings
MFAPI_BASE_URL = "https://api.mfapi.in"
AMFI_NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
AMFI_PORTFOLIO_URL = "https://www.amfiindia.com/research-information/other-data/portfolio-of-schemes"

# Request settings
API_DELAY_SECONDS = 0.5
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
USER_AGENT = "MFunds-Analytics/1.0"

# Yahoo Finance Rate Limiting
YAHOO_REQUEST_DELAY = 2.0
YAHOO_MAX_RETRIES = 3
YAHOO_RETRY_BACKOFF = 5.0
YAHOO_ENABLE_CACHE = True

# Analytics Settings
OVERLAP_THRESHOLD = 0.3
MIN_HOLDINGS_FOR_ANALYSIS = 10
TOP_HOLDINGS_COUNT = 10
SECTOR_THRESHOLD = 0.05

# Cache Settings
CACHE_EXPIRY_HOURS = 24
UPDATE_FREQUENCY_DAYS = 30

# SIP Allocator Settings
SIP_MIN_AMOUNT = 500
SIP_MAX_FUNDS = 8
SIP_DIVERSIFICATION_SCORE_THRESHOLD = 0.7

# Risk Profiles
RISK_PROFILES = {
    "conservative": {
        "equity": 0.3,
        "debt": 0.6,
        "hybrid": 0.1,
        "volatility_tolerance": "low"
    },
    "moderate": {
        "equity": 0.6,
        "debt": 0.3,
        "hybrid": 0.1,
        "volatility_tolerance": "medium"
    },
    "aggressive": {
        "equity": 0.8,
        "debt": 0.1,
        "hybrid": 0.1,
        "volatility_tolerance": "high"
    }
}

# UI Settings
MAX_DISPLAY_ROWS = 100

# Logging
LOG_LEVEL = "INFO"
LOG_FILE = DATA_DIR / "mfunds.log"
