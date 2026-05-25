"""
Check which funds have holdings data in Azure Search
"""
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import os
from dotenv import load_dotenv
from collections import defaultdict

load_dotenv('.env.azure')

# Initialize Azure Search clients
endpoint = os.getenv('AZURE_SEARCH_ENDPOINT')
key = os.getenv('AZURE_SEARCH_KEY')

# Holdings index client
holdings_client = SearchClient(
    endpoint=endpoint,
    index_name="mfunds-holdings-detailed",
    credential=AzureKeyCredential(key)
)

# Main funds index client
funds_client = SearchClient(
    endpoint=endpoint,
    index_name="mfunds-holdings",
    credential=AzureKeyCredential(key)
)

print("Checking holdings coverage in Azure Search...")
print("=" * 80)

# Get all unique scheme codes from holdings
print("\n1. Analyzing holdings index...")
holdings_results = holdings_client.search(
    search_text="",
    select="scheme_code,scheme_name,amc",
    top=50000
)

scheme_codes_with_holdings = set()
holdings_by_scheme = defaultdict(int)
scheme_info = {}

for doc in holdings_results:
    scheme_code = doc.get('scheme_code')
    scheme_codes_with_holdings.add(scheme_code)
    holdings_by_scheme[scheme_code] += 1
    if scheme_code not in scheme_info:
        scheme_info[scheme_code] = {
            'name': doc.get('scheme_name', 'Unknown'),
            'amc': doc.get('amc', 'Unknown')
        }

print(f"✓ Total unique funds with holdings: {len(scheme_codes_with_holdings)}")
print(f"✓ Total holdings records: {sum(holdings_by_scheme.values())}")

# Check specific funds the user mentioned
print("\n2. Checking user's selected funds...")
target_funds = [
    "ICICI Prudential Large & Mid Cap",
    "HDFC Large & Mid Cap",
    "Motilal Oswal Large & Midcap",
    "Bandhan Large & Mid Cap",
    "Invesco India Large & Mid Cap"
]

for fund_name in target_funds:
    # Search in main index
    results = list(funds_client.search(
        search_text=fund_name,
        select="scheme_code,scheme_name,amc",
        top=5
    ))
    
    if results:
        for result in results[:2]:  # Show top 2 matches
            scheme_code = result['scheme_code']
            has_holdings = scheme_code in scheme_codes_with_holdings
            holdings_count = holdings_by_scheme.get(scheme_code, 0)
            
            print(f"\n   Fund: {result['scheme_name']}")
            print(f"   AMC: {result['amc']}")
            print(f"   Scheme Code: {scheme_code}")
            print(f"   Has Holdings: {'✓ YES' if has_holdings else '✗ NO'}")
            if has_holdings:
                print(f"   Holdings Count: {holdings_count}")
    else:
        print(f"\n   ✗ '{fund_name}' - NOT FOUND in main index")

# Show distribution
print("\n3. Holdings distribution by AMC...")
amc_distribution = defaultdict(int)
for scheme_code in scheme_codes_with_holdings:
    if scheme_code in scheme_info:
        amc = scheme_info[scheme_code]['amc']
        amc_distribution[amc] += 1

for amc, count in sorted(amc_distribution.items(), key=lambda x: x[1], reverse=True)[:10]:
    print(f"   {amc}: {count} funds")

# Show some example funds WITH holdings
print("\n4. Sample funds WITH holdings data (first 20)...")
sample_schemes = list(scheme_codes_with_holdings)[:20]
for scheme_code in sample_schemes:
    info = scheme_info.get(scheme_code, {})
    name = info.get('name', 'Unknown')
    amc = info.get('amc', 'Unknown')
    count = holdings_by_scheme[scheme_code]
    print(f"   {scheme_code}: {name} ({amc}) - {count} holdings")

print("\n" + "=" * 80)
print(f"SUMMARY:")
print(f"  • Funds in main index: ~10,000")
print(f"  • Funds with holdings: {len(scheme_codes_with_holdings)}")
print(f"  • Coverage: {len(scheme_codes_with_holdings)/10000*100:.1f}%")
print(f"  • Total holdings records: {sum(holdings_by_scheme.values())}")
print("=" * 80)
