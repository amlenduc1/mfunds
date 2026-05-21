"""
Debug script to check database content and recommendation filters
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import get_session, queries
from src.database.models import MutualFundScheme
from sqlalchemy import func

def main():
    print("🔍 MFunds AI - Database Diagnostics")
    print("=" * 60)
    
    session = get_session()
    
    # 1. Total schemes
    total_schemes = session.query(MutualFundScheme).count()
    print(f"\n📊 Total Schemes: {total_schemes}")
    
    # 2. Active schemes
    active_schemes = session.query(MutualFundScheme).filter(
        MutualFundScheme.is_active == True
    ).count()
    print(f"✅ Active Schemes: {active_schemes}")
    
    # 3. Direct plans
    direct_plans = session.query(MutualFundScheme).filter(
        MutualFundScheme.is_direct == True
    ).count()
    print(f"💎 Direct Plans: {direct_plans}")
    
    # 4. Active + Direct
    active_direct = session.query(MutualFundScheme).filter(
        MutualFundScheme.is_active == True,
        MutualFundScheme.is_direct == True
    ).count()
    print(f"✨ Active Direct Plans: {active_direct}")
    
    # 5. Categories breakdown
    print(f"\n📂 Category Breakdown:")
    categories = session.query(
        MutualFundScheme.category,
        func.count(MutualFundScheme.id).label('count')
    ).group_by(
        MutualFundScheme.category
    ).order_by(
        func.count(MutualFundScheme.id).desc()
    ).limit(20).all()
    
    for cat, count in categories:
        print(f"   {cat}: {count}")
    
    # 6. Check specific categories from recommender
    print(f"\n🎯 Recommendation Filter Check:")
    
    conservative_cats = [
        "Debt Scheme - Liquid Fund",
        "Debt Scheme - Ultra Short Duration Fund",
        "Debt Scheme - Money Market Fund"
    ]
    
    moderate_cats = [
        "Hybrid Scheme - Balanced Hybrid Fund",
        "Debt Scheme - Banking and PSU Fund",
        "Equity Scheme - Large Cap Fund"
    ]
    
    aggressive_cats = [
        "Equity Scheme - Mid Cap Fund",
        "Equity Scheme - Small Cap Fund",
        "Equity Scheme - Flexi Cap Fund",
        "Equity Scheme - Multi Cap Fund"
    ]
    
    for profile, cats in [
        ("Conservative", conservative_cats),
        ("Moderate", moderate_cats),
        ("Aggressive", aggressive_cats)
    ]:
        # Total in categories
        total = session.query(MutualFundScheme).filter(
            MutualFundScheme.category.in_(cats)
        ).count()
        
        # Active + Direct in categories
        filtered = session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True,
            MutualFundScheme.is_direct == True,
            MutualFundScheme.category.in_(cats)
        ).count()
        
        print(f"   {profile}: {total} total, {filtered} active+direct")
        
        if filtered == 0 and total > 0:
            print(f"      ⚠️  Found {total} schemes but 0 match filters!")
    
    # 7. AMC breakdown
    print(f"\n🏢 Top AMCs:")
    amcs = session.query(
        MutualFundScheme.amc_name,
        func.count(MutualFundScheme.id).label('count')
    ).group_by(
        MutualFundScheme.amc_name
    ).order_by(
        func.count(MutualFundScheme.id).desc()
    ).limit(10).all()
    
    for amc, count in amcs:
        print(f"   {amc}: {count}")
    
    # 8. Check scheme_type field
    print(f"\n🏷️  Scheme Type Breakdown:")
    types = session.query(
        MutualFundScheme.scheme_type,
        func.count(MutualFundScheme.id).label('count')
    ).group_by(
        MutualFundScheme.scheme_type
    ).order_by(
        func.count(MutualFundScheme.id).desc()
    ).all()
    
    for stype, count in types:
        print(f"   {stype}: {count}")
    
    # 9. Sample active direct schemes
    print(f"\n📋 Sample Active Direct Schemes:")
    samples = session.query(MutualFundScheme).filter(
        MutualFundScheme.is_active == True,
        MutualFundScheme.is_direct == True
    ).limit(5).all()
    
    for s in samples:
        print(f"   {s.scheme_name[:60]}")
        print(f"      Category: {s.category}")
        print(f"      AMC: {s.amc_name}")
    
    # 10. Check if category field matches expectations
    print(f"\n🔍 Category Pattern Analysis:")
    equity_count = session.query(MutualFundScheme).filter(
        MutualFundScheme.category.like('%Equity%')
    ).count()
    debt_count = session.query(MutualFundScheme).filter(
        MutualFundScheme.category.like('%Debt%')
    ).count()
    hybrid_count = session.query(MutualFundScheme).filter(
        MutualFundScheme.category.like('%Hybrid%')
    ).count()
    
    print(f"   Contains 'Equity': {equity_count}")
    print(f"   Contains 'Debt': {debt_count}")
    print(f"   Contains 'Hybrid': {hybrid_count}")
    
    # 11. Alternative category matching
    print(f"\n🔧 Suggested Category Patterns:")
    
    # Find patterns that might work better
    all_cats = session.query(
        MutualFundScheme.category
    ).distinct().limit(50).all()
    
    equity_patterns = [c[0] for c in all_cats if c[0] and 'equity' in c[0].lower()]
    debt_patterns = [c[0] for c in all_cats if c[0] and 'debt' in c[0].lower()]
    hybrid_patterns = [c[0] for c in all_cats if c[0] and 'hybrid' in c[0].lower()]
    
    print(f"   Equity categories found: {len(equity_patterns)}")
    if equity_patterns:
        for cat in equity_patterns[:5]:
            count = session.query(MutualFundScheme).filter(
                MutualFundScheme.category == cat,
                MutualFundScheme.is_active == True
            ).count()
            print(f"      - {cat}: {count} active")
    
    print(f"   Debt categories found: {len(debt_patterns)}")
    if debt_patterns:
        for cat in debt_patterns[:5]:
            count = session.query(MutualFundScheme).filter(
                MutualFundScheme.category == cat,
                MutualFundScheme.is_active == True
            ).count()
            print(f"      - {cat}: {count} active")
    
    print(f"   Hybrid categories found: {len(hybrid_patterns)}")
    if hybrid_patterns:
        for cat in hybrid_patterns[:3]:
            count = session.query(MutualFundScheme).filter(
                MutualFundScheme.category == cat,
                MutualFundScheme.is_active == True
            ).count()
            print(f"      - {cat}: {count} active")
    
    print("\n" + "=" * 60)
    print("✅ Diagnostics complete!")

if __name__ == "__main__":
    main()
