from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv
import os

load_dotenv('.env.azure')

print("Checking for Large & Mid Cap Funds in Azure Search...\n")

client = SearchClient(
    os.getenv('AZURE_SEARCH_ENDPOINT'),
    'mfunds-holdings',
    AzureKeyCredential(os.getenv('AZURE_SEARCH_KEY'))
)

# Search for the specific funds
fund_names = [
    "Motilal Oswal Large and Mid Cap Fund",
    "Bandhan Large & Mid Cap Fund",
    "ICICI Prudential Large & Mid Cap Fund",
    "Invesco India Large & Mid Cap Fund",
    "HDFC Large and Mid Cap Fund"
]

print("🔍 Searching for specific funds...")
for fund_name in fund_names:
    result = client.search(
        search_text=fund_name,
        select='scheme_name,amc,category,scheme_code',
        top=5
    )
    
    found = list(result)
    if found:
        print(f"\n✅ Found: {fund_name}")
        for r in found[:3]:
            print(f"   - {r['scheme_name']}")
            print(f"     AMC: {r.get('amc', 'N/A')}")
            print(f"     Category: {r.get('category', 'N/A')}")
            print(f"     Code: {r.get('scheme_code', 'N/A')}")
    else:
        print(f"\n❌ Not found: {fund_name}")

# Search for "Large and Mid Cap" category
print("\n\n🔍 Searching for 'Large and Mid Cap' category...")
result = client.search(
    search_text="*",
    filter="category eq 'Large and Mid Cap Fund'",
    select='scheme_name,amc,scheme_code',
    top=20
)

found = list(result)
print(f"\nFound {len(found)} funds in 'Large and Mid Cap Fund' category:")
for r in found[:10]:
    print(f"  - {r['scheme_name']} ({r.get('amc', 'N/A')})")

# Try broader search
print("\n\n🔍 Searching for 'Large Mid Cap' in scheme name...")
result = client.search(
    search_text="Large Mid Cap",
    search_mode="all",
    select='scheme_name,amc,category,scheme_code',
    top=20
)

found = list(result)
print(f"\nFound {len(found)} funds with 'Large Mid Cap' in name:")
for r in found[:10]:
    print(f"  - {r['scheme_name']}")
    print(f"    Category: {r.get('category', 'N/A')}")
