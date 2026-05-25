"""
Holdings Data Normalizer
Ensures all holdings data follows standardized schema
"""
from typing import List, Dict, Optional
from datetime import datetime
from loguru import logger
import re
import uuid


class HoldingsNormalizer:
    """Normalize holdings data to standardized schema"""
    
    # Known sector mappings for consistency
    SECTOR_MAPPINGS = {
        'financial services': 'Financial Services',
        'finance': 'Financial Services',
        'banks': 'Financial Services',
        'banking': 'Financial Services',
        'it': 'Information Technology',
        'software': 'Information Technology',
        'technology': 'Information Technology',
        'oil & gas': 'Energy',
        'petroleum': 'Energy',
        'pharma': 'Pharmaceuticals',
        'healthcare': 'Healthcare',
        'fmcg': 'Consumer Goods',
        'consumer goods': 'Consumer Goods',
        'automobile': 'Automobiles',
        'auto': 'Automobiles',
        'telecom': 'Telecommunications',
        'construction': 'Infrastructure',
        'cement': 'Infrastructure'
    }
    
    # Asset type mappings
    ASSET_TYPE_MAPPINGS = {
        'equity': 'Equity',
        'eq': 'Equity',
        'shares': 'Equity',
        'debt': 'Debt',
        'bond': 'Debt',
        'bonds': 'Debt',
        'government securities': 'Debt',
        'g-sec': 'Debt',
        'cash': 'Cash',
        'liquid': 'Cash',
        'reit': 'REITs',
        'invit': 'InvITs'
    }
    
    def __init__(self):
        pass
    
    def _normalize_isin(self, isin: Optional[str]) -> Optional[str]:
        """
        Validate and normalize ISIN code
        ISIN format: 2 letter country code + 9 alphanumeric + 1 check digit
        Example: INE002A01018
        """
        if not isin:
            return None
        
        isin_clean = str(isin).strip().upper()
        
        # Remove any spaces or special characters
        isin_clean = re.sub(r'[^A-Z0-9]', '', isin_clean)
        
        # ISIN should be 12 characters
        if len(isin_clean) == 12 and isin_clean[:2].isalpha():
            return isin_clean
        
        return None
    
    def _normalize_sector(self, sector: Optional[str]) -> Optional[str]:
        """Normalize sector name to standard format"""
        if not sector:
            return None
        
        sector_lower = str(sector).strip().lower()
        
        # Check mappings
        for key, standard in self.SECTOR_MAPPINGS.items():
            if key in sector_lower:
                return standard
        
        # Title case if no mapping found
        return sector.strip().title()
    
    def _normalize_asset_type(self, asset_type: Optional[str]) -> str:
        """Normalize asset type to standard categories"""
        if not asset_type:
            return 'Equity'  # Default to equity
        
        asset_lower = str(asset_type).strip().lower()
        
        # Check mappings
        for key, standard in self.ASSET_TYPE_MAPPINGS.items():
            if key in asset_lower:
                return standard
        
        return 'Equity'  # Default
    
    def _validate_weight(self, weight: Optional[float]) -> Optional[float]:
        """Validate percentage weight"""
        if weight is None:
            return None
        
        try:
            weight_float = float(weight)
            
            # Weight should be between 0 and 100
            if 0 <= weight_float <= 100:
                return round(weight_float, 4)
            
            # If > 100, might be in decimal format (0.05 = 5%)
            if weight_float < 1:
                return round(weight_float * 100, 4)
            
            return None
        
        except:
            return None
    
    def _generate_unique_id(self, holding: Dict) -> str:
        """Generate unique ID for holding"""
        # Use combination of key fields
        key_parts = [
            holding.get('amc_code', ''),
            holding.get('scheme_name', ''),
            holding.get('security_name', ''),
            holding.get('isin', ''),
            holding.get('report_date', '')
        ]
        
        key_string = '|'.join(str(p) for p in key_parts if p)
        
        # Generate UUID from key string for reproducibility
        namespace = uuid.NAMESPACE_DNS
        return str(uuid.uuid5(namespace, key_string))
    
    def normalize(self, holdings: List[Dict]) -> List[Dict]:
        """
        Normalize list of holdings to standard schema
        
        Args:
            holdings: List of raw holdings dicts
        
        Returns:
            List of normalized holdings dicts
        """
        normalized = []
        skipped = 0
        
        for holding in holdings:
            # Skip if missing critical fields
            if not holding.get('security_name'):
                skipped += 1
                continue
            
            # Normalize ISIN
            isin = self._normalize_isin(holding.get('isin'))
            
            # Normalize sector
            sector = self._normalize_sector(holding.get('sector'))
            
            # Normalize asset type
            asset_type = self._normalize_asset_type(holding.get('asset_type'))
            
            # Validate weight
            weight_pct = self._validate_weight(holding.get('weight_pct'))
            
            # Clean and validate numeric fields
            quantity = holding.get('quantity')
            if quantity:
                try:
                    quantity = float(quantity)
                except:
                    quantity = None
            
            market_value = holding.get('market_value')
            if market_value:
                try:
                    market_value = float(market_value)
                except:
                    market_value = None
            
            # Build normalized holding
            normalized_holding = {
                'id': self._generate_unique_id(holding),
                'amc': holding.get('amc'),
                'amc_code': holding.get('amc_code'),
                'scheme_name': str(holding.get('scheme_name', '')).strip() or None,
                'scheme_code': holding.get('scheme_code'),
                'report_date': holding.get('report_date'),
                'security_name': str(holding.get('security_name', '')).strip(),
                'isin': isin,
                'sector': sector,
                'asset_type': asset_type,
                'quantity': quantity,
                'market_value': market_value,
                'weight_pct': weight_pct,
                'created_at': datetime.now().isoformat(),
                'data_quality_score': self._calculate_quality_score({
                    'has_isin': bool(isin),
                    'has_sector': bool(sector),
                    'has_weight': bool(weight_pct),
                    'has_quantity': bool(quantity),
                    'has_market_value': bool(market_value)
                })
            }
            
            normalized.append(normalized_holding)
        
        logger.info(f"✅ Normalized {len(normalized)} holdings ({skipped} skipped)")
        
        return normalized
    
    def _calculate_quality_score(self, fields: Dict[str, bool]) -> float:
        """
        Calculate data quality score (0-1)
        Based on completeness of key fields
        """
        weights = {
            'has_isin': 0.3,
            'has_sector': 0.2,
            'has_weight': 0.3,
            'has_quantity': 0.1,
            'has_market_value': 0.1
        }
        
        score = sum(weights[k] for k, v in fields.items() if v)
        return round(score, 2)
    
    def get_summary_stats(self, holdings: List[Dict]) -> Dict:
        """Generate summary statistics for normalized holdings"""
        if not holdings:
            return {}
        
        total_holdings = len(holdings)
        
        # Count by asset type
        asset_types = {}
        for h in holdings:
            at = h.get('asset_type', 'Unknown')
            asset_types[at] = asset_types.get(at, 0) + 1
        
        # Count with ISIN
        with_isin = sum(1 for h in holdings if h.get('isin'))
        
        # Count with sector
        with_sector = sum(1 for h in holdings if h.get('sector'))
        
        # Count with weight
        with_weight = sum(1 for h in holdings if h.get('weight_pct'))
        
        # Average quality score
        avg_quality = sum(h.get('data_quality_score', 0) for h in holdings) / total_holdings
        
        return {
            'total_holdings': total_holdings,
            'asset_types': asset_types,
            'with_isin': with_isin,
            'with_isin_pct': round(with_isin / total_holdings * 100, 1),
            'with_sector': with_sector,
            'with_sector_pct': round(with_sector / total_holdings * 100, 1),
            'with_weight': with_weight,
            'with_weight_pct': round(with_weight / total_holdings * 100, 1),
            'avg_quality_score': round(avg_quality, 2)
        }


if __name__ == "__main__":
    # Test normalizer
    from rich.console import Console
    from rich.table import Table
    
    console = Console()
    
    console.print("\n[cyan]Testing Holdings Normalizer...[/cyan]\n")
    
    # Sample data
    sample_holdings = [
        {
            'amc': 'Test AMC',
            'amc_code': 'TEST',
            'security_name': 'Reliance Industries Ltd',
            'isin': 'INE002A01018',
            'sector': 'oil & gas',
            'asset_type': 'eq',
            'weight_pct': 5.43,
            'report_date': '2026-05-31'
        },
        {
            'amc': 'Test AMC',
            'amc_code': 'TEST',
            'security_name': 'HDFC Bank',
            'isin': 'INE040A01034',
            'sector': 'banks',
            'asset_type': 'equity',
            'weight_pct': 4.21,
            'report_date': '2026-05-31'
        }
    ]
    
    normalizer = HoldingsNormalizer()
    normalized = normalizer.normalize(sample_holdings)
    
    # Show results
    table = Table(title="Normalized Holdings Sample")
    table.add_column("Security", style="cyan")
    table.add_column("ISIN", style="green")
    table.add_column("Sector", style="yellow")
    table.add_column("Type", style="blue")
    table.add_column("Quality", style="magenta")
    
    for h in normalized:
        table.add_row(
            h['security_name'],
            h['isin'] or 'N/A',
            h['sector'] or 'N/A',
            h['asset_type'],
            f"{h['data_quality_score']:.2f}"
        )
    
    console.print(table)
    
    # Show stats
    stats = normalizer.get_summary_stats(normalized)
    console.print(f"\n[green]Summary Statistics:[/green]")
    for key, value in stats.items():
        console.print(f"  {key}: {value}")
