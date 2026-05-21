"""
Hidden Stock Exposure Tracker
Discover indirect stock holdings across multiple funds
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
import pandas as pd
from loguru import logger

from ..database.models import get_session
from ..database import queries


class ExposureTracker:
    """Track hidden/indirect stock exposure across portfolio"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
    
    def get_total_stock_exposure(
        self,
        scheme_ids: List[int],
        min_exposure: float = 0.5
    ) -> pd.DataFrame:
        """
        Get total exposure to each stock across all funds
        Shows hidden/cumulative exposure
        """
        try:
            stock_exposure = {}
            fund_holdings = {}
            
            for scheme_id in scheme_ids:
                holdings = queries.get_latest_holdings(self.session, scheme_id)
                
                for holding in holdings:
                    stock = holding.security_name
                    weightage = holding.weightage or 0
                    
                    if stock not in stock_exposure:
                        stock_exposure[stock] = 0
                        fund_holdings[stock] = []
                    
                    stock_exposure[stock] += weightage
                    fund_holdings[stock].append({
                        'scheme_id': scheme_id,
                        'weightage': weightage
                    })
            
            # Create dataframe
            data = []
            for stock, total_exposure in stock_exposure.items():
                if total_exposure >= min_exposure:
                    data.append({
                        'stock': stock,
                        'total_exposure': round(total_exposure, 2),
                        'num_funds': len(fund_holdings[stock]),
                        'avg_exposure_per_fund': round(total_exposure / len(fund_holdings[stock]), 2)
                    })
            
            df = pd.DataFrame(data)
            
            if not df.empty:
                df = df.sort_values('total_exposure', ascending=False)
            
            return df
        
        except Exception as e:
            logger.error(f"Error getting total stock exposure: {e}")
            return pd.DataFrame()
    
    def identify_overexposed_stocks(
        self,
        scheme_ids: List[int],
        threshold: float = 10.0
    ) -> Dict:
        """Identify stocks with excessive combined exposure"""
        try:
            exposure_df = self.get_total_stock_exposure(scheme_ids)
            
            if exposure_df.empty:
                return {'overexposed_stocks': [], 'risk_assessment': 'Unknown'}
            
            overexposed = exposure_df[
                exposure_df['total_exposure'] > threshold
            ].to_dict('records')
            
            # Risk assessment
            if overexposed:
                max_exposure = max(s['total_exposure'] for s in overexposed)
                if max_exposure > 20:
                    risk_level = 'High'
                elif max_exposure > 15:
                    risk_level = 'Medium'
                else:
                    risk_level = 'Low'
            else:
                risk_level = 'Low'
            
            return {
                'overexposed_stocks': overexposed,
                'count': len(overexposed),
                'risk_level': risk_level,
                'recommendation': self._get_exposure_recommendation(risk_level)
            }
        
        except Exception as e:
            logger.error(f"Error identifying overexposed stocks: {e}")
            return {'error': str(e)}
    
    def get_stock_fund_breakdown(
        self,
        stock_name: str,
        scheme_ids: Optional[List[int]] = None
    ) -> Dict:
        """Get detailed breakdown of which funds hold a particular stock"""
        try:
            # Use queries to find schemes holding this stock
            all_schemes = queries.get_schemes_by_stock(self.session, stock_name)
            
            if scheme_ids:
                # Filter to only requested schemes
                all_schemes = [
                    s for s in all_schemes
                    if any(scheme_ids)  # Would need scheme ID in result
                ]
            
            total_exposure = sum(s['weightage'] for s in all_schemes)
            
            return {
                'stock_name': stock_name,
                'total_exposure': round(total_exposure, 2),
                'num_funds': len(all_schemes),
                'fund_details': all_schemes
            }
        
        except Exception as e:
            logger.error(f"Error getting stock fund breakdown: {e}")
            return {'error': str(e)}
    
    def find_concentrated_positions(
        self,
        scheme_ids: List[int],
        top_n: int = 20
    ) -> pd.DataFrame:
        """Find most concentrated stock positions across portfolio"""
        exposure_df = self.get_total_stock_exposure(scheme_ids)
        
        if not exposure_df.empty:
            return exposure_df.head(top_n)
        
        return exposure_df
    
    def calculate_portfolio_concentration_ratio(
        self,
        scheme_ids: List[int]
    ) -> Dict:
        """Calculate concentration metrics (e.g., HHI, top 10 exposure)"""
        try:
            exposure_df = self.get_total_stock_exposure(scheme_ids, min_exposure=0)
            
            if exposure_df.empty:
                return {'error': 'No exposure data available'}
            
            # Top 10 concentration
            top_10_exposure = exposure_df.head(10)['total_exposure'].sum()
            
            # Herfindahl-Hirschman Index (HHI)
            hhi = sum((exposure_df['total_exposure'] ** 2).values)
            
            # Effective number of stocks
            if hhi > 0:
                effective_stocks = 1 / (hhi / 10000)
            else:
                effective_stocks = 0
            
            return {
                'top_10_exposure': round(top_10_exposure, 2),
                'hhi_index': round(hhi, 2),
                'effective_number_of_stocks': round(effective_stocks, 2),
                'total_unique_stocks': len(exposure_df),
                'concentration_level': self._get_concentration_level(top_10_exposure)
            }
        
        except Exception as e:
            logger.error(f"Error calculating concentration ratio: {e}")
            return {'error': str(e)}
    
    def _get_concentration_level(self, top_10_exposure: float) -> str:
        """Determine concentration level based on top 10 exposure"""
        if top_10_exposure > 50:
            return 'Very High - Significant concentration in few stocks'
        elif top_10_exposure > 40:
            return 'High - Considerable concentration'
        elif top_10_exposure > 30:
            return 'Moderate - Balanced concentration'
        else:
            return 'Low - Well diversified'
    
    def _get_exposure_recommendation(self, risk_level: str) -> str:
        """Get recommendation based on exposure risk"""
        if risk_level == 'High':
            return (
                "High stock concentration risk detected. Your portfolio has significant "
                "exposure to few stocks across multiple funds. Consider diversifying or "
                "reducing exposure to overweighted stocks."
            )
        elif risk_level == 'Medium':
            return (
                "Moderate concentration detected. Monitor these positions and ensure "
                "you're comfortable with the risk of concentration."
            )
        else:
            return (
                "Stock exposure is well-distributed. Continue periodic monitoring."
            )


def get_exposure_tracker() -> ExposureTracker:
    """Get an instance of ExposureTracker"""
    return ExposureTracker()
