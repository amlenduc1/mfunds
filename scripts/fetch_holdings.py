"""
Download and import mutual fund portfolio holdings data

This script supports multiple data sources:
1. Yahoo Finance (Recommended - Real-time data with good coverage)
2. AMFI India website (Legacy - May have availability issues)

For Yahoo Finance usage, see: scripts/fetch_yahoo_holdings.py
"""
import sys
import os
from pathlib import Path
import argparse
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_ingestion.amfi_holdings_scraper import get_amfi_holdings_scraper
from src.data_ingestion import get_yahoo_client
from src.database import get_session, MutualFundScheme
from loguru import logger
import config

def main():
    parser = argparse.ArgumentParser(
        description="Download Mutual Fund Portfolio Holdings",
        epilog="""
Examples:
  # Yahoo Finance (Recommended):
  python scripts/fetch_holdings.py --yahoo --scheme-code 118989
  python scripts/fetch_holdings.py --yahoo --all
  
  # AMFI Website (May have availability issues):
  python scripts/fetch_holdings.py --download
  python scripts/fetch_holdings.py --list-files
        """
    )
    
    # Yahoo Finance options (Recommended)
    parser.add_argument('--yahoo', action='store_true', help='Use Yahoo Finance (Recommended)')
    parser.add_argument('--scheme-code', type=str, help='Fetch holdings for specific scheme code')
    parser.add_argument('--scheme-codes', type=str, help='Comma-separated scheme codes')
    parser.add_argument('--all', action='store_true', help='Fetch holdings for all schemes with ticker mappings')
    
    # AMFI options (Legacy)
    parser.add_argument('--download', action='store_true', help='Download latest portfolio files from AMFI')
    parser.add_argument('--import-file', type=str, help='Import holdings from Excel/CSV file')
    parser.add_argument('--list-files', action='store_true', help='List available files on AMFI website')
    parser.add_argument('--sample-data', action='store_true', help='Generate sample holdings data for testing')
    
    args = parser.parse_args()
    
    print("🚀 Mutual Fund Holdings Manager")
    print("=" * 70)
    
    # Yahoo Finance (Recommended)
    if args.yahoo:
        print("\n✨ Using Yahoo Finance (Recommended)")
        print("=" * 70)
        
        import subprocess
        
        # Build command for fetch_yahoo_holdings.py
        yahoo_script = str(Path(__file__).parent / "fetch_yahoo_holdings.py")
        cmd = ["python3", yahoo_script]
        
        if args.all:
            cmd.append("--all")
        elif args.scheme_codes:
            cmd.extend(["--scheme-codes", args.scheme_codes])
        elif args.scheme_code:
            cmd.extend(["--scheme-code", args.scheme_code])
        else:
            print("\n❌ Please specify --scheme-code, --scheme-codes, or --all")
            print("\nExamples:")
            print("  python scripts/fetch_holdings.py --yahoo --scheme-code 118989")
            print("  python scripts/fetch_holdings.py --yahoo --scheme-codes 118989,125307")
            print("  python scripts/fetch_holdings.py --yahoo --all")
            return
        
        print(f"\n▶️  Running: {' '.join(cmd)}\n")
        result = subprocess.run(cmd)
        return
    
    # AMFI (Legacy - may have availability issues)
    print("\n⚠️  Note: AMFI website may have availability issues.")
    print("   Consider using Yahoo Finance instead:")
    print("   python scripts/fetch_holdings.py --yahoo --scheme-code <code>")
    print("=" * 70)
    
    scraper = get_amfi_holdings_scraper()
    
    if args.list_files:
        print("\n📋 Checking available portfolio files on AMFI website...")
        files = scraper.get_available_months()
        
        if files:
            print(f"\n✅ Found {len(files)} available files:\n")
            for idx, f in enumerate(files, 1):
                print(f"{idx}. {f['text']}")
                print(f"   URL: {f['url']}")
                print(f"   Type: {f['type']}")
                print()
        else:
            print("⚠️ No files found or unable to access AMFI website")
    
    elif args.download:
        print("\n📥 Downloading portfolio files from AMFI...")
        files = scraper.get_available_months()
        
        if not files:
            print("❌ No files available to download")
            return
        
        # Create downloads directory
        download_dir = Path("./data/holdings")
        download_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"\nDownload directory: {download_dir.absolute()}")
        print(f"Found {len(files)} files\n")
        
        # Download first/latest file
        if files:
            file = files[0]
            filename = f"amfi_portfolio_{datetime.now().strftime('%Y%m%d')}.{file['type']}"
            save_path = download_dir / filename
            
            print(f"Downloading: {file['text']}")
            success = scraper.download_portfolio_file(file['url'], str(save_path))
            
            if success:
                print(f"✅ Downloaded to: {save_path}")
                print(f"\nTo import this file, run:")
                print(f"  python scripts/fetch_holdings.py --import-file {save_path}")
            else:
                print("❌ Download failed")
    
    elif args.import_file:
        print(f"\n📊 Importing holdings from: {args.import_file}")
        
        if not os.path.exists(args.import_file):
            print(f"❌ File not found: {args.import_file}")
            return
        
        holdings = scraper.parse_portfolio_excel(args.import_file)
        
        if holdings:
            print(f"✅ Parsed {len(holdings)} holdings from {len(set(h['scheme_name'] for h in holdings))} schemes")
            
            # TODO: Import into database
            print("\n⚠️ Database import not yet implemented")
            print("Parsed data preview:")
            for h in holdings[:5]:
                print(f"  - {h['scheme_name']}: {h['security_name']} ({h['weightage']}%)")
        else:
            print("❌ Failed to parse holdings data")
    
    elif args.sample_data:
        print("\n🧪 Generating sample holdings data...")
        from src.database.models import MutualFundScheme, Holding
        from datetime import date
        
        session = get_session()
        
        # Get some schemes
        schemes = session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True,
            MutualFundScheme.scheme_type.ilike('%equity%')
        ).limit(5).all()
        
        if not schemes:
            print("❌ No schemes found in database")
            return
        
        # Sample stocks for equity funds
        sample_stocks = [
            {"name": "Reliance Industries Ltd", "sector": "Energy", "isin": "INE002A01018"},
            {"name": "HDFC Bank Ltd", "sector": "Financial Services", "isin": "INE040A01034"},
            {"name": "Infosys Ltd", "sector": "Information Technology", "isin": "INE009A01021"},
            {"name": "ICICI Bank Ltd", "sector": "Financial Services", "isin": "INE090A01021"},
            {"name": "TCS Ltd", "sector": "Information Technology", "isin": "INE467B01029"},
            {"name": "Bharti Airtel Ltd", "sector": "Telecom", "isin": "INE397D01024"},
            {"name": "ITC Ltd", "sector": "FMCG", "isin": "INE154A01025"},
            {"name": "Kotak Mahindra Bank", "sector": "Financial Services", "isin": "INE237A01028"},
            {"name": "HUL Ltd", "sector": "FMCG", "isin": "INE030A01027"},
            {"name": "Axis Bank Ltd", "sector": "Financial Services", "isin": "INE238A01034"}
        ]
        
        total_added = 0
        today = date.today()
        
        for scheme in schemes:
            print(f"\nAdding sample holdings for: {scheme.scheme_name}")
            
            # Clear existing holdings for this scheme
            session.query(Holding).filter(Holding.scheme_id == scheme.id).delete()
            
            # Add 5-8 random holdings
            import random
            num_holdings = random.randint(5, 8)
            selected_stocks = random.sample(sample_stocks, num_holdings)
            
            # Generate random weightages that sum to ~100%
            total_weight = 100
            weights = []
            for i in range(num_holdings - 1):
                weight = random.uniform(5, 20)
                weights.append(weight)
                total_weight -= weight
            weights.append(max(5, total_weight))  # Last weight
            
            # Add holdings
            for stock, weight in zip(selected_stocks, weights):
                holding = Holding(
                    scheme_id=scheme.id,
                    as_of_date=today,
                    security_name=stock['name'],
                    isin=stock['isin'],
                    security_type='Equity',
                    sector=stock['sector'],
                    weightage=round(weight, 2),
                    market_value=None
                )
                session.add(holding)
                print(f"  + {stock['name']}: {weight:.2f}%")
            
            total_added += num_holdings
        
        session.commit()
        print(f"\n✅ Added {total_added} sample holdings to {len(schemes)} schemes")
        print("\nYou can now test:")
        print("  - 🔄 Overlap Analyzer")
        print("  - 📊 Sector Heatmap")
        print("  - 👁️ Exposure Tracker")
    
    else:
        print("\n📖 Usage:")
        print("\n✨ Yahoo Finance (Recommended - Working):")
        print("  --yahoo --scheme-code CODE     : Fetch holdings for one scheme")
        print("  --yahoo --scheme-codes CODES   : Fetch holdings for multiple schemes")
        print("  --yahoo --all                  : Fetch holdings for all schemes")
        print("\n📦 AMFI Website (Legacy - May have issues):")
        print("  --list-files                   : List available portfolio files on AMFI")
        print("  --download                     : Download latest portfolio file from AMFI")
        print("  --import-file PATH             : Import holdings from Excel/CSV file")
        print("\n🧪 Testing:")
        print("  --sample-data                  : Generate sample holdings for testing")
        print("\n💡 Examples:")
        print("  # Recommended: Use Yahoo Finance")
        print("  python scripts/fetch_holdings.py --yahoo --scheme-code 118989")
        print("  python scripts/fetch_holdings.py --yahoo --scheme-codes 118989,125307,127039")
        print("  python scripts/fetch_holdings.py --yahoo --all")
        print("\n  # AMFI (may have availability issues)")
        print("  python scripts/fetch_holdings.py --list-files")
        print("  python scripts/fetch_holdings.py --download")
        print("\n  # For testing without real data")
        print("  python scripts/fetch_holdings.py --sample-data")

if __name__ == "__main__":
    main()
