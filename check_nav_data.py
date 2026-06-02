"""Check what NAV data is available in Azure Search"""
from src.search_client import AzureSearchClient

client = AzureSearchClient()

# Get sample funds
print("=== Checking NAV data in Azure Search ===")
results = client.search_funds(query="*", top=10)

print(f"\nSample of {len(results)} funds:")
for i, fund in enumerate(results[:5], 1):
    print(f"\n{i}. {fund.get('scheme_name', 'N/A')[:60]}")
    print(f"   Scheme Code: {fund.get('scheme_code', 'N/A')}")
    print(f"   Category: {fund.get('category', 'N/A')}")
    print(f"   AMC: {fund.get('amc', 'N/A')[:40]}")
    
    # Check for NAV-related fields
    if fund.get('nav'):
        print(f"   NAV: Rs.{fund['nav']:.2f}")
    else:
        print(f"   NAV: Not available")
        
    if fund.get('nav_date'):
        print(f"   NAV Date: {fund['nav_date']}")
    else:
        print(f"   NAV Date: Not available")

# Count funds with NAV data
all_funds = client.get_all_funds(top=1000)
funds_with_nav = sum(1 for f in all_funds if f.get('nav'))
print(f"\n=== Summary ===")
print(f"Total funds checked: {len(all_funds)}")
print(f"Funds with NAV data: {funds_with_nav}")
print(f"Percentage: {(funds_with_nav/len(all_funds)*100 if all_funds else 0):.1f}%")
