"""
PDF Holdings Parser
Parses PDF files from AMCs using pdfplumber
"""
import pdfplumber
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional
from loguru import logger
from datetime import datetime
import re


class PDFParser:
    """Parse holdings from PDF files"""
    
    def __init__(self, header_mappings: Optional[Dict] = None):
        """
        Args:
            header_mappings: Dict mapping standard names to possible variations
        """
        self.header_mappings = header_mappings or {
            'scheme_name': ["scheme name", "scheme", "fund name", "plan"],
            'security_name': ["security name", "scrip name", "name of the security", "security"],
            'isin': ["isin", "isin code", "isin no"],
            'sector': ["sector", "industry", "industry sector"],
            'asset_type': ["asset class", "asset type", "type"],
            'quantity': ["quantity", "qty", "no. of shares"],
            'market_value': ["market value", "market cap", "value"],
            'weight_pct': ["% to nav", "weight", "% of nav", "portfolio %"]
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
    
    def _clean_value(self, value, value_type: str):
        """Clean and convert values"""
        if not value or value == '' or str(value).strip() == '':
            return None
        
        value_str = str(value).strip()
        
        if value_type in ['quantity', 'market_value', 'weight_pct']:
            # Remove commas, currency symbols, etc.
            cleaned = re.sub(r'[₹$,Rs%\s]', '', value_str)
            try:
                return float(cleaned)
            except:
                return None
        
        return value_str
    
    def _extract_tables_from_pdf(self, filepath: str) -> List[List[List[str]]]:
        """
        Extract all tables from PDF
        
        Returns:
            List of tables, where each table is a list of rows
        """
        all_tables = []
        
        try:
            with pdfplumber.open(filepath) as pdf:
                logger.info(f"📄 PDF has {len(pdf.pages)} pages")
                
                for page_num, page in enumerate(pdf.pages, 1):
                    logger.debug(f"   Processing page {page_num}")
                    
                    # Extract tables from page
                    tables = page.extract_tables()
                    
                    if tables:
                        all_tables.extend(tables)
                        logger.debug(f"   Found {len(tables)} tables on page {page_num}")
            
            logger.info(f"✅ Extracted {len(all_tables)} tables from PDF")
            return all_tables
        
        except Exception as e:
            logger.error(f"❌ Error extracting tables from PDF: {e}")
            return []
    
    def _identify_holdings_table(self, tables: List[List[List[str]]]) -> Optional[List[List[str]]]:
        """
        Identify which table contains holdings data
        
        Returns:
            The table most likely to contain holdings
        """
        best_table = None
        best_score = 0
        
        for table in tables:
            if not table or len(table) < 2:
                continue
            
            # Score table based on header row
            header_row = table[0] if table else []
            score = 0
            
            header_text = ' '.join(str(cell).lower() for cell in header_row if cell)
            
            # Look for key indicators
            if 'isin' in header_text:
                score += 3
            if any(keyword in header_text for keyword in ['security', 'scrip', 'instrument']):
                score += 2
            if any(keyword in header_text for keyword in ['% to nav', 'weight', 'portfolio']):
                score += 2
            if 'sector' in header_text:
                score += 1
            
            # Prefer tables with more rows (likely holdings data)
            score += min(len(table) / 10, 5)
            
            if score > best_score:
                best_score = score
                best_table = table
        
        if best_table:
            logger.info(f"✅ Identified holdings table (score: {best_score:.1f}, rows: {len(best_table)})")
        else:
            logger.warning("⚠️  Could not identify holdings table")
        
        return best_table
    
    def _table_to_dataframe(self, table: List[List[str]]) -> pd.DataFrame:
        """Convert table to pandas DataFrame"""
        if not table or len(table) < 2:
            return pd.DataFrame()
        
        # First row is header
        header = table[0]
        data = table[1:]
        
        # Create DataFrame
        df = pd.DataFrame(data, columns=header)
        
        # Normalize column names
        column_mapping = {}
        for col in df.columns:
            standard_name = self._normalize_column_name(col)
            if standard_name:
                column_mapping[col] = standard_name
        
        if column_mapping:
            df = df.rename(columns=column_mapping)
        
        return df
    
    def parse(
        self,
        filepath: str,
        amc_name: str,
        amc_code: str,
        report_date: Optional[str] = None
    ) -> List[Dict]:
        """
        Parse PDF file and extract holdings
        
        Args:
            filepath: Path to PDF file
            amc_name: AMC name
            amc_code: AMC code
            report_date: Report date (YYYY-MM-DD)
        
        Returns:
            List of holdings dicts
        """
        try:
            logger.info(f"📄 Parsing PDF file: {Path(filepath).name}")
            
            # Extract tables from PDF
            tables = self._extract_tables_from_pdf(filepath)
            
            if not tables:
                logger.error("❌ No tables found in PDF")
                return []
            
            # Identify holdings table
            holdings_table = self._identify_holdings_table(tables)
            
            if not holdings_table:
                logger.error("❌ Could not identify holdings table")
                return []
            
            # Convert to DataFrame
            df = self._table_to_dataframe(holdings_table)
            
            if df.empty:
                logger.error("❌ Empty DataFrame after conversion")
                return []
            
            logger.debug(f"   Columns found: {list(df.columns)}")
            
            # Extract holdings
            holdings = []
            
            for idx, row in df.iterrows():
                # Skip empty rows
                security_name = row.get('security_name')
                if not security_name or str(security_name).strip() == '':
                    continue
                
                # Skip header repetitions in multi-page tables
                if 'security name' in str(security_name).lower() or 'isin' in str(security_name).lower():
                    continue
                
                holding = {
                    'id': f"{amc_code}_{idx}_{datetime.now().strftime('%Y%m%d')}",
                    'amc': amc_name,
                    'amc_code': amc_code,
                    'report_date': report_date or datetime.now().strftime('%Y-%m-%d'),
                    'scheme_name': self._clean_value(row.get('scheme_name'), 'string'),
                    'security_name': self._clean_value(security_name, 'string'),
                    'isin': self._clean_value(row.get('isin'), 'string'),
                    'sector': self._clean_value(row.get('sector'), 'string'),
                    'asset_type': self._clean_value(row.get('asset_type'), 'string') or 'Equity',
                    'quantity': self._clean_value(row.get('quantity'), 'quantity'),
                    'market_value': self._clean_value(row.get('market_value'), 'market_value'),
                    'weight_pct': self._clean_value(row.get('weight_pct'), 'weight_pct')
                }
                
                holdings.append(holding)
            
            logger.success(f"✅ Extracted {len(holdings)} holdings from PDF")
            return holdings
        
        except Exception as e:
            logger.error(f"❌ Error parsing PDF file: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return []


if __name__ == "__main__":
    # Test parser
    from rich.console import Console
    console = Console()
    
    console.print("\n[cyan]Testing PDF Parser...[/cyan]\n")
    
    parser = PDFParser()
    
    console.print("[yellow]Parser initialized successfully[/yellow]")
    console.print("[dim]Run with actual PDF file to test parsing[/dim]\n")
