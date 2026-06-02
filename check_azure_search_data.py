"""Check what data is in Azure Search index"""
from src.search_client import AzureSearchClient

client = AzureSearchClient()

# Get sample funds from Azure Search
print("=== Fetching sample funds from Azure Search ===")
results = client.search_funds(query="*", top=10)

print(f"\nTotal results: {len(results)}")
print("\n=== Sample Fund Data ===")

for i, fund in enumerate(results[:5], 1):
    print(f"\n{i}. {fund.get('scheme_name', 'N/A')[:70]}")
    print(f"   Scheme Code: {fund.get('scheme_code', 'N/A')}")
    print(f"   AMC: {fund.get('amc', 'N/A')}")
    print(f"   Category: {fund.get('category', 'N/A')}")
    print(f"   AUM: {fund.get('aum', 'N/A')}")
    print(f"   Expense Ratio: {fund.get('expense_ratio', 'N/A')}")

# Count funds with AUM > 0
print("\n=== Checking AUM data across all funds ===")
all_funds = client.get_all_funds(top=5000)
funds_with_aum = sum(1 for f in all_funds if f.get('aum') and f['aum'] > 0)
total = len(all_funds)

print(f"Total funds in Azure Search: {total}")
print(f"Funds with AUM > 0: {funds_with_aum}")
print(f"Funds with AUM = 0 or None: {total - funds_with_aum}")
print(f"Percentage with AUM: {(funds_with_aum/total*100 if total > 0 else 0):.1f}%")

# Show a sample of funds with AUM > 0 if any exist
if funds_with_aum > 0:
    print("\n=== Sample funds WITH AUM data ===")
    with_aum = [f for f in all_funds if f.get('aum') and f['aum'] > 0][:3]
    for fund in with_aum:
        print(f"  {fund['scheme_name'][:60]}")
        print(f"    AUM: ₹{fund['aum']:.2f} Cr")
