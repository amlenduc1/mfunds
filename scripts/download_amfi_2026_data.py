"""
Download key AMFI data for 2026
1. Stock Categorization (Large/Mid/Small Cap)
2. Scheme-wise disclosure (Portfolio Holdings) - requires dropdown interaction
3. Scheme Details - requires dropdown interaction
"""
import requests
import pandas as pd
from pathlib import Path
from datetime import datetime

def download_stock_categorization():
    """Download Large/Mid/Small cap stock categorization"""
    print("=" * 70)
    print("1. STOCK CATEGORIZATION (Large/Mid/Small Cap)")
    print("=" * 70)
    
    # For 2026, check if data is available
    # Format: AverageMarketCapitalization{Date}.xlsx
    urls_2026 = [
        ("https://www.amfiindia.com/Themes/Theme1/downloads/AverageMarketCapitalization30Jun2026.xlsx", "2026_Jan_Jun"),
        ("https://www.amfiindia.com/Themes/Theme1/downloads/AverageMarketCapitalization31Dec2026.xlsx", "2026_Jul_Dec"),
    ]
    
    # Also get latest 2025 data as fallback
    urls_2025 = [
        ("https://www.amfiindia.com/Themes/Theme1/downloads/AverageMarketCapitalization30Jun2025.xlsx", "2025_Jan_Jun"),
        ("https://www.amfiindia.com/Themes/Theme1/downloads/AverageMarketCapitalization31Dec2025.xlsx", "2025_Jul_Dec"),
    ]
    
    output_dir = Path("data/amfi_stock_categorization")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    downloaded = []
    
    print("\n📥 Checking 2026 data...")
    for url, period in urls_2026:
        try:
            response = requests.get(url, timeout=30)
            if response.status_code == 200:
                file_path = output_dir / f"stock_categorization_{period}.xlsx"
                file_path.write_bytes(response.content)
                
                # Read and show summary
                df = pd.read_excel(file_path)
                large_cap = len(df[df['Market Capitalisation'].str.contains('Large Cap', na=False)])
                mid_cap = len(df[df['Market Capitalisation'].str.contains('Mid Cap', na=False)])
                small_cap = len(df[df['Market Capitalisation'].str.contains('Small Cap', na=False)])
                
                print(f"✅ {period}: {len(df)} stocks")
                print(f"   Large Cap: {large_cap} | Mid Cap: {mid_cap} | Small Cap: {small_cap}")
                print(f"   📁 {file_path}")
                downloaded.append(period)
            else:
                print(f"⏳ {period}: Not yet published (Status {response.status_code})")
        except Exception as e:
            print(f"✗ {period}: {e}")
    
    if not downloaded:
        print("\n📥 2026 data not available yet. Downloading 2025 data as reference...")
        for url, period in urls_2025:
            try:
                response = requests.get(url, timeout=30)
                if response.status_code == 200:
                    file_path = output_dir / f"stock_categorization_{period}.xlsx"
                    file_path.write_bytes(response.content)
                    
                    df = pd.read_excel(file_path)
                    print(f"✅ {period}: {len(df)} stocks")
                    print(f"   📁 {file_path}")
                    downloaded.append(period)
            except Exception as e:
                print(f"✗ {period}: {e}")
    
    return downloaded

def check_portfolio_holdings_api():
    """Check for portfolio holdings API endpoints"""
    print("\n" + "=" * 70)
    print("2. SCHEME-WISE PORTFOLIO HOLDINGS")
    print("=" * 70)
    
    print("\n📋 Portfolio holdings require dropdown selections:")
    print("   URL: https://www.amfiindia.com/otherdata/scheme-wise-disclosure")
    print("   Method: Select AMC → Select Quarter → Download Excel/PDF")
    
    # Try to access the API endpoint directly
    # AMFI typically uses POST requests with AMC code and quarter
    print("\n⚙️  Attempting direct API access...")
    
    # Sample AMC codes
    amc_samples = {
        "SBI Mutual Fund": "49",
        "HDFC Mutual Fund": "23",
        "ICICI Prudential": "37",
    }
    
    # Quarters in 2026
    quarters_2026 = [
        "Q4-2025-26",  # Jan-Mar 2026
        "Q1-2026-27",  # Apr-Jun 2026 (if available)
    ]
    
    print("\nℹ️  Note: Portfolio data is typically published 30-45 days after quarter end")
    print(f"   Current date: {datetime.now().strftime('%B %d, %Y')}")
    print("   → Q4 2025-26 (Jan-Mar 2026) should be available by mid-May 2026")
    print("   → Q1 2026-27 (Apr-Jun 2026) will be available after July 31, 2026")
    
    return None

def download_nav_data():
    """Download latest NAV data"""
    print("\n" + "=" * 70)
    print("3. NAV DATA (Already downloaded)")
    print("=" * 70)
    
    nav_file = Path("data/NAVAll_2026.txt")
    if nav_file.exists():
        lines = nav_file.read_text().split('\n')
        scheme_count = sum(1 for line in lines if ';' in line and 'Scheme Code' not in line)
        print(f"\n✅ NAV data available: {scheme_count} schemes")
        print(f"   📁 {nav_file}")
        print(f"   Updated: Daily from https://portal.amfiindia.com/spages/NAVAll.txt")
        return True
    else:
        print("\n⚠️  NAV data not found. Run scripts/fetch_amfi_2026_data.py first")
        return False

def main():
    print("=" * 70)
    print("AMFI 2026 DATA DOWNLOADER")
    print("=" * 70)
    print(f"Date: {datetime.now().strftime('%B %d, %Y')}\n")
    
    # 1. Stock Categorization
    downloaded_cats = download_stock_categorization()
    
    # 2. Portfolio Holdings (API-based)
    check_portfolio_holdings_api()
    
    # 3. NAV Data
    nav_available = download_nav_data()
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"\n✅ Stock Categorization: {len(downloaded_cats)} periods downloaded")
    print(f"⏳ Portfolio Holdings: Requires web scraping (dropdowns)")
    print(f"{'✅' if nav_available else '⚠️'} NAV Data: {'Available' if nav_available else 'Not found'}")
    
    print("\n💡 USAGE:")
    print("   • Stock categorization helps identify Large/Mid/Small cap stocks")
    print("   • NAV data can be added to Portfolio Health Check page")
    print("   • Portfolio holdings are already in Azure Search (from previous ingestion)")
    
    print("\n" + "=" * 70)

if __name__ == "__main__":
    main()
