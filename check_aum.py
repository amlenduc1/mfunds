"""Quick script to check AUM data in database"""
from src.database.queries import DatabaseQueries

db = DatabaseQueries()
funds = db.get_all_funds()

print('=== Sample Fund Data (first 10) ===')
for fund in funds[:10]:
    print(f"Scheme: {fund['scheme_name'][:60]}")
    print(f"  AUM: {fund['aum']}")
    print(f"  Category: {fund['category']}")
    print(f"  AMC: {fund['amc']}")
    print()

# Count how many funds have AUM > 0
funds_with_aum = sum(1 for f in funds if f.get('aum') and f['aum'] > 0)
total_funds = len(funds)

print(f'\n=== Summary ===')
print(f'Total funds: {total_funds}')
print(f'Funds with AUM > 0: {funds_with_aum}')
print(f'Funds with AUM = 0 or None: {total_funds - funds_with_aum}')
print(f'Percentage with AUM: {(funds_with_aum/total_funds*100):.1f}%')
