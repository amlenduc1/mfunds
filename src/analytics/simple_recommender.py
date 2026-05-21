"""
Simple fund recommender without requiring holdings data
Uses NAV history, metadata, and statistical analysis
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy import func, desc
from loguru import logger

from ..database.models import MutualFundScheme, NAVHistory, get_session


class SimpleFundRecommender:
    """Recommend funds based on metadata and NAV performance only"""
    
    def __init__(self):
        self.session = get_session()
    
    def recommend_by_category(
        self, 
        risk_profile: str = "moderate",
        investment_horizon: str = "medium",
        limit: int = 10
    ) -> List[Dict]:
        """Recommend funds based on risk profile and horizon
        
        Args:
            risk_profile: conservative, moderate, aggressive
            investment_horizon: short (1-3y), medium (3-5y), long (5y+)
            limit: Number of recommendations
            
        Returns:
            List of recommended schemes with reasons
        """
        
        # Use pattern matching for more flexible category filtering
        risk_profile = risk_profile.lower()
        
        # Build query based on risk profile
        query = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True
        )
        
        if risk_profile == "conservative":
            # Debt and liquid funds
            query = query.filter(
                (MutualFundScheme.category.ilike('%debt%liquid%')) |
                (MutualFundScheme.category.ilike('%debt%ultra short%')) |
                (MutualFundScheme.category.ilike('%debt%money market%')) |
                (MutualFundScheme.category.ilike('%debt%low duration%')) |
                (MutualFundScheme.category.ilike('%debt%banking%')) |
                (MutualFundScheme.scheme_type.ilike('%debt%'))
            )
        elif risk_profile == "aggressive":
            # Mid cap, small cap, and sector funds
            query = query.filter(
                (MutualFundScheme.category.ilike('%mid cap%')) |
                (MutualFundScheme.category.ilike('%small cap%')) |
                (MutualFundScheme.category.ilike('%flexi cap%')) |
                (MutualFundScheme.category.ilike('%multi cap%')) |
                (MutualFundScheme.category.ilike('%sector%')) |
                (MutualFundScheme.category.ilike('%thematic%'))
            )
        else:  # moderate (default)
            # Large cap, balanced, and hybrid funds
            query = query.filter(
                (MutualFundScheme.category.ilike('%large cap%')) |
                (MutualFundScheme.category.ilike('%large & mid cap%')) |
                (MutualFundScheme.category.ilike('%balanced%')) |
                (MutualFundScheme.category.ilike('%hybrid%')) |
                (MutualFundScheme.category.ilike('%equity%value%')) |
                (MutualFundScheme.category.ilike('%equity%dividend%'))
            )
        
        # Prefer direct plans (lower expense ratio) but don't require them
        # Order by: direct plans first, then by AUM
        schemes = query.order_by(
            MutualFundScheme.is_direct.desc(),
            MutualFundScheme.aum.desc()
        ).limit(limit * 2).all()  # Get more initially, then filter
        
        # If no results, try without category filter
        if not schemes:
            logger.warning(f"No schemes found for risk_profile={risk_profile}, falling back to all active schemes")
            schemes = self.session.query(MutualFundScheme).filter(
                MutualFundScheme.is_active == True,
                MutualFundScheme.aum > 100  # At least 100 cr AUM
            ).order_by(
                MutualFundScheme.is_direct.desc(),
                MutualFundScheme.aum.desc()
            ).limit(limit).all()
        
        # Filter and rank
        recommendations = []
        seen_amcs = set()
        
        for scheme in schemes:
            # Prefer different AMCs for diversification
            if scheme.amc_name in seen_amcs and len(recommendations) >= limit // 2:
                continue
            
            rec = {
                "scheme_id": scheme.id,
                "scheme_code": scheme.scheme_code,
                "scheme_name": scheme.scheme_name,
                "amc_name": scheme.amc_name,
                "category": scheme.category,
                "nav": scheme.nav,
                "aum": scheme.aum,
                "expense_ratio": scheme.expense_ratio,
                "reason": self._get_reason(scheme, risk_profile, investment_horizon)
            }
            recommendations.append(rec)
            seen_amcs.add(scheme.amc_name)
            
            if len(recommendations) >= limit:
                break
        
        return recommendations
        
        return recommendations
    
    def compare_funds(self, scheme_code1: str, scheme_code2: str) -> Dict:
        """Compare two funds based on available metadata
        
        Returns:
            Comparison metrics without requiring holdings data
        """
        scheme1 = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.scheme_code == scheme_code1
        ).first()
        
        scheme2 = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.scheme_code == scheme_code2
        ).first()
        
        if not scheme1 or not scheme2:
            return {"error": "One or both schemes not found"}
        
        comparison = {
            "fund1": {
                "name": scheme1.scheme_name,
                "amc": scheme1.amc_name,
                "category": scheme1.category,
                "nav": scheme1.nav,
                "aum": scheme1.aum,
                "expense_ratio": scheme1.expense_ratio,
                "nav_date": scheme1.nav_date
            },
            "fund2": {
                "name": scheme2.scheme_name,
                "amc": scheme2.amc_name,
                "category": scheme2.category,
                "nav": scheme2.nav,
                "aum": scheme2.aum,
                "expense_ratio": scheme2.expense_ratio,
                "nav_date": scheme2.nav_date
            },
            "comparison": {
                "same_category": scheme1.category == scheme2.category,
                "same_amc": scheme1.amc_name == scheme2.amc_name,
                "aum_difference": abs(scheme1.aum - scheme2.aum) if scheme1.aum and scheme2.aum else None,
                "expense_ratio_difference": abs(scheme1.expense_ratio - scheme2.expense_ratio) 
                    if scheme1.expense_ratio and scheme2.expense_ratio else None,
                "better_expense_ratio": self._compare_expense_ratio(scheme1, scheme2),
                "larger_aum": self._compare_aum(scheme1, scheme2)
            }
        }
        
        return comparison
    
    def get_top_funds_by_aum(self, category: Optional[str] = None, limit: int = 20) -> List[Dict]:
        """Get top funds by AUM (Assets Under Management)
        
        Larger AUM generally indicates:
        - More investor confidence
        - Better liquidity
        - More stable fund
        """
        query = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True,
            MutualFundScheme.aum.isnot(None)
        )
        
        if category:
            query = query.filter(MutualFundScheme.category.ilike(f"%{category}%"))
        
        schemes = query.order_by(desc(MutualFundScheme.aum)).limit(limit).all()
        
        return [
            {
                "scheme_name": s.scheme_name,
                "amc_name": s.amc_name,
                "category": s.category,
                "aum": s.aum,
                "expense_ratio": s.expense_ratio,
                "nav": s.nav
            }
            for s in schemes
        ]
    
    def recommend_sip_simple(
        self,
        monthly_amount: float,
        risk_profile: str = "moderate",
        num_funds: int = 3
    ) -> Dict:
        """Recommend simple SIP allocation without holdings data
        
        Based on:
        - Risk profile → Category selection
        - Diversification across AMCs
        - Lower expense ratios
        - Larger AUM for stability
        """
        
        if monthly_amount < 500:
            return {"error": "Minimum monthly SIP amount is ₹500"}
        
        # Get recommended funds
        funds = self.recommend_by_category(risk_profile=risk_profile, limit=num_funds * 2)
        
        if not funds:
            return {"error": f"No funds found for {risk_profile} risk profile"}
        
        # Diversify across different AMCs
        selected_funds = []
        used_amcs = set()
        
        for fund in funds:
            if fund["amc_name"] not in used_amcs and len(selected_funds) < num_funds:
                selected_funds.append(fund)
                used_amcs.add(fund["amc_name"])
        
        # If not enough diverse AMCs, add more funds
        if len(selected_funds) < num_funds:
            for fund in funds:
                if len(selected_funds) >= num_funds:
                    break
                if fund not in selected_funds:
                    selected_funds.append(fund)
        
        # Equal allocation
        allocation_per_fund = monthly_amount / len(selected_funds)
        
        allocations = []
        for fund in selected_funds:
            allocations.append({
                "scheme_name": fund["scheme_name"],
                "amc_name": fund["amc_name"],
                "category": fund["category"],
                "monthly_amount": round(allocation_per_fund, 2),
                "percentage": round(100 / len(selected_funds), 2),
                "reason": fund["reason"]
            })
        
        return {
            "total_monthly_sip": monthly_amount,
            "risk_profile": risk_profile,
            "allocations": allocations,
            "diversification": {
                "num_funds": len(allocations),
                "num_amcs": len(used_amcs),
                "categories": list(set(a["category"] for a in allocations))
            }
        }
    
    def _compare_expense_ratio(self, scheme1: MutualFundScheme, scheme2: MutualFundScheme) -> str:
        """Compare expense ratios handling None values"""
        if scheme1.expense_ratio is None and scheme2.expense_ratio is None:
            return "Both N/A"
        elif scheme1.expense_ratio is None:
            return scheme2.scheme_name
        elif scheme2.expense_ratio is None:
            return scheme1.scheme_name
        elif scheme1.expense_ratio < scheme2.expense_ratio:
            return scheme1.scheme_name
        else:
            return scheme2.scheme_name
    
    def _compare_aum(self, scheme1: MutualFundScheme, scheme2: MutualFundScheme) -> str:
        """Compare AUM handling None values"""
        if scheme1.aum is None and scheme2.aum is None:
            return "Both N/A"
        elif scheme1.aum is None:
            return scheme2.scheme_name
        elif scheme2.aum is None:
            return scheme1.scheme_name
        elif scheme1.aum > scheme2.aum:
            return scheme1.scheme_name
        else:
            return scheme2.scheme_name
    
    def _get_reason(self, scheme: MutualFundScheme, risk_profile: str, horizon: str) -> str:
        """Generate recommendation reason"""
        reasons = []
        
        # Category match
        if "Large Cap" in scheme.category:
            reasons.append("Stable large-cap focus")
        elif "Mid Cap" in scheme.category:
            reasons.append("Growth potential in mid-caps")
        elif "Small Cap" in scheme.category:
            reasons.append("High growth potential")
        elif "Debt" in scheme.category:
            reasons.append("Lower risk debt fund")
        elif "Hybrid" in scheme.category:
            reasons.append("Balanced equity-debt mix")
        
        # AUM
        if scheme.aum and scheme.aum > 10000:
            reasons.append(f"Large AUM (₹{scheme.aum:.0f} cr)")
        
        # Expense ratio
        if scheme.expense_ratio and scheme.expense_ratio < 1.0:
            reasons.append(f"Low expense ratio ({scheme.expense_ratio}%)")
        
        # Direct plan
        if scheme.is_direct:
            reasons.append("Direct plan - lower costs")
        
        return " | ".join(reasons) if reasons else "Suitable for profile"


def get_recommender() -> SimpleFundRecommender:
    """Get recommender instance"""
    return SimpleFundRecommender()
