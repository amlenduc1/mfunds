"""
Excel Holdings Parser
Parses XLSX/XLS files from AMCs
"""
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional
from loguru import logger
from datetime import datetime
import re


class ExcelParser:
    """Parse holdings from Excel files"""
    
    def __init__(self, header_mappings: Optional[Dict] = None):
        """
        Args:
            header_mappings: Dict mapping standard names to possible variations
        """
        self.header_mappings = header_mappings or {
            'scheme_name': ["scheme name", "scheme", "fund name", "plan", "scheme code and name"],
            'security_name': ["security name", "scrip name", "name of the security", "security", "instrument name"],
            'isin': ["isin", "isin code", "isin no", "isin number"],
            'sector': ["sector", "industry", "industry sector", "sector name"],
            'asset_type': ["asset class", "asset type", "type", "category"],
            'quantity': ["quantity", "qty", "no. of shares", "shares", "units"],
            'market_value': ["market value", "market cap", "value", "amount"],
            'weight_pct': ["% to nav", "weight", "% of nav", "portfolio %", "% to aum", "weightage"]
        }
    
    def _normalize_column_name(self, col_name: str) -> Optional[str]:
        """Map column name to standard name"""
        if not col_name:
            return None
        
        col_lower = str(col_name).strip().lower()
        
        for standard_name, variations in self.header_mappings.items():
            for variation in variations:
                if variation in col_lower:
                    return standard_name
        
        return None
    
    def _detect_header_row(self, df: pd.DataFrame) -> int:
        """Find the row number containing column headers"""
        for idx in range(min(10, len(df))):  # Check first 10 rows
            row = df.iloc[idx]
            
            # Check if row contains header-like values
            header_count = 0
            for col in row:
                if isinstance(col, str):
                    col_lower = col.lower()
                    if any(keyword in col_lower for keyword in ['isin', 'security', 'scheme', 'sector', 'weight']):
                        header_count += 1
            
            if header_count >= 2:  # At least 2 header columns found
                return idx
        
        return 0  # Default to first row
    
    def _clean_value(self, value, value_type: str):
        """Clean and convert values"""
        if pd.isna(value) or value is None or value == '':
            return None
        
        if value_type in ['quantity', 'market_value', 'weight_pct']:
            # Convert to numeric, removing commas and other characters
            if isinstance(value, str):
                # Remove currency symbols, commas, percentage signs
                cleaned = re.sub(r'[₹$,Rs%\s]', '', value)
                try:
                    return float(cleaned)
                except:
                    return None
            return float(value) if value else None
        
        return str(value).strip()
    
    def parse(
        self, 
        filepath: str, 
        amc_name: str,
        amc_code: str,
        report_date: Optional[str] = None
    ) -> List[Dict]:
        """
        Parse Excel file and extract holdings
        
        Args:
            filepath: Path to Excel file
            amc_name: AMC name
            amc_code: AMC code
            report_date: Report date (YYYY-MM-DD), auto-detected if None
        
        Returns:
            List of holdings dicts
        """
        try:
            logger.info(f"📊 Parsing Excel file: {Path(filepath).name}")
            
            # Try to read Excel file (supports both XLS and XLSX)
            try:
                df = pd.read_excel(filepath, sheet_name=0)  # First sheet
            except Exception as e:
                logger.warning(f"⚠️  Failed to parse first sheet, trying all sheets...")
                # Try reading all sheets and find the one with most data
                all_sheets = pd.read_excel(filepath, sheet_name=None)
                df = max(all_sheets.values(), key=len)  # Get sheet with most rows
            
            # Detect header row
            header_row_idx = self._detect_header_row(df)
            
            if header_row_idx > 0:
                df.columns = df.iloc[header_row_idx]
                df = df.iloc[header_row_idx + 1:]  # Skip header row
                df.reset_index(drop=True, inplace=True)
            
            # Normalize column names
            column_mapping = {}
            for col in df.columns:
                standard_name = self._normalize_column_name(col)
                if standard_name:
                    column_mapping[col] = standard_name
            
            if not column_mapping:
                logger.error(f"❌ Could not detect any standard columns in {filepath}")
                return []
            
            df = df.rename(columns=column_mapping)
            logger.debug(f"   Mapped columns: {list(column_mapping.values())}")
            
            # Extract holdings
            holdings = []
            
            for idx, row in df.iterrows():
                # Skip empty rows
                if pd.isna(row.get('security_name')) or not row.get('security_name'):
                    continue
                
                # Basic validation - must have security name and at least one other field
                if not any([row.get('isin'), row.get('weight_pct'), row.get('market_value')]):
                    continue
                
                holding = {
                    'id': f"{amc_code}_{idx}_{datetime.now().strftime('%Y%m%d')}",
                    'amc': amc_name,
                    'amc_code': amc_code,
                    'report_date': report_date or datetime.now().strftime('%Y-%m-%d'),
                    'scheme_name': self._clean_value(row.get('scheme_name'), 'string'),
                    'security_name': self._clean_value(row.get('security_name'), 'string'),
                    'isin': self._clean_value(row.get('isin'), 'string'),
                    'sector': self._clean_value(row.get('sector'), 'string'),
                    'asset_type': self._clean_value(row.get('asset_type'), 'string') or 'Equity',
                    'quantity': self._clean_value(row.get('quantity'), 'quantity'),
                    'market_value': self._clean_value(row.get('market_value'), 'market_value'),
                    'weight_pct': self._clean_value(row.get('weight_pct'), 'weight_pct')
                }
                
                holdings.append(holding)
            
            logger.success(f"✅ Extracted {len(holdings)} holdings from Excel")
            return holdings
        
        except Exception as e:
            logger.error(f"❌ Error parsing Excel file: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return []


if __name__ == "__main__":
    # Test parser
    from rich.console import Console
    console = Console()
    
    console.print("\n[cyan]Testing Excel Parser...[/cyan]\n")
    
    parser = ExcelParser()
    
    # Would need actual file to test
    console.print("[yellow]Parser initialized successfully[/yellow]")
    console.print("[dim]Run with actual Excel file to test parsing[/dim]\n")
