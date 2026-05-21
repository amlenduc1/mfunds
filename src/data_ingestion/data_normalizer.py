"""
Data normalization and storage helpers
Combines data from multiple sources and stores in database
"""
import time
from typing import List, Dict
from datetime import datetime
from sqlalchemy.orm import Session
from loguru import logger

import config
from ..database.models import (
    MutualFundScheme, Holding, NAVHistory,
    SectorAllocation, DataFetchLog, get_session
)
from .amfi_scraper import AMFIScraper
from .mfdata_client import MFDataClient

# Lazy import for Yahoo Finance (optional dependency)
try:
    from .yahoo_finance_client import YahooFinanceClient
    YAHOO_FINANCE_AVAILABLE = True
except ImportError:
    YAHOO_FINANCE_AVAILABLE = False
    YahooFinanceClient = None


class DataNormalizer:
    """Normalize and store data from various sources"""
    
    def __init__(self, session: Session = None, enable_yahoo_finance: bool = True):
        self.session = session or get_session()
        self.amfi = AMFIScraper()
        self.mfdata = MFDataClient()
        
        # Initialize Yahoo Finance client if available
        self.yahoo_finance = None
        if enable_yahoo_finance and YAHOO_FINANCE_AVAILABLE:
            try:
                self.yahoo_finance = YahooFinanceClient()
                logger.info("✅ Yahoo Finance client initialized")
            except Exception as e:
                logger.warning(f"⚠️  Could not initialize Yahoo Finance client: {e}")
        elif enable_yahoo_finance and not YAHOO_FINANCE_AVAILABLE:
            logger.warning("⚠️  Yahoo Finance not available. Install yahooquery: pip install yahooquery")
    
    def sync_schemes_from_amfi(self) -> int:
        """Fetch schemes from AMFI and update database"""
        start_time = datetime.now()
        logger.info("Starting AMFI scheme sync...")
        
        try:
            # Fetch from AMFI
            schemes = self.amfi.fetch_all_schemes_nav()
            
            if not schemes:
                logger.warning("No schemes fetched from AMFI")
                return 0
            
            count = 0
            for scheme_data in schemes:
                # Check if scheme exists
                existing = self.session.query(MutualFundScheme).filter(
                    MutualFundScheme.scheme_code == scheme_data['scheme_code']
                ).first()
                
                if existing:
                    # Update existing
                    existing.scheme_name = scheme_data['scheme_name']
                    existing.amc_name = scheme_data['amc_name']
                    existing.scheme_type = scheme_data.get('scheme_type')
                    existing.category = scheme_data.get('category')
                    existing.is_direct = scheme_data.get('is_direct', False)
                    existing.nav = scheme_data.get('nav')
                    existing.nav_date = scheme_data.get('nav_date')
                    existing.is_active = scheme_data.get('nav') is not None
                    existing.updated_at = datetime.utcnow()
                else:
                    # Create new
                    new_scheme = MutualFundScheme(
                        scheme_code=scheme_data['scheme_code'],
                        isin=scheme_data.get('isin_div_payout') or scheme_data.get('isin_div_reinvest'),
                        scheme_name=scheme_data['scheme_name'],
                        amc_name=scheme_data['amc_name'],
                        scheme_type=scheme_data.get('scheme_type'),
                        category=scheme_data.get('category'),
                        is_direct=scheme_data.get('is_direct', False),
                        nav=scheme_data.get('nav'),
                        nav_date=scheme_data.get('nav_date'),
                        is_active=scheme_data.get('nav') is not None
                    )
                    self.session.add(new_scheme)
                
                count += 1
                
                if count % 100 == 0:
                    self.session.commit()
                    logger.info(f"Processed {count}/{len(schemes)} schemes...")
            
            self.session.commit()
            
            # Log the fetch
            duration = (datetime.now() - start_time).total_seconds()
            log_entry = DataFetchLog(
                fetch_type='schemes',
                source='AMFI',
                status='success',
                records_fetched=count,
                duration_seconds=duration
            )
            self.session.add(log_entry)
            self.session.commit()
            
            logger.info(f"✅ Successfully synced {count} schemes from AMFI in {duration:.2f}s")
            return count
        
        except Exception as e:
            logger.error(f"Error syncing schemes from AMFI: {e}")
            self.session.rollback()
            
            # Log the failure
            log_entry = DataFetchLog(
                fetch_type='schemes',
                source='AMFI',
                status='failed',
                error_message=str(e),
                duration_seconds=(datetime.now() - start_time).total_seconds()
            )
            self.session.add(log_entry)
            self.session.commit()
            
            return 0
    
    def sync_holdings_for_scheme(self, scheme_code: str) -> int:
        """Fetch and store holdings for a specific scheme"""
        try:
            scheme = self.session.query(MutualFundScheme).filter(
                MutualFundScheme.scheme_code == scheme_code
            ).first()
            
            if not scheme:
                logger.warning(f"Scheme {scheme_code} not found in database")
                return 0
            
            # Fetch holdings from api.mfapi.in
            holdings_data = self.mfdata.get_scheme_holdings(scheme_code)
            
            if not holdings_data:
                logger.warning(f"No holdings data found for scheme {scheme_code}")
                return 0
            
            # Determine as_of_date (usually current date or from data)
            as_of_date = datetime.now().date()
            
            count = 0
            for holding_data in holdings_data:
                holding = Holding(
                    scheme_id=scheme.id,
                    as_of_date=as_of_date,
                    security_name=holding_data.get('security_name', ''),
                    isin=holding_data.get('isin'),
                    security_type=holding_data.get('asset_type', 'Equity'),
                    sector=holding_data.get('sector'),
                    industry=holding_data.get('industry'),
                    weightage=holding_data.get('weightage', 0),
                    market_value=holding_data.get('market_value')
                )
                self.session.add(holding)
                count += 1
            
            self.session.commit()
            logger.info(f"✅ Synced {count} holdings for scheme {scheme_code}")
            return count
        
        except Exception as e:
            logger.error(f"Error syncing holdings for scheme {scheme_code}: {e}")
            self.session.rollback()
            return 0
    
    def sync_holdings_bulk(self, limit: int = 100, equity_only: bool = True) -> Dict:
        """
        Sync holdings for multiple schemes
        
        Args:
            limit: Maximum number of schemes to process
            equity_only: If True, prioritize equity funds (more likely to have holdings data)
        """
        start_time = datetime.now()
        logger.info(f"Starting bulk holdings sync (limit: {limit}, equity_only: {equity_only})...")
        
        try:
            # Get active schemes without recent holdings
            query = self.session.query(MutualFundScheme).filter(
                MutualFundScheme.is_active == True
            )
            
            # Prioritize equity funds (they're more likely to have holdings data)
            if equity_only:
                query = query.filter(
                    MutualFundScheme.scheme_type.ilike('%equity%')
                )
                logger.info("Filtering for equity funds only")
            
            schemes = query.limit(limit).all()
            
            if not schemes:
                logger.warning("No schemes found matching criteria")
                return {
                    'total_holdings': 0,
                    'successful_schemes': 0,
                    'total_schemes': 0,
                    'duration_seconds': 0
                }
            
            total_holdings = 0
            successful_schemes = 0
            failed_schemes = []
            
            for idx, scheme in enumerate(schemes, 1):
                logger.info(f"Processing scheme {idx}/{len(schemes)}: {scheme.scheme_name}")
                
                try:
                    count = self.sync_holdings_for_scheme(scheme.scheme_code)
                    if count > 0:
                        total_holdings += count
                        successful_schemes += 1
                        logger.info(f"✅ Successfully fetched {count} holdings")
                    else:
                        failed_schemes.append(scheme.scheme_code)
                        logger.warning(f"⚠️ No holdings data for {scheme.scheme_code}")
                    
                    # Add delay between requests to avoid rate limiting
                    import time
                    time.sleep(config.API_DELAY_SECONDS)
                    
                except Exception as e:
                    failed_schemes.append(scheme.scheme_code)
                    logger.error(f"❌ Error processing scheme {scheme.scheme_code}: {e}")
                    continue
            
            # Log the fetch
            duration = (datetime.now() - start_time).total_seconds()
            
            status = 'success' if successful_schemes > 0 else 'failed'
            log_entry = DataFetchLog(
                fetch_type='holdings',
                source='api.mfapi.in',
                status=status,
                records_fetched=total_holdings,
                duration_seconds=duration
            )
            self.session.add(log_entry)
            self.session.commit()
            
            logger.info(f"✅ Bulk sync complete: {total_holdings} holdings from {successful_schemes}/{len(schemes)} schemes in {duration:.2f}s")
            if failed_schemes:
                logger.warning(f"⚠️ {len(failed_schemes)} schemes failed")
            
            return {
                'total_holdings': total_holdings,
                'successful_schemes': successful_schemes,
                'failed_schemes': len(failed_schemes),
                'total_schemes': len(schemes),
                'duration_seconds': duration
            }
        
        except Exception as e:
            logger.error(f"Error in bulk holdings sync: {e}")
            self.session.rollback()
            return {'error': str(e)}
    
    def sync_holdings_from_yahoo_finance(self, scheme_code: str) -> int:
        """Fetch and store holdings for a specific scheme using Yahoo Finance
        
        Args:
            scheme_code: AMFI scheme code
            
        Returns:
            Number of holdings stored
        """
        if not self.yahoo_finance:
            logger.warning("Yahoo Finance client not available")
            return 0
        
        try:
            scheme = self.session.query(MutualFundScheme).filter(
                MutualFundScheme.scheme_code == scheme_code
            ).first()
            
            if not scheme:
                logger.warning(f"Scheme {scheme_code} not found in database")
                return 0
            
            # Check if ticker mapping exists
            ticker = self.yahoo_finance.get_ticker_symbol(scheme_code)
            if not ticker:
                logger.warning(f"No Yahoo Finance ticker mapping for scheme {scheme_code}")
                return 0
            
            logger.info(f"Fetching holdings from Yahoo Finance for {scheme_code} (ticker: {ticker})")
            
            # Fetch complete data
            fund_data = self.yahoo_finance.get_fund_complete_data(scheme_code)
            
            if not fund_data:
                logger.warning(f"No data returned from Yahoo Finance for {scheme_code}")
                return 0
            
            as_of_date = datetime.now().date()
            holdings_count = 0
            
            # Store holdings
            holdings = fund_data.get('holdings', [])
            if holdings:
                # Delete existing holdings for this date
                self.session.query(Holding).filter(
                    Holding.scheme_id == scheme.id,
                    Holding.as_of_date == as_of_date
                ).delete()
                
                for holding_data in holdings:
                    holding = Holding(
                        scheme_id=scheme.id,
                        as_of_date=as_of_date,
                        security_name=holding_data.get('security_name', ''),
                        isin=None,  # Yahoo Finance doesn't provide ISIN
                        security_type='Equity',
                        sector=None,  # Sector is aggregate, not per-holding
                        industry=None,
                        weightage=holding_data.get('weightage', 0),
                        market_value=holding_data.get('value'),
                        quantity=holding_data.get('shares')
                    )
                    self.session.add(holding)
                    holdings_count += 1
                
                self.session.commit()
                logger.info(f"✅ Stored {holdings_count} holdings from Yahoo Finance")
            
            # Store sector allocation
            sector_weights = fund_data.get('sector_weights', {})
            if sector_weights:
                # Delete existing sector allocations for this date
                self.session.query(SectorAllocation).filter(
                    SectorAllocation.scheme_id == scheme.id,
                    SectorAllocation.as_of_date == as_of_date
                ).delete()
                
                sector_count = 0
                for sector_name, weightage in sector_weights.items():
                    sector_alloc = SectorAllocation(
                        scheme_id=scheme.id,
                        as_of_date=as_of_date,
                        sector=sector_name,
                        allocation_percentage=weightage
                    )
                    self.session.add(sector_alloc)
                    sector_count += 1
                
                self.session.commit()
                logger.info(f"✅ Stored {sector_count} sector allocations from Yahoo Finance")
            
            # Store performance data (expense ratio, etc.) in scheme table
            performance = fund_data.get('performance', {})
            if performance:
                updated = False
                
                # Update expense ratio if available
                if 'expense_ratio' in performance and performance['expense_ratio'] is not None:
                    # Yahoo Finance returns expense ratio as decimal (e.g., 0.0075 for 0.75%)
                    # Convert to percentage for storage
                    expense_ratio_pct = performance['expense_ratio'] * 100
                    scheme.expense_ratio = round(expense_ratio_pct, 2)
                    updated = True
                    logger.info(f"✅ Updated expense ratio: {scheme.expense_ratio}%")
                
                # Note: Yahoo Finance doesn't provide AUM for Indian mutual funds
                # AUM must be sourced from AMFI monthly reports or other providers
                
                if updated:
                    scheme.updated_at = datetime.utcnow()
                    self.session.commit()
            
            # Log the fetch
            log_entry = DataFetchLog(
                fetch_type='holdings',
                source='Yahoo Finance',
                status='success',
                records_fetched=holdings_count
            )
            self.session.add(log_entry)
            self.session.commit()
            
            return holdings_count
        
        except Exception as e:
            logger.error(f"Error syncing holdings from Yahoo Finance for {scheme_code}: {e}")
            self.session.rollback()
            return 0
    
    def calculate_and_store_sector_allocations(self, scheme_id: int) -> int:
        """Calculate sector allocations from holdings and store"""
        try:
            # Get latest holdings
            latest_date = self.session.query(Holding.as_of_date).filter(
                Holding.scheme_id == scheme_id
            ).order_by(Holding.as_of_date.desc()).first()
            
            if not latest_date:
                return 0
            
            latest_date = latest_date[0]
            
            # Get holdings for that date
            holdings = self.session.query(Holding).filter(
                Holding.scheme_id == scheme_id,
                Holding.as_of_date == latest_date
            ).all()
            
            # Calculate sector allocations
            sector_alloc = {}
            for holding in holdings:
                sector = holding.sector or 'Other'
                sector_alloc[sector] = sector_alloc.get(sector, 0) + (holding.weightage or 0)
            
            # Store sector allocations
            count = 0
            for sector, allocation in sector_alloc.items():
                sector_obj = SectorAllocation(
                    scheme_id=scheme_id,
                    as_of_date=latest_date,
                    sector=sector,
                    allocation_percentage=allocation
                )
                self.session.add(sector_obj)
                count += 1
            
            self.session.commit()
            logger.info(f"✅ Stored {count} sector allocations for scheme {scheme_id}")
            return count
        
        except Exception as e:
            logger.error(f"Error calculating sector allocations: {e}")
            self.session.rollback()
            return 0
    
    def normalize_security_names(self):
        """Normalize security names across holdings (remove Ltd., Limited, etc.)"""
        try:
            holdings = self.session.query(Holding).all()
            
            count = 0
            for holding in holdings:
                original_name = holding.security_name
                normalized = self._normalize_name(original_name)
                
                if normalized != original_name:
                    holding.security_name = normalized
                    count += 1
            
            self.session.commit()
            logger.info(f"✅ Normalized {count} security names")
            return count
        
        except Exception as e:
            logger.error(f"Error normalizing security names: {e}")
            self.session.rollback()
            return 0
    
    def _normalize_name(self, name: str) -> str:
        """Normalize a security name"""
        if not name:
            return name
        
        # Remove common suffixes
        suffixes = [' LIMITED', ' LTD', ' LTD.', ' PVT', ' PVT.', ' PRIVATE']
        name_upper = name.upper()
        
        for suffix in suffixes:
            if name_upper.endswith(suffix):
                name = name[:-len(suffix)].strip()
                break
        
        return name.strip()


def get_normalizer() -> DataNormalizer:
    """Get an instance of DataNormalizer"""
    return DataNormalizer()


if __name__ == "__main__":
    normalizer = get_normalizer()
    
    # Test scheme sync
    print("Syncing schemes from AMFI...")
    count = normalizer.sync_schemes_from_amfi()
    print(f"Synced {count} schemes")
