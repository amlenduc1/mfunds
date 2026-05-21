"""
LLM-Enhanced SIP Allocator
Uses AI reasoning for intelligent mutual fund recommendations
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from loguru import logger
import json

from ..database.models import get_session, MutualFundScheme
from ..database import queries
from .overlap_engine import OverlapEngine
import config


class LLMSIPAllocator:
    """LLM-powered SIP allocation engine with intelligent reasoning"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
        self.overlap_engine = OverlapEngine(session)
        self.llm = None  # Lazy loaded to avoid circular import
    
    def _get_llm_client(self):
        """Lazy load LLM client to avoid circular imports"""
        if self.llm is None:
            from ..llm.ollama_client import OllamaClient
            self.llm = OllamaClient()
        return self.llm
    
    def recommend_sip_allocation(
        self,
        monthly_amount: float,
        risk_profile: str = "moderate",
        investment_horizon_years: int = 5,
        existing_scheme_ids: Optional[List[int]] = None,
        preferred_categories: Optional[List[str]] = None,
        max_funds: int = None,
        user_goals: Optional[str] = None,
        user_constraints: Optional[str] = None
    ) -> Dict:
        """
        Recommend SIP allocation using LLM reasoning
        
        Args:
            monthly_amount: Total monthly SIP amount
            risk_profile: conservative, moderate, or aggressive
            investment_horizon_years: Investment duration
            existing_scheme_ids: Existing holdings to avoid overlap
            preferred_categories: Specific fund categories to consider
            max_funds: Maximum number of funds to recommend
            user_goals: User's investment goals (e.g., "retirement", "child education")
            user_constraints: Any constraints (e.g., "prefer large cap", "avoid sectoral funds")
        
        Returns:
            Dict with LLM-recommended allocations and detailed rationale
        """
        try:
            if monthly_amount < config.SIP_MIN_AMOUNT:
                return {'error': f'Minimum SIP amount is ₹{config.SIP_MIN_AMOUNT}'}
            
            if risk_profile not in config.RISK_PROFILES:
                risk_profile = "moderate"
            
            max_funds = max_funds or config.SIP_MAX_FUNDS
            
            logger.info(f"Starting LLM-enhanced SIP allocation for ₹{monthly_amount}")
            
            # Step 1: Get candidate funds using traditional filtering
            candidates = self._get_candidate_funds(
                preferred_categories=preferred_categories,
                existing_scheme_ids=existing_scheme_ids,
                risk_profile=risk_profile
            )
            
            if not candidates:
                return {
                    'error': 'No suitable funds found. Please ensure fund holdings data is available.',
                    'allocations': [],
                    'metrics': {}
                }
            
            logger.info(f"Found {len(candidates)} candidate funds for LLM analysis")
            
            # Step 2: Prepare fund data for LLM analysis
            fund_summaries = self._prepare_fund_summaries(candidates[:20])  # Top 20 candidates
            
            # Step 3: Get LLM recommendations
            llm_recommendations = self._get_llm_recommendations(
                fund_summaries=fund_summaries,
                monthly_amount=monthly_amount,
                risk_profile=risk_profile,
                investment_horizon=investment_horizon_years,
                user_goals=user_goals,
                user_constraints=user_constraints,
                max_funds=max_funds
            )
            
            if not llm_recommendations or 'error' in llm_recommendations:
                logger.warning("LLM analysis failed, falling back to rule-based")
                return self._fallback_to_rules(candidates, monthly_amount, risk_profile, max_funds)
            
            # Step 4: Validate and refine LLM recommendations
            final_allocations = self._validate_and_refine_allocations(
                llm_recommendations,
                candidates,
                monthly_amount,
                existing_scheme_ids
            )
            
            return {
                'monthly_amount': monthly_amount,
                'risk_profile': risk_profile,
                'investment_horizon_years': investment_horizon_years,
                'allocations': final_allocations,
                'llm_reasoning': llm_recommendations.get('reasoning', ''),
                'metrics': self._calculate_metrics(final_allocations),
                'recommendation_source': 'llm_enhanced'
            }
        
        except Exception as e:
            logger.error(f"Error in LLM SIP recommendation: {e}")
            return {'error': str(e)}
    
    def _get_candidate_funds(
        self,
        preferred_categories: Optional[List[str]],
        existing_scheme_ids: Optional[List[int]],
        risk_profile: str
    ) -> List[MutualFundScheme]:
        """Get candidate funds using rule-based filtering"""
        query = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True
        )
        
        # Prefer direct plans
        try:
            if hasattr(MutualFundScheme, 'is_direct'):
                direct_query = query.filter(MutualFundScheme.is_direct == True)
                direct_results = direct_query.all()
                if direct_results:
                    query = direct_query
        except:
            pass
        
        if preferred_categories:
            query = query.filter(MutualFundScheme.category.in_(preferred_categories))
        
        if existing_scheme_ids:
            query = query.filter(~MutualFundScheme.id.in_(existing_scheme_ids))
        
        # Filter by scheme type based on risk profile
        if risk_profile == "conservative":
            query = query.filter(MutualFundScheme.scheme_type.in_(['Debt', 'Liquid', 'Hybrid']))
        elif risk_profile == "aggressive":
            query = query.filter(MutualFundScheme.scheme_type == 'Equity')
        
        results = query.all()
        
        # Filter to only include funds with holdings
        filtered_results = []
        for fund in results[:50]:  # Limit to top 50 for performance
            holdings = queries.get_latest_holdings(self.session, fund.id)
            if holdings:
                filtered_results.append(fund)
        
        return filtered_results
    
    def _prepare_fund_summaries(self, funds: List[MutualFundScheme]) -> List[Dict]:
        """Prepare structured fund data for LLM analysis"""
        summaries = []
        
        for fund in funds:
            holdings = queries.get_latest_holdings(self.session, fund.id)
            
            # Calculate portfolio metrics
            total_holdings = len(holdings) if holdings else 0
            top_10_concentration = sum(h.weightage for h in holdings[:10]) if holdings else 0
            
            # Get sector allocation
            sectors = {}
            if holdings:
                for h in holdings:
                    if h.sector:
                        sectors[h.sector] = sectors.get(h.sector, 0) + h.weightage
            
            summary = {
                'scheme_id': fund.id,
                'scheme_code': fund.scheme_code,
                'scheme_name': fund.scheme_name,
                'amc_name': fund.amc_name,
                'scheme_type': fund.scheme_type,
                'category': fund.category,
                'aum_crores': fund.aum if fund.aum else "Unknown",
                'expense_ratio': fund.expense_ratio if fund.expense_ratio else "Unknown",
                'total_holdings': total_holdings,
                'top_10_concentration': round(top_10_concentration, 2) if holdings else 0,
                'top_sectors': dict(sorted(sectors.items(), key=lambda x: x[1], reverse=True)[:3]),
                'top_5_holdings': [
                    {'name': h.security_name, 'weight': round(h.weightage, 2)}
                    for h in holdings[:5]
                ] if holdings else []
            }
            summaries.append(summary)
        
        return summaries
    
    def _get_llm_recommendations(
        self,
        fund_summaries: List[Dict],
        monthly_amount: float,
        risk_profile: str,
        investment_horizon: int,
        user_goals: Optional[str],
        user_constraints: Optional[str],
        max_funds: int
    ) -> Dict:
        """Use LLM to analyze funds and recommend allocation"""
        
        # Build comprehensive prompt
        prompt = f"""You are an expert financial advisor specializing in Indian mutual funds. Analyze the following funds and recommend the best SIP allocation.

**Investment Profile:**
- Monthly SIP Amount: ₹{monthly_amount:,.0f}
- Risk Profile: {risk_profile}
- Investment Horizon: {investment_horizon} years
- User Goals: {user_goals or "Wealth creation"}
- Constraints: {user_constraints or "None specified"}

**Risk Profile Guidelines:**
- Conservative: 70% Debt, 20% Equity, 10% Hybrid - Focus on capital preservation
- Moderate: 60% Equity, 30% Debt, 10% Hybrid - Balanced growth and stability
- Aggressive: 85% Equity, 10% Debt, 5% Hybrid - Maximum growth potential

**Available Funds (Top Candidates):**
{json.dumps(fund_summaries, indent=2)}

**Your Task:**
1. Analyze each fund's characteristics (AUM, expense ratio, diversification, concentration risk)
2. Consider the risk profile and investment horizon
3. Select {max_funds} funds that provide:
   - Diversification across market caps and sectors
   - Low overlap in holdings
   - Appropriate risk alignment
   - Cost efficiency (low expense ratios preferred)
4. Allocate the monthly amount across selected funds

**Output Format (JSON):**
{{
  "selected_funds": [
    {{
      "scheme_code": "118989",
      "scheme_name": "Fund name",
      "allocation_amount": 3000,
      "allocation_percentage": 30.0,
      "selection_reasons": [
        "Reason 1",
        "Reason 2"
      ]
    }}
  ],
  "reasoning": "Overall rationale for this allocation strategy...",
  "diversification_notes": "How these funds complement each other...",
  "risk_assessment": "Analysis of portfolio risk...",
  "warnings": ["Any concerns or warnings"]
}}

**Important Considerations:**
- Prefer funds with lower expense ratios (< 1% is good)
- Larger AUM (> 1000 crores) indicates stability
- Top 10 concentration < 50% indicates good diversification
- Avoid funds with excessive overlap in top holdings
- Minimum allocation per fund: ₹{config.SIP_MIN_AMOUNT}
- Total allocation must equal ₹{monthly_amount}

Provide ONLY the JSON response, no additional text."""

        try:
            logger.info("Sending fund analysis request to LLM...")
            llm_client = self._get_llm_client()
            response = llm_client.generate(
                prompt=prompt,
                temperature=0.3,  # Lower temperature for more consistent recommendations
                max_tokens=2000
            )
            
            if not response or 'response' not in response:
                logger.error("Empty LLM response")
                return {'error': 'LLM did not provide recommendations'}
            
            # Parse JSON response
            llm_text = response['response'].strip()
            
            # Extract JSON if wrapped in markdown code blocks
            if '```json' in llm_text:
                llm_text = llm_text.split('```json')[1].split('```')[0].strip()
            elif '```' in llm_text:
                llm_text = llm_text.split('```')[1].split('```')[0].strip()
            
            recommendations = json.loads(llm_text)
            
            logger.info(f"LLM recommended {len(recommendations.get('selected_funds', []))} funds")
            return recommendations
        
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.error(f"LLM response: {response.get('response', '')[:500]}")
            return {'error': 'Failed to parse LLM recommendations'}
        except Exception as e:
            logger.error(f"Error getting LLM recommendations: {e}")
            return {'error': str(e)}
    
    def _validate_and_refine_allocations(
        self,
        llm_recommendations: Dict,
        candidates: List[MutualFundScheme],
        monthly_amount: float,
        existing_scheme_ids: Optional[List[int]]
    ) -> List[Dict]:
        """Validate and refine LLM recommendations"""
        selected_funds = llm_recommendations.get('selected_funds', [])
        
        if not selected_funds:
            logger.warning("No funds in LLM recommendations")
            return []
        
        # Map scheme codes to fund objects
        scheme_map = {f.scheme_code: f for f in candidates}
        
        allocations = []
        total_allocated = 0
        
        for selection in selected_funds:
            scheme_code = selection.get('scheme_code')
            amount = selection.get('allocation_amount', 0)
            
            # Validate scheme exists
            if scheme_code not in scheme_map:
                logger.warning(f"LLM recommended unknown scheme: {scheme_code}")
                continue
            
            # Validate amount
            if amount < config.SIP_MIN_AMOUNT:
                logger.warning(f"Amount {amount} below minimum for {scheme_code}")
                continue
            
            fund = scheme_map[scheme_code]
            
            allocations.append({
                'scheme_id': fund.id,
                'scheme_code': fund.scheme_code,
                'scheme_name': fund.scheme_name,
                'amc_name': fund.amc_name,
                'scheme_type': fund.scheme_type,
                'category': fund.category,
                'amount': amount,
                'percentage': round(amount / monthly_amount * 100, 2),
                'reasons': selection.get('selection_reasons', []),
                'aum': fund.aum,
                'expense_ratio': fund.expense_ratio
            })
            total_allocated += amount
        
        # Adjust for rounding errors
        if allocations and abs(total_allocated - monthly_amount) > 0:
            diff = monthly_amount - total_allocated
            allocations[0]['amount'] += diff
            allocations[0]['percentage'] = round(allocations[0]['amount'] / monthly_amount * 100, 2)
        
        return allocations
    
    def _calculate_metrics(self, allocations: List[Dict]) -> Dict:
        """Calculate portfolio metrics"""
        if not allocations:
            return {}
        
        # Asset type distribution
        asset_dist = {}
        for alloc in allocations:
            asset_type = alloc['scheme_type']
            asset_dist[asset_type] = asset_dist.get(asset_type, 0) + alloc['percentage']
        
        # Average expense ratio
        total_expense_weighted = 0
        total_weight = 0
        for alloc in allocations:
            if alloc.get('expense_ratio') and alloc['expense_ratio'] > 0:
                total_expense_weighted += alloc['expense_ratio'] * alloc['percentage']
                total_weight += alloc['percentage']
        
        avg_expense = total_expense_weighted / total_weight if total_weight > 0 else None
        
        return {
            'num_funds': len(allocations),
            'asset_distribution': asset_dist,
            'average_expense_ratio': round(avg_expense, 2) if avg_expense else None,
            'recommendation_type': 'llm_enhanced'
        }
    
    def _fallback_to_rules(
        self,
        candidates: List[MutualFundScheme],
        monthly_amount: float,
        risk_profile: str,
        max_funds: int
    ) -> Dict:
        """Fallback to rule-based allocation if LLM fails"""
        logger.info("Using rule-based fallback allocation")
        
        # Import the traditional allocator
        from .sip_allocator import SIPAllocator
        
        traditional_allocator = SIPAllocator(self.session)
        return traditional_allocator.recommend_sip_allocation(
            monthly_amount=monthly_amount,
            risk_profile=risk_profile,
            max_funds=max_funds
        )


def get_llm_sip_allocator() -> LLMSIPAllocator:
    """Get an instance of LLM SIP Allocator"""
    return LLMSIPAllocator()


if __name__ == "__main__":
    # Test LLM-enhanced allocator
    allocator = get_llm_sip_allocator()
    
    result = allocator.recommend_sip_allocation(
        monthly_amount=10000,
        risk_profile="moderate",
        investment_horizon_years=5,
        user_goals="Wealth creation for retirement",
        user_constraints="Prefer large-cap and multi-cap funds"
    )
    
    print("\n" + "="*70)
    print("LLM-Enhanced SIP Recommendation")
    print("="*70)
    
    if 'error' in result:
        print(f"❌ Error: {result['error']}")
    else:
        print(f"\n💰 Monthly Amount: ₹{result['monthly_amount']:,.0f}")
        print(f"📊 Risk Profile: {result['risk_profile']}")
        print(f"⏰ Horizon: {result['investment_horizon_years']} years")
        
        print(f"\n📋 Recommended Funds: {len(result['allocations'])}")
        for i, alloc in enumerate(result['allocations'], 1):
            print(f"\n{i}. {alloc['scheme_name']}")
            print(f"   ₹{alloc['amount']:,.0f} ({alloc['percentage']:.1f}%)")
            print(f"   Type: {alloc['scheme_type']} | Category: {alloc['category']}")
            if alloc.get('reasons'):
                print(f"   Reasons:")
                for reason in alloc['reasons']:
                    print(f"   - {reason}")
        
        if result.get('llm_reasoning'):
            print(f"\n🤖 LLM Analysis:")
            print(result['llm_reasoning'])
        
        print(f"\n📈 Portfolio Metrics:")
        metrics = result.get('metrics', {})
        print(f"   Asset Distribution: {metrics.get('asset_distribution', {})}")
        if metrics.get('average_expense_ratio'):
            print(f"   Avg Expense Ratio: {metrics['average_expense_ratio']}%")
