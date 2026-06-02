"""Data ingestion package"""
from .amfi_holdings_scraper import AMFIHoldingsScraper, get_amfi_holdings_scraper
from .yahoo_finance_client import YahooFinanceClient, get_yahoo_client

__all__ = [
    'AMFIHoldingsScraper',
    'get_amfi_holdings_scraper',
    'YahooFinanceClient',
    'get_yahoo_client'
]
