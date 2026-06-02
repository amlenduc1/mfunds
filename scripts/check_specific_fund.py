"""Check NAV data for specific fund"""
from src.search_client import AzureSearchClient

search = AzureSearchClient()

# Search for ICICI Prudential Large & Mid Cap Fund
results = search.search_funds("ICICI Prudential Large & Mid Cap Fund IDCW", top=5)

print(f"\nFound {len(results)} results:\n")

for i, fund in enumerate(results, 1):
    print(f"{i}. Scheme Name: {fund.get('scheme_name')}")
    print(f"   Scheme Code: {fund.get('scheme_code')}")
    print(f"   AMC: {fund.get('amc')}")
    print(f"   Category: {fund.get('category')}")
    print(f"   NAV: {fund.get('nav')}")
    print(f"   NAV Date: {fund.get('nav_date')}")
    print(f"   AUM: {fund.get('aum')}")
    print()
