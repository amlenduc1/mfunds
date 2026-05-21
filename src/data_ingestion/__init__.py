"""Data ingestion package"""
from .amfi_scraper import AMFIScraper, get_scraper
from .mfdata_client import MFDataClient, get_client
from .data_normalizer import DataNormalizer, get_normalizer
from .amfi_holdings_scraper import AMFIHoldingsScraper, get_amfi_holdings_scraper
from .yahoo_finance_client import YahooFinanceClient, get_yahoo_client

__all__ = [
    'AMFIScraper',
    'get_scraper',
    'MFDataClient',
    'get_client',
    'DataNormalizer',
    'get_normalizer',
    'AMFIHoldingsScraper',
    'get_amfi_holdings_scraper',
    'YahooFinanceClient',
    'get_yahoo_client'
]
