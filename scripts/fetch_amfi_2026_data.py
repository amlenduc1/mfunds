"""
AMFI Data Scraper for 2026
Fetches portfolio holdings and scheme data from AMFI India
"""
import requests
import pandas as pd
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

# AMFI provides direct download links for portfolio data
# Format: https://www.amfiindia.com/modules/PortfolioAvailable?filename={AMC_CODE}_{MONTH}_{YEAR}
# Example: https://www.amfiindia.com/modules/PortfolioAvailable?filename=001_Apr_2026

# For 2026, let's try to fetch recent months
MONTHS_2026 = ['Jan', 'Feb', 'Mar', 'Apr', 'May']
YEAR = '2026'

# Known AMC codes (sample - full list available on AMFI)
AMC_CODES = [
    '001',  # SBI Mutual Fund
    '002',  # HDFC Mutual Fund
    '003',  # ICICI Prudential Mutual Fund
    '004',  # UTI Mutual Fund
    '005',  # Birla Sun Life Mutual Fund
    '006',  # Reliance Mutual Fund
    '007',  # Franklin Templeton
    '008',  # DSP Mutual Fund
    '009',  # Kotak Mahindra Mutual Fund
    '010',  # Axis Mutual Fund
]

def fetch_portfolio_data(amc_code, month, year):
    """Fetch portfolio holdings for a specific AMC and month"""
    url = f"https://www.amfiindia.com/modules/PortfolioAvailable?filename={amc_code}_{month}_{year}"
    
    try:
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            print(f"✓ Found data for AMC {amc_code} - {month} {year}")
            return response.text
        else:
            print(f"✗ No data for AMC {amc_code} - {month} {year} (Status: {response.status_code})")
            return None
    except Exception as e:
        print(f"✗ Error fetching AMC {amc_code} - {month} {year}: {e}")
        return None

def main():
    print("=" * 70)
    print("AMFI 2026 Data Scraper")
    print("=" * 70)
    
    print("\n📥 Attempting to fetch portfolio data for 2026...")
    print(f"   Checking {len(AMC_CODES)} AMCs × {len(MONTHS_2026)} months = {len(AMC_CODES) * len(MONTHS_2026)} files\n")
    
    found_count = 0
    
    for amc_code in AMC_CODES:
        for month in MONTHS_2026:
            data = fetch_portfolio_data(amc_code, month, YEAR)
            if data:
                found_count += 1
                
                # Save to file for inspection
                output_dir = Path("data/amfi_2026")
                output_dir.mkdir(parents=True, exist_ok=True)
                
                output_file = output_dir / f"portfolio_{amc_code}_{month}_{YEAR}.txt"
                output_file.write_text(data, encoding='utf-8')
                print(f"  → Saved to {output_file}")
    
    print(f"\n{'=' * 70}")
    print(f"✅ Downloaded {found_count} files")
    print(f"{'=' * 70}")
    
    # Also check for NAV data (already available)
    print("\n📊 NAV Data (always available):")
    print("   URL: https://portal.amfiindia.com/spages/NAVAll.txt")
    print("   This file is updated daily with latest NAV for all schemes")
    
    # Try to fetch NAV data
    try:
        nav_response = requests.get("https://portal.amfiindia.com/spages/NAVAll.txt", timeout=30)
        if nav_response.status_code == 200:
            nav_file = Path("data/NAVAll_2026.txt")
            nav_file.write_text(nav_response.text, encoding='utf-8')
            
            # Count schemes
            lines = nav_response.text.split('\n')
            scheme_count = sum(1 for line in lines if ';' in line and 'Scheme Code' not in line)
            print(f"   ✅ Downloaded NAV data: {scheme_count} schemes")
            print(f"   📁 Saved to: {nav_file}")
    except Exception as e:
        print(f"   ✗ Error fetching NAV: {e}")

if __name__ == "__main__":
    main()
