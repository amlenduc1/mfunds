"""
AMFI Portfolio Holdings Scraper
Fetches portfolio holdings data from AMFI India website
"""
import requests
from bs4 import BeautifulSoup
import pandas as pd
from typing import List, Dict, Optional
from datetime import datetime
import config
from loguru import logger
import time


class AMFIHoldingsScraper:
    """Scraper for AMFI portfolio holdings data"""
    
    def __init__(self):
        self.base_url = "https://www.amfiindia.com"
        # Updated URLs - AMFI has restructured their website
        self.portfolio_urls = [
            f"{self.base_url}/research-information/other-data/portfolio-of-schemes",
            f"{self.base_url}/research-information/portfolio-of-schemes",
            f"{self.base_url}/portfolio-disclosure",
            f"{self.base_url}/mutual-fund-portfolio"
        ]
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': config.USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Referer': 'https://www.amfiindia.com/'
        })
    
    def get_available_months(self) -> List[Dict]:
        """Get list of available months for portfolio data
        
        Returns:
            List of dicts with month and download link
        """
        try:
            logger.info("Fetching available portfolio months from AMFI...")
            response = self.session.get(self.portfolio_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find portfolio download links
            # AMFI usually provides Excel/CSV files with month-wise data
            links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                text = link.get_text(strip=True)
                
                # Look for portfolio/holdings related links
                if any(keyword in text.lower() for keyword in ['portfolio', 'holdings', 'scheme']):
                    if href.endswith(('.xlsx', '.xls', '.csv', '.zip')):
                        links.append({
                            'text': text,
                            'url': href if href.startswith('http') else f"{self.base_url}{href}",
                            'type': href.split('.')[-1]
                        })
            
            logger.info(f"Found {len(links)} portfolio data files")
            return links
            
        except Exception as e:
            logger.error(f"Error fetching portfolio months: {e}")
            return []
    
    def download_portfolio_file(self, url: str, save_path: str) -> bool:
        """Download portfolio file from AMFI
        
        Args:
            url: URL of the portfolio file
            save_path: Local path to save the file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Downloading portfolio data from {url}")
            response = self.session.get(url, timeout=60)
            response.raise_for_status()
            
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            logger.info(f"Successfully downloaded to {save_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error downloading portfolio file: {e}")
            return False
    
    def parse_portfolio_excel(self, file_path: str) -> List[Dict]:
        """Parse Excel file containing portfolio holdings
        
        Args:
            file_path: Path to Excel file
            
        Returns:
            List of holdings records
        """
        try:
            logger.info(f"Parsing portfolio file: {file_path}")
            
            # Read Excel file
            df = pd.read_excel(file_path, skiprows=0)
            
            # AMFI portfolio files typically have columns like:
            # Scheme Name, ISIN, Stock Name, Quantity, Market Value, % to NAV, etc.
            
            holdings = []
            current_scheme = None
            
            for idx, row in df.iterrows():
                # Detect scheme name rows (usually bold/merged cells in Excel)
                # This varies by AMFI file format
                
                if pd.notna(row.get('Scheme Name')):
                    current_scheme = row['Scheme Name']
                
                # Extract holding details
                if current_scheme and pd.notna(row.get('Stock Name')):
                    holding = {
                        'scheme_name': current_scheme,
                        'security_name': str(row.get('Stock Name', '')).strip(),
                        'isin': str(row.get('ISIN', '')).strip() if pd.notna(row.get('ISIN')) else None,
                        'quantity': float(row.get('Quantity', 0)) if pd.notna(row.get('Quantity')) else None,
                        'market_value': float(row.get('Market Value', 0)) if pd.notna(row.get('Market Value')) else None,
                        'weightage': float(row.get('% to NAV', 0)) if pd.notna(row.get('% to NAV')) else None,
                        'sector': str(row.get('Sector', '')).strip() if pd.notna(row.get('Sector')) else None,
                        'industry': str(row.get('Industry', '')).strip() if pd.notna(row.get('Industry')) else None,
                    }
                    holdings.append(holding)
            
            logger.info(f"Parsed {len(holdings)} holdings from {len(set(h['scheme_name'] for h in holdings))} schemes")
            return holdings
            
        except Exception as e:
            logger.error(f"Error parsing portfolio file: {e}")
            return []
    
    def get_scheme_holdings_from_amc_website(self, scheme_name: str, amc_name: str) -> List[Dict]:
        """Attempt to scrape holdings from AMC website
        
        Note: Each AMC has different website structure, so this is a basic implementation
        A production system would need AMC-specific parsers
        
        Args:
            scheme_name: Name of the scheme
            amc_name: Name of the AMC
            
        Returns:
            List of holdings if found
        """
        logger.warning(f"AMC website scraping not implemented for {amc_name}")
        logger.info("Each AMC has different website structure - requires AMC-specific parsers")
        return []
    
    def search_holdings_in_cached_data(self, scheme_code: str, data_dir: str = "./data/holdings") -> Optional[List[Dict]]:
        """Search for scheme holdings in previously downloaded AMFI data
        
        Args:
            scheme_code: Scheme code to search for
            data_dir: Directory containing cached AMFI files
            
        Returns:
            List of holdings if found in cache
        """
        import os
        from pathlib import Path
        
        try:
            data_path = Path(data_dir)
            if not data_path.exists():
                return None
            
            # Search through cached Excel files
            for file in data_path.glob("*.xlsx"):
                holdings = self.parse_portfolio_excel(str(file))
                # Match by scheme code (would need to enhance matching logic)
                scheme_holdings = [h for h in holdings if scheme_code in h.get('scheme_name', '')]
                if scheme_holdings:
                    logger.info(f"Found {len(scheme_holdings)} holdings in cached file {file.name}")
                    return scheme_holdings
            
            return None
            
        except Exception as e:
            logger.error(f"Error searching cached holdings: {e}")
            return None


def get_amfi_holdings_scraper() -> AMFIHoldingsScraper:
    """Get instance of AMFI holdings scraper"""
    return AMFIHoldingsScraper()


if __name__ == "__main__":
    # Test the scraper
    scraper = AMFIHoldingsScraper()
    
    print("Testing AMFI Holdings Scraper")
    print("=" * 70)
    
    # Get available months
    months = scraper.get_available_months()
    print(f"\nFound {len(months)} available data files:")
    for m in months[:5]:  # Show first 5
        print(f"  - {m['text']}: {m['url']}")
