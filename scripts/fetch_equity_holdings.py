"""
Fetch holdings specifically for equity funds
Equity funds are more likely to have holdings data available
"""
import sys
from pathlib import Path
from time import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_ingestion import get_normalizer
from src.database import queries, get_session
from loguru import logger
import config

def main():
    print("🚀 MFunds AI - Equity Fund Holdings Fetcher")
    print("=" * 70)
    print("Note: Equity funds are more likely to have holdings data")
    print("=" * 70)
    
    # Configure logging
    logger.add(
        config.LOG_FILE,
        rotation="1 day",
        retention="7 days",
        level=config.LOG_LEVEL
    )
    
    normalizer = get_normalizer()
    session = get_session()
    
    # Check current status
    stats = queries.get_scheme_statistics(session)
    print(f"\n📊 Current Database Status:")
    print(f"   Total Schemes: {stats.get('total_schemes', 0)}")
    print(f"   Schemes with Holdings: {stats.get('schemes_with_holdings', 0)}")
    
    if stats.get('total_schemes', 0) == 0:
        print("\n⚠️ No schemes in database!")
        print("Run: python scripts/init_database.py first")
        return
    
    # Count equity funds
    equity_count = session.query(queries.MutualFundScheme).filter(
        queries.MutualFundScheme.is_active == True,
        queries.MutualFundScheme.scheme_type.ilike('%equity%')
    ).count()
    
    print(f"   Equity Funds Available: {equity_count}")
    
    if equity_count == 0:
        print("\n⚠️ No equity funds found!")
        print("The database might need to be refreshed with schemes.")
        return
    
    # Get user input
    print(f"\n📥 Fetch Holdings for Equity Funds")
    print("-" * 70)
    print("Recommended: Start with 10-20 for testing, then fetch more")
    response = input(f"\nHow many equity funds to fetch? (1-{equity_count}): ").strip()
    
    try:
        limit = int(response)
        if limit < 1:
            limit = 10
        if limit > equity_count:
            limit = equity_count
    except:
        limit = 10
        print(f"Invalid input, using default: {limit}")
    
    print(f"\n🔄 Fetching holdings for up to {limit} equity funds...")
    print("⏱️  This may take 2-5 minutes (API rate limits apply)")
    print("")
    
    start_time = time()
    result = normalizer.sync_holdings_bulk(limit=limit, equity_only=True)
    duration = time() - start_time
    
    print(f"\n✅ Holdings fetch complete!")
    print("=" * 70)
    print(f"   ✅ Successful schemes: {result.get('successful_schemes', 0)}")
    print(f"   ❌ Failed schemes: {result.get('failed_schemes', 0)}")
    print(f"   📊 Total holdings fetched: {result.get('total_holdings', 0)}")
    print(f"   ⏱️  Duration: {duration:.2f} seconds ({duration/60:.1f} minutes)")
    print("=" * 70)
    
    if result.get('successful_schemes', 0) > 0:
        print("\n🎉 Success! You can now use the analytics features:")
        print("   - 🔄 Overlap Analyzer")
        print("   - 💰 SIP Planner")
        print("   - 📊 Sector Heatmap")
        print("   - 👁️ Exposure Tracker")
    else:
        print("\n⚠️ No holdings were fetched successfully.")
        print("\n**IMPORTANT:** api.mfapi.in does NOT provide holdings data!")
        print("\nHoldings must be fetched from AMFI India directly, which requires:")
        print("   - Scraping AMFI portfolio disclosure pages")
        print("   - Parsing fund house PDF/Excel reports")
        print("   - Manual data import")
        print("\nThis feature is not yet implemented.")
        print("\nYou can still use:")
        print("   - Fund search and NAV data")
        print("   - AI Assistant for fund queries")
        print("   - NAV history and performance tracking")

if __name__ == "__main__":
    main()
