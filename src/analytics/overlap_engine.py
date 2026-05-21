"""
Mutual Fund Overlap Engine
Analyzes portfolio overlap between different funds
"""
from typing import List, Dict, Tuple
from sqlalchemy.orm import Session
import pandas as pd
from loguru import logger

from ..database.models import get_session, MutualFundScheme
from ..database import queries


class OverlapEngine:
    """Analyzes overlap between mutual funds"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
    
    def calculate_overlap(self, scheme_id1: int, scheme_id2: int) -> Dict:
        """
        Calculate overlap between two schemes
        Returns overlap percentage and detailed breakdown
        """
        try:
            result = queries.calculate_overlap_percentage(
                self.session, scheme_id1, scheme_id2
            )
            
            # Get scheme details
            scheme1 = self.session.query(MutualFundScheme).get(scheme_id1)
            scheme2 = self.session.query(MutualFundScheme).get(scheme_id2)
            
            result['scheme1_name'] = scheme1.scheme_name if scheme1 else 'Unknown'
            result['scheme2_name'] = scheme2.scheme_name if scheme2 else 'Unknown'
            
            return result
        
        except Exception as e:
            logger.error(f"Error calculating overlap: {e}")
            return {'error': str(e)}
    
    def calculate_multi_fund_overlap(self, scheme_ids: List[int]) -> pd.DataFrame:
        """
        Calculate overlap matrix for multiple funds
        Returns DataFrame with pairwise overlaps
        """
        try:
            n = len(scheme_ids)
            overlap_matrix = pd.DataFrame(
                index=range(n),
                columns=range(n),
                dtype=float
            )
            
            scheme_names = []
            for scheme_id in scheme_ids:
                scheme = self.session.query(MutualFundScheme).get(scheme_id)
                scheme_names.append(scheme.scheme_name if scheme else f"Scheme {scheme_id}")
            
            # Calculate pairwise overlaps
            for i in range(n):
                for j in range(n):
                    if i == j:
                        overlap_matrix.iloc[i, j] = 100.0
                    elif i < j:
                        result = self.calculate_overlap(scheme_ids[i], scheme_ids[j])
                        overlap = result.get('overlap_percentage', 0)
                        overlap_matrix.iloc[i, j] = overlap
                        overlap_matrix.iloc[j, i] = overlap
            
            overlap_matrix.index = scheme_names
            overlap_matrix.columns = scheme_names
            
            return overlap_matrix
        
        except Exception as e:
            logger.error(f"Error calculating multi-fund overlap: {e}")
            return pd.DataFrame()
    
    def find_low_overlap_combinations(
        self,
        scheme_ids: List[int],
        max_overlap: float = 30.0
    ) -> List[Dict]:
        """
        Find combinations of funds with low overlap
        Useful for building diversified portfolios
        """
        try:
            combinations = []
            n = len(scheme_ids)
            
            for i in range(n):
                for j in range(i + 1, n):
                    result = self.calculate_overlap(scheme_ids[i], scheme_ids[j])
                    overlap = result.get('overlap_percentage', 0)
                    
                    if overlap <= max_overlap:
                        combinations.append({
                            'scheme1_id': scheme_ids[i],
                            'scheme2_id': scheme_ids[j],
                            'scheme1_name': result.get('scheme1_name'),
                            'scheme2_name': result.get('scheme2_name'),
                            'overlap_percentage': overlap,
                            'common_holdings_count': result.get('common_count', 0)
                        })
            
            # Sort by lowest overlap
            combinations.sort(key=lambda x: x['overlap_percentage'])
            
            return combinations
        
        except Exception as e:
            logger.error(f"Error finding low overlap combinations: {e}")
            return []
    
    def analyze_portfolio_overlap(self, portfolio_scheme_ids: List[int]) -> Dict:
        """
        Analyze overall overlap in a portfolio
        Returns metrics like average overlap, highest overlap pairs, etc.
        """
        try:
            if len(portfolio_scheme_ids) < 2:
                return {'error': 'Need at least 2 schemes to analyze overlap'}
            
            overlap_matrix = self.calculate_multi_fund_overlap(portfolio_scheme_ids)
            
            if overlap_matrix.empty:
                return {'error': 'Could not calculate overlap matrix'}
            
            # Calculate statistics
            # Get upper triangle values (excluding diagonal)
            import numpy as np
            mask = np.triu(np.ones_like(overlap_matrix, dtype=bool), k=1)
            overlap_values = overlap_matrix.where(mask).stack().values
            
            avg_overlap = float(np.mean(overlap_values))
            max_overlap = float(np.max(overlap_values))
            min_overlap = float(np.min(overlap_values))
            
            # Find highest overlap pair
            max_idx = np.unravel_index(np.argmax(overlap_matrix.where(mask).values, axis=None), overlap_matrix.shape)
            highest_overlap_pair = {
                'fund1': overlap_matrix.index[max_idx[0]],
                'fund2': overlap_matrix.columns[max_idx[1]],
                'overlap': max_overlap
            }
            
            # Diversification score (inverse of average overlap)
            diversification_score = 100 - avg_overlap
            
            return {
                'average_overlap': round(avg_overlap, 2),
                'max_overlap': round(max_overlap, 2),
                'min_overlap': round(min_overlap, 2),
                'highest_overlap_pair': highest_overlap_pair,
                'diversification_score': round(diversification_score, 2),
                'overlap_matrix': overlap_matrix
            }
        
        except Exception as e:
            logger.error(f"Error analyzing portfolio overlap: {e}")
            return {'error': str(e)}
    
    def get_unique_exposure(self, scheme_id: int, other_scheme_ids: List[int]) -> Dict:
        """
        Get unique holdings in a scheme compared to others
        Useful to identify what unique value a fund adds to portfolio
        """
        try:
            scheme_holdings = set()
            other_holdings = set()
            
            # Get holdings for target scheme
            target_holdings = queries.get_latest_holdings(self.session, scheme_id)
            scheme_holdings = {h.security_name for h in target_holdings}
            
            # Get holdings for other schemes
            for other_id in other_scheme_ids:
                other_h = queries.get_latest_holdings(self.session, other_id)
                other_holdings.update(h.security_name for h in other_h)
            
            # Find unique holdings
            unique_holdings = scheme_holdings - other_holdings
            common_holdings = scheme_holdings & other_holdings
            
            # Get details of unique holdings
            unique_details = [
                {
                    'security_name': h.security_name,
                    'weightage': h.weightage,
                    'sector': h.sector
                }
                for h in target_holdings
                if h.security_name in unique_holdings
            ]
            
            unique_details.sort(key=lambda x: x['weightage'], reverse=True)
            
            scheme = self.session.query(MutualFundScheme).get(scheme_id)
            
            return {
                'scheme_name': scheme.scheme_name if scheme else 'Unknown',
                'total_holdings': len(scheme_holdings),
                'unique_holdings': len(unique_holdings),
                'common_holdings': len(common_holdings),
                'unique_percentage': round(len(unique_holdings) / len(scheme_holdings) * 100, 2) if scheme_holdings else 0,
                'unique_holdings_details': unique_details[:20]  # Top 20
            }
        
        except Exception as e:
            logger.error(f"Error getting unique exposure: {e}")
            return {'error': str(e)}


def get_overlap_engine() -> OverlapEngine:
    """Get an instance of OverlapEngine"""
    return OverlapEngine()


if __name__ == "__main__":
    engine = get_overlap_engine()
    
    # Test with sample scheme IDs
    result = engine.calculate_overlap(1, 2)
    print(f"Overlap: {result}")
