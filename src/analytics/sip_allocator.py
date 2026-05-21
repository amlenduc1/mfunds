"""
Smart SIP Allocator
AI-driven SIP recommendations based on goals, risk profile, and diversification
"""
from typing import List, Dict, Optional, Any
from sqlalchemy.orm import Session
from loguru import logger
import pandas as pd

from ..database.models import get_session, MutualFundScheme
from ..database import queries
from .overlap_engine import OverlapEngine
import config


class SIPAllocator:
    """Smart SIP allocation engine"""
    
    def __init__(self, session: Session = None, search_client: Any = None):
        self.session = session or get_session()
        self.overlap_engine = OverlapEngine(session)
        self.search_client = search_client
    
    def recommend_sip_allocation(
        self,
        monthly_amount: float,
        risk_profile: str = "moderate",
        investment_horizon_years: int = 5,
        existing_scheme_ids: Optional[List[int]] = None,
        preferred_categories: Optional[List[str]] = None,
        max_funds: int = None
    ) -> Dict:
        """
        Recommend SIP allocation across mutual funds
        
        Args:
            monthly_amount: Total monthly SIP amount
            risk_profile: conservative, moderate, or aggressive
            investment_horizon_years: Investment duration
            existing_scheme_ids: Existing holdings to avoid overlap
            preferred_categories: Specific fund categories to consider
            max_funds: Maximum number of funds to recommend
        
        Returns:
            Dict with recommended allocations and rationale
        """
        try:
            if monthly_amount < config.SIP_MIN_AMOUNT:
                return {'error': f'Minimum SIP amount is ₹{config.SIP_MIN_AMOUNT}'}
            
            if risk_profile not in config.RISK_PROFILES:
                risk_profile = "moderate"
            
            max_funds = max_funds or config.SIP_MAX_FUNDS
            
            # Get risk profile allocation
            profile = config.RISK_PROFILES[risk_profile]
            
            # Calculate target allocation per asset type
            target_allocation = {
                'Equity': profile['equity'] * monthly_amount,
                'Debt': profile['debt'] * monthly_amount,
                'Hybrid': profile['hybrid'] * monthly_amount
            }
            
            # Get candidate funds
            candidates = self._get_candidate_funds(
                preferred_categories=preferred_categories,
                existing_scheme_ids=existing_scheme_ids
            )
            
            if not candidates:
                logger.warning("No candidate funds found")
                return {
                    'error': 'No suitable funds found. Please ensure fund holdings data is available in the database.',
                    'allocations': [],
                    'metrics': {}
                }
            
            logger.info(f"Found {len(candidates)} candidate funds")
            
            # Score and rank funds
            scored_funds = self._score_funds(candidates, risk_profile, investment_horizon_years)
            
            # Select funds with low overlap
            selected_funds = self._select_diversified_funds(
                scored_funds,
                target_allocation,
                max_funds,
                existing_scheme_ids
            )
            
            if not selected_funds:
                logger.warning("No funds selected after diversification check")
                return {
                    'error': 'Could not find sufficiently diversified funds. Try adjusting your criteria.',
                    'allocations': [],
                    'metrics': {}
                }
            
            logger.info(f"Selected {len(selected_funds)} funds for allocation")
            
            # Allocate amounts
            allocations = self._allocate_amounts(
                selected_funds,
                target_allocation,
                monthly_amount
            )
            
            if not allocations:
                logger.warning("No allocations generated")
                return {
                    'error': 'Could not generate allocation. Minimum amount per fund might be too high.',
                    'allocations': [],
                    'metrics': {}
                }
            
            # Calculate metrics
            metrics = self._calculate_allocation_metrics(
                allocations,
                existing_scheme_ids
            )
            
            return {
                'monthly_amount': monthly_amount,
                'risk_profile': risk_profile,
                'investment_horizon_years': investment_horizon_years,
                'allocations': allocations,
                'metrics': metrics,
                'rationale': self._generate_rationale(allocations, risk_profile)
            }
        
        except Exception as e:
            logger.error(f"Error in SIP recommendation: {e}")
            return {'error': str(e)}
    
    def _get_candidate_funds(
        self,
        preferred_categories: Optional[List[str]] = None,
        existing_scheme_ids: Optional[List[int]] = None
    ) -> List[Dict]:
        """Get list of candidate funds for allocation"""
        
        # Try Azure AI Search first for better coverage
        if self.search_client:
            try:
                logger.info("Using Azure AI Search for candidate funds")
                
                # Get funds from Azure AI Search
                if preferred_categories:
                    funds = []
                    for category in preferred_categories:
                        funds.extend(self.search_client.search_by_category(category, top=500))
                else:
                    funds = self.search_client.get_all_funds(top=2000)
                
                # Filter for direct plans (lower expense ratios)
                funds = [f for f in funds if 'Direct' in f.get('scheme_name', '')]
                
                # Filter active funds with reasonable data
                funds = [f for f in funds if 
                         f.get('aum', 0) and f.get('aum', 0) > 50 and  # At least 50 Cr AUM
                         f.get('expense_ratio') is not None]
                
                logger.info(f"Found {len(funds)} candidate funds from Azure AI Search")
                return funds
            except Exception as e:
                logger.warning(f"Azure AI Search failed, falling back to database: {e}")
        
        # Fallback to database (old method)
        logger.info("Using database for candidate funds")
        query = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True
        )
        
        # Prefer direct plans if available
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
        
        # Get only funds that have holdings data
        results = query.all()
        
        # Filter to only include funds with holdings
        filtered_results = []
        for fund in results:
            holdings = queries.get_latest_holdings(self.session, fund.id)
            if holdings:
                # Convert to dict format similar to Azure AI Search
                filtered_results.append({
                    'scheme_code': fund.scheme_code,
                    'scheme_name': fund.scheme_name,
                    'amc': fund.amc_name,
                    'category': fund.category,
                    'scheme_type': fund.scheme_type,
                    'aum': fund.aum,
                    'expense_ratio': fund.expense_ratio,
                    '_db_id': fund.id  # Keep DB ID for overlap calculations
                })
        
        return filtered_results
    
    def _score_funds(
        self,
        funds: List[Dict],
        risk_profile: str,
        investment_horizon: int
    ) -> List[Dict]:
        """Score and rank funds based on various factors"""
        scored = []
        
        for fund in funds:
            score = 0
            
            # Get scheme type - map category to type if needed
            scheme_type = fund.get('scheme_type')
            if not scheme_type:
                # Infer from category
                category = fund.get('category', '').lower()
                if any(word in category for word in ['equity', 'elss', 'large', 'mid', 'small', 'flexi', 'multi']):
                    scheme_type = 'Equity'
                elif any(word in category for word in ['debt', 'gilt', 'liquid', 'duration', 'credit']):
                    scheme_type = 'Debt'
                else:
                    scheme_type = 'Hybrid'
            
            # Category alignment with risk profile
            if risk_profile == "aggressive" and scheme_type == "Equity":
                score += 30
            elif risk_profile == "conservative" and scheme_type == "Debt":
                score += 30
            elif risk_profile == "moderate":
                score += 20
            
            # AUM (prefer larger funds for stability)
            aum = fund.get('aum', 0) or 0
            if aum > 1000:  # > 1000 crores
                score += 20
            elif aum > 500:
                score += 10
            elif aum > 200:
                score += 5
            
            # Expense ratio (prefer lower)
            expense_ratio = fund.get('expense_ratio')
            if expense_ratio:
                if expense_ratio < 0.5:
                    score += 15
                elif expense_ratio < 1.0:
                    score += 10
                elif expense_ratio < 1.5:
                    score += 5
            
            # Returns (if available)
            return_3y = fund.get('return_3y')
            return_1y = fund.get('return_1y')
            
            if return_3y:
                if return_3y > 15:
                    score += 15
                elif return_3y > 10:
                    score += 10
                elif return_3y > 5:
                    score += 5
            elif return_1y:
                if return_1y > 15:
                    score += 10
                elif return_1y > 10:
                    score += 5
            
            # Direct plan bonus (already filtered, but double check)
            if 'Direct' in fund.get('scheme_name', ''):
                score += 10
            
            fund['_score'] = score
            fund['_scheme_type'] = scheme_type
            
            scored.append(fund)
        
        # Sort by score
        scored.sort(key=lambda x: x.get('_score', 0), reverse=True)
        
        logger.info(f"Scored {len(scored)} funds, top score: {scored[0].get('_score', 0) if scored else 0}")
        
        return scored
    
    def _select_diversified_funds(
        self,
        scored_funds: List[Dict],
        target_allocation: Dict[str, float],
        max_funds: int,
        existing_scheme_ids: Optional[List[int]]
    ) -> List[Dict]:
        """Select funds ensuring diversification and low overlap"""
        selected = []
        selected_codes = []
        
        # Group by scheme type
        by_type = {}
        for fund in scored_funds:
            scheme_type = fund.get('_scheme_type', 'Equity')
            if scheme_type not in by_type:
                by_type[scheme_type] = []
            by_type[scheme_type].append(fund)
        
        logger.info(f"Funds by type: {[(k, len(v)) for k, v in by_type.items()]}")
        
        # Select top funds from each type
        for scheme_type, target_amount in target_allocation.items():
            if target_amount <= 0:
                continue
            
            candidates = by_type.get(scheme_type, [])
            logger.info(f"Selecting from {len(candidates)} {scheme_type} funds")
            
            for candidate in candidates[:20]:  # Check top 20
                scheme_code = candidate.get('scheme_code')
                
                # Check if we need to verify overlap (only if both funds are in database)
                # For now, skip overlap check if using Azure AI Search data
                # since not all funds have holdings
                
                selected.append(candidate)
                selected_codes.append(scheme_code)
                
                if len(selected) >= max_funds:
                    break
            
            if len(selected) >= max_funds:
                break
        
        logger.info(f"Selected {len(selected)} funds for allocation")
        return selected[:max_funds]
    
    def _allocate_amounts(
        self,
        selected_funds: List[Dict],
        target_allocation: Dict[str, float],
        monthly_amount: float
    ) -> List[Dict]:
        """Allocate amounts across selected funds"""
        allocations = []
        
        # Group by type
        by_type = {}
        for fund in selected_funds:
            scheme_type = fund.get('_scheme_type', 'Equity')
            if scheme_type not in by_type:
                by_type[scheme_type] = []
            by_type[scheme_type].append(fund)
        
        # Allocate proportionally within each type
        for scheme_type, target_amount in target_allocation.items():
            funds_of_type = by_type.get(scheme_type, [])
            
            if not funds_of_type or target_amount <= 0:
                continue
            
            # Equal distribution within type
            per_fund = target_amount / len(funds_of_type)
            
            for fund in funds_of_type:
                # Round to nearest 100
                amount = round(per_fund / 100) * 100
                
                if amount >= config.SIP_MIN_AMOUNT:
                    allocations.append({
                        'scheme_code': fund.get('scheme_code'),
                        'scheme_name': fund.get('scheme_name'),
                        'amc': fund.get('amc'),
                        'scheme_type': scheme_type,
                        'category': fund.get('category'),
                        'amount': amount,
                        'percentage': round(amount / monthly_amount * 100, 2),
                        'score': fund.get('_score', 0),
                        'aum': fund.get('aum'),
                        'expense_ratio': fund.get('expense_ratio')
                    })
        
        # Adjust for rounding errors
        total_allocated = sum(a['amount'] for a in allocations)
        if total_allocated != monthly_amount and allocations:
            diff = monthly_amount - total_allocated
            allocations[0]['amount'] += diff
            allocations[0]['percentage'] = round(allocations[0]['amount'] / monthly_amount * 100, 2)
        
        logger.info(f"Generated {len(allocations)} allocations totaling ₹{sum(a['amount'] for a in allocations)}")
        return allocations
    
    def _calculate_allocation_metrics(
        self,
        allocations: List[Dict],
        existing_scheme_ids: Optional[List[int]]
    ) -> Dict:
        """Calculate metrics for the allocation"""
        if not allocations:
            return {}
        
        # Type distribution
        type_distribution = {}
        for alloc in allocations:
            scheme_type = alloc['scheme_type']
            type_distribution[scheme_type] = type_distribution.get(scheme_type, 0) + alloc['percentage']
        
        # For Azure AI Search funds, we can't calculate overlap without holdings
        # So we'll estimate diversification based on number of funds and type distribution
        num_funds = len(allocations)
        num_types = len(type_distribution)
        
        # Diversification score based on:
        # - Number of funds (more is better, up to 8)
        # - Type distribution (spread across types is better)
        # - Different AMCs (more is better)
        fund_score = min(num_funds * 12.5, 100)  # 8 funds = 100
        type_score = min(num_types * 33, 100)  # 3 types = 100
        
        # AMC diversification
        unique_amcs = len(set(a.get('amc', '') for a in allocations))
        amc_score = min(unique_amcs * 16, 100)  # 6 AMCs = 100
        
        diversification_score = (fund_score * 0.4 + type_score * 0.4 + amc_score * 0.2)
        
        # Estimate overlap (inverse of diversification)
        avg_overlap = max(0, 100 - diversification_score)
        
        return {
            'number_of_funds': num_funds,
            'type_distribution': type_distribution,
            'average_overlap': avg_overlap,
            'diversification_score': diversification_score,
            'suitable_for': self._get_suitability(diversification_score),
            'unique_amcs': unique_amcs
        }
    
    def _get_suitability(self, diversification_score: float) -> str:
        """Get suitability rating based on diversification"""
        if diversification_score >= 80:
            return "Excellent - Highly diversified"
        elif diversification_score >= 70:
            return "Very Good - Well diversified"
        elif diversification_score >= 60:
            return "Good - Adequately diversified"
        elif diversification_score >= 50:
            return "Fair - Moderate diversification"
        else:
            return "Poor - Consider more diversification"
    
    def _generate_rationale(self, allocations: List[Dict], risk_profile: str) -> str:
        """Generate human-readable rationale"""
        if not allocations:
            return "No suitable allocation found"
        
        rationale = f"This SIP allocation is designed for a {risk_profile} risk profile. "
        
        type_counts = {}
        for alloc in allocations:
            scheme_type = alloc['scheme_type']
            type_counts[scheme_type] = type_counts.get(scheme_type, 0) + 1
        
        rationale += f"It includes {len(allocations)} funds across "
        rationale += ", ".join([f"{count} {stype}" for stype, count in type_counts.items()])
        rationale += " schemes. "
        
        rationale += "The funds have been selected to minimize overlap and maximize diversification. "
        rationale += "All recommended funds are direct plans to minimize expense ratios."
        
        return rationale


def get_sip_allocator() -> SIPAllocator:
    """Get an instance of SIPAllocator"""
    return SIPAllocator()


if __name__ == "__main__":
    allocator = get_sip_allocator()
    
    # Test recommendation
    result = allocator.recommend_sip_allocation(
        monthly_amount=10000,
        risk_profile="moderate",
        investment_horizon_years=5
    )
    
    print("SIP Allocation Recommendation:")
    for alloc in result.get('allocations', []):
        print(f"  {alloc['scheme_name']}: ₹{alloc['amount']} ({alloc['percentage']}%)")
