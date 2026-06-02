"""Debug NAV update for specific fund"""
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv("c:\\source\\mfunds\\.env.azure")

def parse_nav_file(file_path):
    """Parse AMFI NAV file and return dict of scheme_code -> (nav, nav_date, amc)"""
    nav_data = {}
    current_amc = None
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            
            if not line:
                continue
            
            # AMC name line (no semicolons)
            if ';' not in line:
                current_amc = line
                continue
            
            # Skip header
            if line.startswith('Scheme Code'):
                continue
            
            # Parse scheme data: Scheme Code;ISIN;ISIN2;Scheme Name;NAV;Date
            parts = line.split(';')
            if len(parts) >= 6:
                try:
                    scheme_code = parts[0].strip()
                    nav_str = parts[4].strip()
                    date_str = parts[5].strip()
                    
                    if nav_str and nav_str != 'N.A.':
                        nav = float(nav_str)
                        nav_date = datetime.strptime(date_str, '%d-%b-%Y').strftime('%Y-%m-%d')
                        
                        nav_data[scheme_code] = {
                            'nav': nav,
                            'nav_date': nav_date,
                            'amc': current_amc
                        }
                except (ValueError, IndexError) as e:
                    continue
    
    return nav_data

# Parse the NAV file
nav_data = parse_nav_file("data/NAVAll_2026.txt")

print(f"Total NAV records parsed: {len(nav_data)}")

# Check specific scheme codes
test_codes = ["120597", "100348", "120596"]

for code in test_codes:
    if code in nav_data:
        info = nav_data[code]
        print(f"\nScheme Code {code}:")
        print(f"  NAV: {info['nav']}")
        print(f"  NAV Date: {info['nav_date']}")
        print(f"  AMC: {info['amc']}")
    else:
        print(f"\nScheme Code {code}: NOT FOUND in parsed data")

# Also check if scheme code type matches
print(f"\nChecking key types in nav_data:")
sample_keys = list(nav_data.keys())[:5]
for key in sample_keys:
    print(f"  Key: {repr(key)} (type: {type(key).__name__})")
