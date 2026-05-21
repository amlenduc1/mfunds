"""
Fetch mutual fund data script
Downloads schemes and holdings from AMFI and mfdata.in
"""
import sys
import argparse
from pathlib import Path
from time import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_ingestion import get_normalizer
from src.database import queries, get_session
from loguru import logger
import config

def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Fetch mutual fund data from AMFI and mfdata.in")
    parser.add_argument("--limit", type=int, default=None, 
                       help="Number of schemes to fetch holdings for (default: prompt user)")
    parser.add_argument("--skip-schemes", action="store_true",
                       help="Skip fetching schemes from AMFI")
    args = parser.parse_args()
    
    print("🚀 MFunds AI - Data Fetching Script")
    print("=" * 70)
    
    # Configure logging
    logger.add(
        config.LOG_FILE,
        rotation="1 day",
        retention="7 days",
        level=config.LOG_LEVEL
    )
    
    normalizer = get_normalizer()
    
    # Step 1: Fetch schemes from AMFI
    if not args.skip_schemes:
        print("\n📥 Step 1: Fetching schemes from AMFI...")
        print("-" * 70)
        
        start_time = time()
        scheme_count = normalizer.sync_schemes_from_amfi()
        duration = time() - start_time
        
        print(f"✅ Fetched {scheme_count} schemes in {duration:.2f} seconds")
    else:
        print("\n⏭️  Step 1: Skipping scheme fetch (--skip-schemes flag)")
    
    # Step 2: Fetch holdings for top schemes
    print("\n📥 Step 2: Fetching holdings for schemes...")
    print("-" * 70)
    
    # Determine limit
    if args.limit is not None:
        limit = args.limit
        print(f"Using limit from command line: {limit}")
    else:
        print("⚠️  This will take 15-30 minutes depending on API response times")
        response = input("\nHow many schemes to fetch holdings for? (Recommended: 100-500): ").strip()
        
        try:
            limit = int(response)
            if limit < 1:
                limit = 100
        except:
            limit = 100
    
    print(f"\n🔄 Fetching holdings for up to {limit} schemes...")
    
    start_time = time()
    result = normalizer.sync_holdings_bulk(limit=limit)
    duration = time() - start_time
    
    print(f"\n✅ Holdings fetch complete!")
    print(f"   Total holdings: {result.get('total_holdings', 0)}")
    print(f"   Successful schemes: {result.get('successful_schemes', 0)}")
    print(f"   Total schemes attempted: {result.get('total_schemes', 0)}")
    print(f"   Duration: {duration:.2f} seconds ({duration/60:.1f} minutes)")
    
    # Step 3: Calculate sector allocations
    print("\n📊 Step 3: Calculating sector allocations...")
    print("-" * 70)
    
    session = get_session()
    schemes = queries.get_all_schemes(session, active_only=True)
    
    calculated_count = 0
    for scheme in schemes[:limit]:
        holdings = queries.get_latest_holdings(session, scheme.id)
        if holdings:
            count = normalizer.calculate_and_store_sector_allocations(scheme.id)
            if count > 0:
                calculated_count += 1
    
    print(f"✅ Calculated sector allocations for {calculated_count} schemes")
    
    # Final statistics
    print("\n📊 Final Database Statistics")
    print("=" * 70)
    
    stats = queries.get_scheme_statistics(session)
    
    print(f"Total Schemes:        {stats.get('total_schemes', 0)}")
    print(f"Active Schemes:       {stats.get('active_schemes', 0)}")
    print(f"Total AMCs:           {stats.get('total_amcs', 0)}")
    print(f"Schemes with Holdings: {stats.get('schemes_with_holdings', 0)}")
    print(f"Latest Holdings Date:  {stats.get('latest_holdings_date', 'N/A')}")
    
    print("\n" + "=" * 70)
    print("🎉 Data fetch complete!")
    print("\nNext steps:")
    print("1. Start the application: streamlit run app.py")
    print("2. Set up monthly updates: python scripts\\update_holdings.py")
    print("=" * 70)

if __name__ == "__main__":
    main()
