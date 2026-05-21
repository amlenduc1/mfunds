"""
AMFI (Association of Mutual Funds in India) data scraper
Official source for mutual fund schemes and NAV data

API Documentation: https://www.mfapi.in/docs/
"""
import requests
import re
from typing import List, Dict, Optional
from datetime import datetime
import config
from loguru import logger


class AMFIScraper:
    """Scraper for AMFI India official data"""
    
    def __init__(self):
        self.nav_url = config.AMFI_NAV_URL
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': config.USER_AGENT
        })
    
    def fetch_all_schemes_nav(self) -> List[Dict]:
        """
        Fetch complete scheme master with NAV data from AMFI
        Returns list of schemes with their latest NAV
        """
        try:
            logger.info("Fetching AMFI NAV data...")
            response = self.session.get(self.nav_url, timeout=config.REQUEST_TIMEOUT)
            response.raise_for_status()
            
            content = response.text
            schemes = self._parse_nav_file(content)
            
            logger.info(f"Successfully parsed {len(schemes)} schemes from AMFI")
            return schemes
        
        except Exception as e:
            logger.error(f"Error fetching AMFI data: {e}")
            return []
    
    def _parse_nav_file(self, content: str) -> List[Dict]:
        """Parse AMFI NAV text file"""
        schemes = []
        current_amc = None
        
        lines = content.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # AMC name line (no semicolons)
            if ';' not in line:
                current_amc = line
                continue
            
            # Skip header line
            if line.startswith('Scheme Code'):
                continue
            
            # Parse scheme data
            parts = line.split(';')
            
            if len(parts) >= 6:
                try:
                    scheme = {
                        'scheme_code': parts[0].strip(),
                        'isin_div_payout': parts[1].strip() if parts[1].strip() else None,
                        'isin_div_reinvest': parts[2].strip() if parts[2].strip() else None,
                        'scheme_name': parts[3].strip(),
                        'nav': float(parts[4].strip()) if parts[4].strip() and parts[4].strip() != 'N.A.' else None,
                        'nav_date': self._parse_date(parts[5].strip()) if parts[5].strip() else None,
                        'amc_name': current_amc,
                    }
                    
                    # Detect scheme type and category from name
                    scheme_classification = self._classify_scheme(scheme['scheme_name'])
                    scheme.update(scheme_classification)
                    
                    schemes.append(scheme)
                
                except (ValueError, IndexError) as e:
                    logger.debug(f"Skipping line due to parsing error: {line[:50]}... Error: {e}")
                    continue
        
        return schemes
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string in DD-MMM-YYYY format"""
        try:
            return datetime.strptime(date_str, '%d-%b-%Y').date()
        except:
            try:
                return datetime.strptime(date_str, '%d-%m-%Y').date()
            except:
                return None
    
    def _classify_scheme(self, scheme_name: str) -> Dict:
        """
        Classify scheme type and category based on name
        Returns dict with scheme_type, category, is_direct
        """
        name_lower = scheme_name.lower()
        
        # Determine if direct plan
        is_direct = 'direct' in name_lower
        
        # Determine scheme type
        scheme_type = 'Other'
        category = 'Other'
        
        # Equity schemes
        if any(keyword in name_lower for keyword in ['equity', 'stock', 'midcap', 'largecap', 'smallcap', 'multicap', 'flexi cap', 'focused']):
            scheme_type = 'Equity'
            
            if 'large cap' in name_lower or 'largecap' in name_lower or 'bluechip' in name_lower:
                category = 'Large Cap Fund'
            elif 'mid cap' in name_lower or 'midcap' in name_lower:
                category = 'Mid Cap Fund'
            elif 'small cap' in name_lower or 'smallcap' in name_lower:
                category = 'Small Cap Fund'
            elif 'multi cap' in name_lower or 'multicap' in name_lower:
                category = 'Multi Cap Fund'
            elif 'flexi cap' in name_lower or 'flexicap' in name_lower:
                category = 'Flexi Cap Fund'
            elif 'focused' in name_lower:
                category = 'Focused Fund'
            elif 'dividend' in name_lower and 'yield' in name_lower:
                category = 'Dividend Yield Fund'
            elif 'value' in name_lower:
                category = 'Value Fund'
            elif 'contra' in name_lower:
                category = 'Contra Fund'
            elif 'elss' in name_lower or 'tax' in name_lower:
                category = 'ELSS'
            elif 'sectoral' in name_lower or 'thematic' in name_lower or 'pharma' in name_lower or 'banking' in name_lower or 'technology' in name_lower or 'infra' in name_lower:
                category = 'Sectoral/Thematic'
            else:
                category = 'Equity Scheme'
        
        # Debt schemes
        elif any(keyword in name_lower for keyword in ['debt', 'bond', 'income', 'gilt', 'liquid', 'money market', 'treasury', 'credit risk']):
            scheme_type = 'Debt'
            
            if 'liquid' in name_lower:
                category = 'Liquid Fund'
            elif 'overnight' in name_lower:
                category = 'Overnight Fund'
            elif 'ultra short' in name_lower:
                category = 'Ultra Short Duration Fund'
            elif 'short' in name_lower and 'duration' in name_lower:
                category = 'Short Duration Fund'
            elif 'low duration' in name_lower:
                category = 'Low Duration Fund'
            elif 'money market' in name_lower:
                category = 'Money Market Fund'
            elif 'corporate bond' in name_lower:
                category = 'Corporate Bond Fund'
            elif 'credit risk' in name_lower:
                category = 'Credit Risk Fund'
            elif 'banking' in name_lower and 'psu' in name_lower:
                category = 'Banking & PSU Fund'
            elif 'gilt' in name_lower:
                category = 'Gilt Fund'
            elif 'dynamic bond' in name_lower:
                category = 'Dynamic Bond'
            else:
                category = 'Debt Scheme'
        
        # Hybrid schemes
        elif any(keyword in name_lower for keyword in ['hybrid', 'balanced', 'aggressive', 'conservative', 'arbitrage', 'mip']):
            scheme_type = 'Hybrid'
            
            if 'aggressive' in name_lower:
                category = 'Aggressive Hybrid Fund'
            elif 'conservative' in name_lower:
                category = 'Conservative Hybrid Fund'
            elif 'balanced' in name_lower:
                category = 'Balanced Hybrid Fund'
            elif 'arbitrage' in name_lower:
                category = 'Arbitrage Fund'
            elif 'equity savings' in name_lower:
                category = 'Equity Savings'
            else:
                category = 'Hybrid Scheme'
        
        # Index/ETF
        elif any(keyword in name_lower for keyword in ['index', 'etf', 'nifty', 'sensex']):
            scheme_type = 'Index'
            
            if 'etf' in name_lower:
                category = 'ETF'
            else:
                category = 'Index Fund'
        
        # FoF
        elif 'fof' in name_lower or 'fund of funds' in name_lower:
            scheme_type = 'FoF'
            category = 'Fund of Funds'
        
        return {
            'scheme_type': scheme_type,
            'category': category,
            'is_direct': is_direct
        }
    
    def get_scheme_types_summary(self, schemes: List[Dict]) -> Dict:
        """Get summary of scheme types"""
        summary = {}
        
        for scheme in schemes:
            scheme_type = scheme.get('scheme_type', 'Other')
            summary[scheme_type] = summary.get(scheme_type, 0) + 1
        
        return summary
    
    def filter_schemes(
        self,
        schemes: List[Dict],
        scheme_type: Optional[str] = None,
        amc_name: Optional[str] = None,
        direct_only: bool = False,
        active_only: bool = True
    ) -> List[Dict]:
        """Filter schemes based on criteria"""
        filtered = schemes
        
        if scheme_type:
            filtered = [s for s in filtered if s.get('scheme_type') == scheme_type]
        
        if amc_name:
            filtered = [s for s in filtered if amc_name.lower() in s.get('amc_name', '').lower()]
        
        if direct_only:
            filtered = [s for s in filtered if s.get('is_direct')]
        
        if active_only:
            filtered = [s for s in filtered if s.get('nav') is not None]
        
        return filtered


def get_scraper() -> AMFIScraper:
    """Get an instance of AMFIScraper"""
    return AMFIScraper()


if __name__ == "__main__":
    # Test the scraper
    scraper = get_scraper()
    
    schemes = scraper.fetch_all_schemes_nav()
    print(f"Total schemes: {len(schemes)}")
    
    # Get summary
    summary = scraper.get_scheme_types_summary(schemes)
    print("\nScheme Types:")
    for scheme_type, count in summary.items():
        print(f"  {scheme_type}: {count}")
    
    # Filter examples
    equity_schemes = scraper.filter_schemes(schemes, scheme_type='Equity', direct_only=True)
    print(f"\nDirect Equity schemes: {len(equity_schemes)}")
    
    if equity_schemes:
        print("\nSample schemes:")
        for scheme in equity_schemes[:5]:
            print(f"  - {scheme['scheme_name']}: NAV {scheme['nav']}")
