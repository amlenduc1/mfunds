"""
Monthly data update script
Updates schemes and holdings with latest data
"""
import sys
from pathlib import Path
from time import time
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_ingestion import get_normalizer
from src.database import queries, get_session
from loguru import logger
import config

def main():
    print("🔄 MFunds AI - Monthly Data Update")
    print("=" * 70)
    print(f"Update started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Configure logging
    logger.add(
        config.LOG_FILE,
        rotation="1 day",
        retention="30 days",
        level=config.LOG_LEVEL
    )
    
    normalizer = get_normalizer()
    session = get_session()
    
    # Update schemes
    print("\n📥 Updating schemes from AMFI...")
    start_time = time()
    scheme_count = normalizer.sync_schemes_from_amfi()
    duration = time() - start_time
    print(f"✅ Updated {scheme_count} schemes in {duration:.2f} seconds")
    
    # Update holdings for schemes that already have data
    print("\n📥 Updating holdings...")
    print("⚠️  This may take 30-60 minutes")
    
    # Get schemes with existing holdings
    stats = queries.get_scheme_statistics(session)
    schemes_with_holdings = stats.get('schemes_with_holdings', 0)
    
    print(f"📊 Updating holdings for {schemes_with_holdings} schemes...")
    
    start_time = time()
    result = normalizer.sync_holdings_bulk(limit=schemes_with_holdings)
    duration = time() - start_time
    
    print(f"\n✅ Holdings update complete!")
    print(f"   Total holdings: {result.get('total_holdings', 0)}")
    print(f"   Successful schemes: {result.get('successful_schemes', 0)}")
    print(f"   Duration: {duration:.2f} seconds ({duration/60:.1f} minutes)")
    
    # Update sector allocations
    print("\n📊 Updating sector allocations...")
    
    schemes = queries.get_all_schemes(session, active_only=True)
    calculated_count = 0
    
    for scheme in schemes[:result.get('successful_schemes', 0)]:
        holdings = queries.get_latest_holdings(session, scheme.id)
        if holdings:
            count = normalizer.calculate_and_store_sector_allocations(scheme.id)
            if count > 0:
                calculated_count += 1
    
    print(f"✅ Updated sector allocations for {calculated_count} schemes")
    
    # Normalize security names
    print("\n🔧 Normalizing security names...")
    normalized_count = normalizer.normalize_security_names()
    print(f"✅ Normalized {normalized_count} security names")
    
    # Final statistics
    print("\n📊 Updated Database Statistics")
    print("=" * 70)
    
    stats = queries.get_scheme_statistics(session)
    
    print(f"Total Schemes:         {stats.get('total_schemes', 0)}")
    print(f"Active Schemes:        {stats.get('active_schemes', 0)}")
    print(f"Total AMCs:            {stats.get('total_amcs', 0)}")
    print(f"Schemes with Holdings: {stats.get('schemes_with_holdings', 0)}")
    print(f"Latest Holdings Date:  {stats.get('latest_holdings_date', 'N/A')}")
    
    # Data fetch logs
    print("\n📋 Recent Data Fetches:")
    fetch_status = queries.get_latest_data_fetch_status(session)
    for fetch_type, status in fetch_status.items():
        print(f"   {fetch_type}: {status['status']} ({status['date']})")
    
    print("\n" + "=" * 70)
    print(f"✅ Update completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

if __name__ == "__main__":
    main()
