"""
Sector Concentration Analyzer
Visualize and analyze sector exposure across portfolio
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
import pandas as pd
from loguru import logger

from ..database.models import get_session
from ..database import queries
import config


class SectorAnalyzer:
    """Analyze sector concentration and exposure"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
    
    def get_sector_allocation(self, scheme_id: int) -> pd.DataFrame:
        """Get sector allocation for a single scheme"""
        try:
            holdings = queries.get_latest_holdings(self.session, scheme_id)
            
            if not holdings:
                return pd.DataFrame()
            
            # Group by sector
            sector_data = {}
            for holding in holdings:
                sector = holding.sector or 'Other'
                weightage = holding.weightage or 0
                
                if sector in sector_data:
                    sector_data[sector] += weightage
                else:
                    sector_data[sector] = weightage
            
            df = pd.DataFrame([
                {'sector': sector, 'allocation': allocation}
                for sector, allocation in sector_data.items()
            ])
            
            df = df.sort_values('allocation', ascending=False)
            
            return df
        
        except Exception as e:
            logger.error(f"Error getting sector allocation: {e}")
            return pd.DataFrame()
    
    def get_portfolio_sector_exposure(self, scheme_ids: List[int]) -> pd.DataFrame:
        """Get combined sector exposure across multiple schemes"""
        try:
            all_sectors = {}
            
            for scheme_id in scheme_ids:
                holdings = queries.get_latest_holdings(self.session, scheme_id)
                
                for holding in holdings:
                    sector = holding.sector or 'Other'
                    weightage = holding.weightage or 0
                    
                    if sector in all_sectors:
                        all_sectors[sector] += weightage
                    else:
                        all_sectors[sector] = weightage
            
            # Normalize to percentage
            total = sum(all_sectors.values())
            if total > 0:
                all_sectors = {k: (v / total * 100) for k, v in all_sectors.items()}
            
            df = pd.DataFrame([
                {'sector': sector, 'exposure_percentage': exposure}
                for sector, exposure in all_sectors.items()
            ])
            
            df = df.sort_values('exposure_percentage', ascending=False)
            
            return df
        
        except Exception as e:
            logger.error(f"Error getting portfolio sector exposure: {e}")
            return pd.DataFrame()
    
    def identify_concentration_risk(
        self,
        scheme_ids: List[int],
        threshold: float = 25.0
    ) -> Dict:
        """Identify sectors with excessive concentration"""
        try:
            exposure_df = self.get_portfolio_sector_exposure(scheme_ids)
            
            if exposure_df.empty:
                return {'concentrated_sectors': [], 'risk_level': 'Unknown'}
            
            concentrated = exposure_df[
                exposure_df['exposure_percentage'] > threshold
            ].to_dict('records')
            
            # Calculate risk level
            max_exposure = exposure_df['exposure_percentage'].max()
            
            if max_exposure > 40:
                risk_level = 'High'
            elif max_exposure > 30:
                risk_level = 'Medium'
            else:
                risk_level = 'Low'
            
            return {
                'concentrated_sectors': concentrated,
                'risk_level': risk_level,
                'max_sector_exposure': round(max_exposure, 2),
                'recommendation': self._get_concentration_recommendation(concentrated, risk_level)
            }
        
        except Exception as e:
            logger.error(f"Error identifying concentration risk: {e}")
            return {'error': str(e)}
    
    def compare_sector_allocation(
        self,
        scheme_ids: List[int],
        benchmark_sectors: Optional[Dict[str, float]] = None
    ) -> pd.DataFrame:
        """Compare sector allocation across schemes and optional benchmark"""
        try:
            data = []
            
            for scheme_id in scheme_ids:
                scheme_df = self.get_sector_allocation(scheme_id)
                
                if not scheme_df.empty:
                    scheme = self.session.query(queries.MutualFundScheme).get(scheme_id)
                    scheme_name = scheme.scheme_name if scheme else f"Scheme {scheme_id}"
                    
                    for _, row in scheme_df.iterrows():
                        data.append({
                            'scheme': scheme_name,
                            'sector': row['sector'],
                            'allocation': row['allocation']
                        })
            
            df = pd.DataFrame(data)
            
            if not df.empty and benchmark_sectors:
                for sector, allocation in benchmark_sectors.items():
                    df = df.append({
                        'scheme': 'Benchmark',
                        'sector': sector,
                        'allocation': allocation
                    }, ignore_index=True)
            
            # Pivot for easier comparison
            if not df.empty:
                pivot_df = df.pivot(
                    index='sector',
                    columns='scheme',
                    values='allocation'
                ).fillna(0)
                
                return pivot_df
            
            return df
        
        except Exception as e:
            logger.error(f"Error comparing sector allocation: {e}")
            return pd.DataFrame()
    
    def get_sector_wise_stock_exposure(
        self,
        scheme_ids: List[int],
        sector: str
    ) -> pd.DataFrame:
        """Get detailed stock-level exposure for a specific sector"""
        try:
            stocks_data = []
            
            for scheme_id in scheme_ids:
                holdings = queries.get_latest_holdings(self.session, scheme_id)
                
                for holding in holdings:
                    if holding.sector and holding.sector.lower() == sector.lower():
                        stocks_data.append({
                            'scheme_id': scheme_id,
                            'stock': holding.security_name,
                            'weightage': holding.weightage or 0,
                            'market_value': holding.market_value or 0
                        })
            
            df = pd.DataFrame(stocks_data)
            
            if not df.empty:
                # Aggregate by stock
                stock_summary = df.groupby('stock').agg({
                    'weightage': 'sum',
                    'market_value': 'sum',
                    'scheme_id': 'count'
                }).rename(columns={'scheme_id': 'fund_count'})
                
                stock_summary = stock_summary.sort_values('weightage', ascending=False)
                
                return stock_summary
            
            return df
        
        except Exception as e:
            logger.error(f"Error getting sector-wise stock exposure: {e}")
            return pd.DataFrame()
    
    def _get_concentration_recommendation(
        self,
        concentrated_sectors: List[Dict],
        risk_level: str
    ) -> str:
        """Get recommendation for concentration risk"""
        if risk_level == 'High':
            return (
                "High concentration risk detected. Consider rebalancing your portfolio "
                "to reduce exposure to over-concentrated sectors. Look for funds with "
                "different sectoral allocations."
            )
        elif risk_level == 'Medium':
            return (
                "Moderate concentration detected. Monitor these sectors and consider "
                "diversifying if you're uncomfortable with the concentration."
            )
        else:
            return (
                "Sector allocation is well-diversified. Continue monitoring "
                "periodically to maintain balance."
            )


def get_sector_analyzer() -> SectorAnalyzer:
    """Get an instance of SectorAnalyzer"""
    return SectorAnalyzer()
