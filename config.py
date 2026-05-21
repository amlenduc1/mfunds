"""
Configuration settings for MFunds AI application
"""
import os
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
# Support DB_PATH from environment (Docker)
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "mfunds.db")))

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)

# API Settings
MFAPI_BASE_URL = "https://api.mfapi.in"  # MF API endpoint
MFAPI_DOCS_URL = "https://www.mfapi.in/docs/"  # AMFI API Documentation
AMFI_NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
AMFI_PORTFOLIO_URL = "https://www.amfiindia.com/research-information/other-data/portfolio-of-schemes"

# Request settings
API_DELAY_SECONDS = 0.5  # Delay between API requests
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
USER_AGENT = "MFunds-Analytics/1.0"

# Yahoo Finance Rate Limiting (to avoid 429 errors)
YAHOO_REQUEST_DELAY = 2.0  # Seconds between Yahoo Finance API calls
YAHOO_MAX_RETRIES = 3  # Maximum retry attempts for rate limit errors
YAHOO_RETRY_BACKOFF = 5.0  # Initial backoff delay in seconds (exponential)
YAHOO_ENABLE_CACHE = True  # Cache ticker objects to reuse connections

# Database settings
DB_CONNECTION_TIMEOUT = 30
DB_POOL_SIZE = 5

# Ollama LLM Settings
# Support both OLLAMA_BASE_URL (Docker) and OLLAMA_URL (legacy)
OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", os.getenv("OLLAMA_URL", "http://localhost:11434"))
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:latest")  # phi3 is faster than llama3.1:8b
OLLAMA_TEMPERATURE = 0.7
OLLAMA_MAX_TOKENS = 2000
OLLAMA_TIMEOUT = 180  # 3 minutes default, longer for complex operations

# Alternative models (user can switch)
AVAILABLE_MODELS = [
    "llama3.1:8b",
    "llama3.1:latest",
    "mistral:latest",
    "llama2:13b",
    "phi3:latest"
]

# Analytics Settings
OVERLAP_THRESHOLD = 0.3  # 30% overlap considered significant
MIN_HOLDINGS_FOR_ANALYSIS = 10
TOP_HOLDINGS_COUNT = 10
SECTOR_THRESHOLD = 0.05  # 5% minimum for sector display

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
STREAMLIT_THEME = "dark"
CHART_COLOR_SCHEME = "plotly"
MAX_DISPLAY_ROWS = 100

# Logging
LOG_LEVEL = "INFO"
LOG_FILE = DATA_DIR / "mfunds.log"

# Feature Flags
ENABLE_CACHING = True
ENABLE_ANALYTICS = True
ENABLE_LLM = True
DEBUG_MODE = False
