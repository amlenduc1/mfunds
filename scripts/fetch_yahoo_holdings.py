"""
Fetch mutual fund holdings using Yahoo Finance
Based on: https://medium.com/@TejasEkawade/getting-and-analyzing-mutual-funds-in-python-c2d0feb09881

This script demonstrates how to:
1. Fetch top holdings (stocks) for mutual funds
2. Get sector allocation data
3. Store holdings in the database

Usage:
    # Fetch holdings for a specific scheme
    python scripts/fetch_yahoo_holdings.py --scheme-code 118989
    
    # Fetch holdings for multiple schemes
    python scripts/fetch_yahoo_holdings.py --scheme-codes 118989,125307,127039
    
    # Fetch holdings for all schemes with ticker mappings
    python scripts/fetch_yahoo_holdings.py --all
    
    # Test the Yahoo Finance connection
    python scripts/fetch_yahoo_holdings.py --test
"""
import sys
import argparse
import time
from pathlib import Path
from datetime import datetime
from typing import List

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_ingestion import get_yahoo_client
from src.database import get_session, MutualFundScheme, Holding, SectorAllocation
from loguru import logger


def fetch_holdings_for_scheme(scheme_code: str, session) -> bool:
    """Fetch and store holdings for a specific scheme using Yahoo Finance
    
    Args:
        scheme_code: AMFI scheme code
        session: Database session
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'='*70}")
    print(f"📊 Fetching holdings for scheme: {scheme_code}")
    print(f"{'='*70}")
    
    try:
        # Get scheme from database
        scheme = session.query(MutualFundScheme).filter(
            MutualFundScheme.scheme_code == scheme_code
        ).first()
        
        if not scheme:
            print(f"❌ Scheme {scheme_code} not found in database")
            print(f"   Run 'python scripts/init_database.py' first to sync schemes")
            return False
        
        print(f"✅ Found scheme: {scheme.scheme_name}")
        print(f"   AMC: {scheme.amc_name}")
        
        # Initialize Yahoo Finance client
        yahoo_client = get_yahoo_client()
        
        # Check if ticker mapping exists
        ticker = yahoo_client.get_ticker_symbol(scheme_code)
        if not ticker:
            print(f"⚠️  No Yahoo Finance ticker mapping found for scheme {scheme_code}")
            print(f"   This scheme may not be available on Yahoo Finance")
            return False
        
        print(f"✅ Yahoo Finance ticker: {ticker}")
        
        # Fetch complete data
        print(f"\n📥 Fetching data from Yahoo Finance...")
        fund_data = yahoo_client.get_fund_complete_data(scheme_code)
        
        if not fund_data:
            print(f"❌ Failed to fetch data from Yahoo Finance")
            return False
        
        # Store holdings
        holdings = fund_data.get('holdings', [])
        if holdings:
            print(f"\n💾 Storing {len(holdings)} holdings...")
            
            as_of_date = datetime.now().date()
            
            # Delete existing holdings for this date
            session.query(Holding).filter(
                Holding.scheme_id == scheme.id,
                Holding.as_of_date == as_of_date
            ).delete()
            
            count = 0
            for holding_data in holdings:
                holding = Holding(
                    scheme_id=scheme.id,
                    as_of_date=as_of_date,
                    security_name=holding_data.get('security_name', ''),
                    isin=None,  # Yahoo Finance doesn't provide ISIN
                    security_type='Equity',  # Assume equity for stocks
                    sector=None,  # Sector info is aggregate, not per-holding
                    industry=None,
                    weightage=holding_data.get('weightage', 0),
                    market_value=holding_data.get('value'),
                    quantity=holding_data.get('shares')
                )
                session.add(holding)
                count += 1
            
            session.commit()
            print(f"✅ Stored {count} holdings")
            
            # Show top 5
            print(f"\n📈 Top 5 Holdings:")
            for i, h in enumerate(holdings[:5], 1):
                print(f"   {i}. {h['security_name']}: {h['weightage']:.2f}%")
        else:
            print(f"⚠️  No holdings data available")
        
        # Store sector allocation
        sector_weights = fund_data.get('sector_weights', {})
        if sector_weights:
            print(f"\n💾 Storing sector allocation for {len(sector_weights)} sectors...")
            
            as_of_date = datetime.now().date()
            
            # Delete existing sector allocations for this date
            session.query(SectorAllocation).filter(
                SectorAllocation.scheme_id == scheme.id,
                SectorAllocation.as_of_date == as_of_date
            ).delete()
            
            count = 0
            for sector_name, weightage in sector_weights.items():
                sector_alloc = SectorAllocation(
                    scheme_id=scheme.id,
                    as_of_date=as_of_date,
                    sector=sector_name,
                    allocation_percentage=weightage
                )
                session.add(sector_alloc)
                count += 1
            
            session.commit()
            print(f"✅ Stored {count} sector allocations")
            
            # Show top 3 sectors
            print(f"\n📊 Top 3 Sectors:")
            sorted_sectors = sorted(sector_weights.items(), key=lambda x: x[1], reverse=True)[:3]
            for i, (sector, weight) in enumerate(sorted_sectors, 1):
                print(f"   {i}. {sector}: {weight:.2f}%")
        else:
            print(f"⚠️  No sector allocation data available")
        
        # Store performance metrics in scheme table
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
            
            if updated:
                scheme.updated_at = datetime.utcnow()
                session.commit()
            
            # Display performance metrics
            print(f"\n💰 Performance Metrics:")
            for key, value in performance.items():
                if value is not None:
                    if 'return' in key:
                        print(f"   {key}: {value:.2f}%")
                    elif 'expense' in key or 'ratio' in key:
                        print(f"   {key}: {value:.2f}%")
                    else:
                        print(f"   {key}: {value}")
        
        print(f"\n✅ Successfully processed scheme {scheme_code}")
        return True
        
    except Exception as e:
        logger.error(f"Error processing scheme {scheme_code}: {e}")
        print(f"❌ Error: {e}")
        session.rollback()
        return False


def test_yahoo_connection():
    """Test Yahoo Finance connection and ticker mapping"""
    print(f"\n{'='*70}")
    print(f"🧪 Testing Yahoo Finance Connection")
    print(f"{'='*70}")
    
    yahoo_client = get_yahoo_client()
    
    # Test with known scheme: HDFC Mid-Cap Opportunities Fund
    test_scheme = "118989"
    
    print(f"\n📋 Test scheme: {test_scheme} (HDFC Mid-Cap Opportunities Fund)")
    
    ticker = yahoo_client.get_ticker_symbol(test_scheme)
    if ticker:
        print(f"✅ Ticker mapping loaded: {ticker}")
        
        # Try fetching data
        print(f"\n📥 Attempting to fetch holdings...")
        holdings = yahoo_client.get_top_holdings(test_scheme)
        
        if holdings:
            print(f"✅ Successfully fetched {len(holdings)} holdings")
            print(f"\nTop 3 Holdings:")
            for h in holdings[:3]:
                print(f"  - {h['security_name']}: {h['weightage']:.2f}%")
        else:
            print(f"⚠️  No holdings data returned (scheme may not be available on Yahoo Finance)")
        
        print(f"\n📥 Attempting to fetch sector weights...")
        sectors = yahoo_client.get_sector_weights(test_scheme)
        
        if sectors:
            print(f"✅ Successfully fetched {len(sectors)} sectors")
            sorted_sectors = sorted(sectors.items(), key=lambda x: x[1], reverse=True)[:3]
            print(f"\nTop 3 Sectors:")
            for sector, weight in sorted_sectors:
                print(f"  - {sector}: {weight:.2f}%")
        else:
            print(f"⚠️  No sector data returned")
        
        print(f"\n✅ Yahoo Finance connection test complete")
    else:
        print(f"❌ No ticker mapping found for test scheme {test_scheme}")
        print(f"   Ticker mappings may not have loaded from GitHub")
        print(f"\n💡 Check:")
        print(f"   1. Internet connection")
        print(f"   2. GitHub repository: https://github.com/NayakwadiS/Forecasting_Mutual_Funds")


def main():
    parser = argparse.ArgumentParser(
        description="Fetch mutual fund holdings using Yahoo Finance",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test connection
  python scripts/fetch_yahoo_holdings.py --test
  
  # Fetch single scheme
  python scripts/fetch_yahoo_holdings.py --scheme-code 118989
  
  # Fetch multiple schemes
  python scripts/fetch_yahoo_holdings.py --scheme-codes 118989,125307,127039
        """
    )
    
    parser.add_argument(
        '--scheme-code',
        type=str,
        help='Single scheme code to fetch holdings for'
    )
    
    parser.add_argument(
        '--scheme-codes',
        type=str,
        help='Comma-separated list of scheme codes'
    )
    
    parser.add_argument(
        '--all',
        action='store_true',
        help='Fetch holdings for all schemes with ticker mappings'
    )
    
    parser.add_argument(
        '--test',
        action='store_true',
        help='Test Yahoo Finance connection'
    )
    
    args = parser.parse_args()
    
    # Test mode
    if args.test:
        test_yahoo_connection()
        return
    
    # Determine scheme codes to process
    scheme_codes: List[str] = []
    
    if args.scheme_code:
        scheme_codes = [args.scheme_code]
    elif args.scheme_codes:
        scheme_codes = [code.strip() for code in args.scheme_codes.split(',')]
    elif args.all:
        print("\n📋 Fetching all schemes with Yahoo Finance ticker mappings...")
        yahoo_client = get_yahoo_client()
        mapped_codes = yahoo_client.get_all_mapped_scheme_codes()
        
        if not mapped_codes:
            print("❌ No ticker mappings available")
            print("\nTo add ticker mappings, use:")
            print('  client.add_ticker_mapping("SCHEME_CODE", "TICKER.BO")')
            return
        
        # Verify schemes exist in database
        session = get_session()
        scheme_codes = []
        
        for code in mapped_codes:
            scheme = session.query(MutualFundScheme).filter(
                MutualFundScheme.scheme_code == code
            ).first()
            
            if scheme:
                scheme_codes.append(code)
            else:
                print(f"⚠️  Scheme {code} has ticker mapping but not found in database (skipping)")
        
        print(f"✅ Found {len(scheme_codes)} schemes with ticker mappings in database")
        
        if not scheme_codes:
            print("\n❌ No valid schemes to process")
            print("   Run: python scripts/init_database.py to sync schemes")
            return
    else:
        parser.print_help()
        return
    
    # Process schemes
    print(f"\n🚀 MFunds AI - Yahoo Finance Holdings Fetcher")
    print(f"{'='*70}")
    print(f"Schemes to process: {len(scheme_codes)}")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    session = get_session()
    
    success_count = 0
    fail_count = 0
    
    for idx, scheme_code in enumerate(scheme_codes):
        if fetch_holdings_for_scheme(scheme_code, session):
            success_count += 1
        else:
            fail_count += 1
        
        # Add delay between schemes to avoid rate limiting (except for last scheme)
        if idx < len(scheme_codes) - 1:
            delay = 10.0
            print(f"\n⏳ Waiting {delay:.0f}s before next scheme...\n")
            time.sleep(delay)
    
    # Summary
    print(f"\n{'='*70}")
    print(f"📊 Summary")
    print(f"{'='*70}")
    print(f"✅ Successful: {success_count}")
    print(f"❌ Failed: {fail_count}")
    print(f"Total: {len(scheme_codes)}")
    print(f"\nCompleted at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
