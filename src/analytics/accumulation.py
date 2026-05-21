"""
Monthly Accumulation Analytics
Track which stocks funds are accumulating or reducing
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import pandas as pd
from loguru import logger

from ..database.models import get_session, Holding, MutualFundScheme
from sqlalchemy import and_, func


class AccumulationTracker:
    """Track stock accumulation/reduction by funds"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
    
    def get_top_accumulated_stocks(
        self,
        months: int = 1,
        min_funds: int = 3,
        top_n: int = 20
    ) -> pd.DataFrame:
        """
        Get stocks that are being accumulated most by funds
        
        Args:
            months: Look back period in months
            min_funds: Minimum number of funds accumulating
            top_n: Number of top stocks to return
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=months * 30)
            
            # Get holdings in time window
            recent_holdings = self.session.query(
                Holding.security_name,
                Holding.as_of_date,
                func.count(Holding.scheme_id).label('fund_count'),
                func.sum(Holding.weightage).label('total_weightage'),
                func.avg(Holding.weightage).label('avg_weightage')
            ).filter(
                and_(
                    Holding.as_of_date >= cutoff_date,
                    Holding.security_type == 'Equity'
                )
            ).group_by(
                Holding.security_name,
                Holding.as_of_date
            ).all()
            
            # Convert to dataframe
            df = pd.DataFrame([
                {
                    'security_name': r.security_name,
                    'as_of_date': r.as_of_date,
                    'fund_count': r.fund_count,
                    'total_weightage': r.total_weightage or 0,
                    'avg_weightage': r.avg_weightage or 0
                }
                for r in recent_holdings
            ])
            
            if df.empty:
                return df
            
            # Calculate change in fund count (proxy for accumulation)
            stock_summary = []
            
            for stock in df['security_name'].unique():
                stock_df = df[df['security_name'] == stock].sort_values('as_of_date')
                
                if len(stock_df) >= 2:
                    latest = stock_df.iloc[-1]
                    oldest = stock_df.iloc[0]
                    
                    fund_change = latest['fund_count'] - oldest['fund_count']
                    weight_change = latest['total_weightage'] - oldest['total_weightage']
                    
                    if latest['fund_count'] >= min_funds:
                        stock_summary.append({
                            'stock': stock,
                            'current_fund_count': latest['fund_count'],
                            'fund_count_change': fund_change,
                            'current_total_weightage': round(latest['total_weightage'], 2),
                            'weightage_change': round(weight_change, 2),
                            'accumulation_score': fund_change * 10 + weight_change
                        })
            
            result_df = pd.DataFrame(stock_summary)
            
            if not result_df.empty:
                result_df = result_df.sort_values('accumulation_score', ascending=False).head(top_n)
            
            return result_df
        
        except Exception as e:
            logger.error(f"Error getting top accumulated stocks: {e}")
            return pd.DataFrame()
    
    def get_top_reduced_stocks(
        self,
        months: int = 1,
        top_n: int = 20
    ) -> pd.DataFrame:
        """Get stocks being reduced/sold by funds"""
        try:
            df = self.get_top_accumulated_stocks(months=months, min_funds=1, top_n=1000)
            
            if df.empty:
                return df
            
            # Filter for negative changes
            reduced = df[
                (df['fund_count_change'] < 0) | (df['weightage_change'] < 0)
            ].sort_values('accumulation_score').head(top_n)
            
            return reduced
        
        except Exception as e:
            logger.error(f"Error getting top reduced stocks: {e}")
            return pd.DataFrame()
    
    def get_fund_accumulation_activity(
        self,
        scheme_id: int,
        months: int = 3
    ) -> Dict:
        """Get accumulation/reduction activity for a specific fund"""
        try:
            cutoff_date = datetime.now().date() - timedelta(days=months * 30)
            
            # Get recent holdings
            recent_holdings = self.session.query(Holding).filter(
                and_(
                    Holding.scheme_id == scheme_id,
                    Holding.as_of_date >= cutoff_date
                )
            ).order_by(Holding.as_of_date.desc()).all()
            
            if not recent_holdings:
                return {'error': 'No recent holdings data'}
            
            # Group by date
            by_date = {}
            for h in recent_holdings:
                if h.as_of_date not in by_date:
                    by_date[h.as_of_date] = {}
                by_date[h.as_of_date][h.security_name] = h.weightage
            
            # Get two most recent dates
            dates = sorted(by_date.keys(), reverse=True)
            
            if len(dates) < 2:
                return {'error': 'Need at least 2 data points'}
            
            latest = by_date[dates[0]]
            previous = by_date[dates[1]]
            
            # Calculate changes
            added_stocks = []
            removed_stocks = []
            increased_positions = []
            decreased_positions = []
            
            for stock, weight in latest.items():
                if stock not in previous:
                    added_stocks.append({'stock': stock, 'weightage': weight})
                else:
                    change = weight - previous[stock]
                    if change > 0.5:
                        increased_positions.append({
                            'stock': stock,
                            'old_weightage': previous[stock],
                            'new_weightage': weight,
                            'change': change
                        })
                    elif change < -0.5:
                        decreased_positions.append({
                            'stock': stock,
                            'old_weightage': previous[stock],
                            'new_weightage': weight,
                            'change': change
                        })
            
            for stock, weight in previous.items():
                if stock not in latest:
                    removed_stocks.append({'stock': stock, 'weightage': weight})
            
            # Sort by magnitude
            increased_positions.sort(key=lambda x: x['change'], reverse=True)
            decreased_positions.sort(key=lambda x: x['change'])
            
            scheme = self.session.query(MutualFundScheme).get(scheme_id)
            
            return {
                'scheme_name': scheme.scheme_name if scheme else 'Unknown',
                'period': {
                    'from': dates[1],
                    'to': dates[0]
                },
                'added_stocks': added_stocks[:10],
                'removed_stocks': removed_stocks[:10],
                'increased_positions': increased_positions[:10],
                'decreased_positions': decreased_positions[:10],
                'summary': self._get_activity_summary(
                    len(added_stocks),
                    len(removed_stocks),
                    len(increased_positions),
                    len(decreased_positions)
                )
            }
        
        except Exception as e:
            logger.error(f"Error getting fund accumulation activity: {e}")
            return {'error': str(e)}
    
    def identify_trending_stocks(self, months: int = 1) -> Dict:
        """Identify stocks with consistent accumulation or reduction trends"""
        try:
            accumulated = self.get_top_accumulated_stocks(months=months, top_n=10)
            reduced = self.get_top_reduced_stocks(months=months, top_n=10)
            
            return {
                'trending_up': accumulated.to_dict('records') if not accumulated.empty else [],
                'trending_down': reduced.to_dict('records') if not reduced.empty else [],
                'interpretation': self._interpret_trends(accumulated, reduced)
            }
        
        except Exception as e:
            logger.error(f"Error identifying trending stocks: {e}")
            return {'error': str(e)}
    
    def _get_activity_summary(
        self,
        added: int,
        removed: int,
        increased: int,
        decreased: int
    ) -> str:
        """Generate activity summary"""
        total_activity = added + removed + increased + decreased
        
        if total_activity == 0:
            return "Minimal portfolio activity detected."
        
        summary = f"Portfolio activity: "
        
        if added > 0:
            summary += f"{added} new stocks added. "
        if removed > 0:
            summary += f"{removed} stocks removed. "
        if increased > 0:
            summary += f"{increased} positions increased. "
        if decreased > 0:
            summary += f"{decreased} positions decreased."
        
        return summary
    
    def _interpret_trends(self, accumulated: pd.DataFrame, reduced: pd.DataFrame) -> str:
        """Interpret accumulation/reduction trends"""
        interpretation = ""
        
        if not accumulated.empty:
            top_stock = accumulated.iloc[0]
            interpretation += (
                f"Most accumulated: {top_stock['stock']} "
                f"(held by {top_stock['current_fund_count']} funds, "
                f"+{top_stock['fund_count_change']} funds added). "
            )
        
        if not reduced.empty:
            top_reduced = reduced.iloc[0]
            interpretation += (
                f"Most reduced: {top_reduced['stock']} "
                f"({top_reduced['fund_count_change']} funds reduced exposure)."
            )
        
        if not interpretation:
            interpretation = "No significant accumulation or reduction trends detected."
        
        return interpretation


def get_accumulation_tracker() -> AccumulationTracker:
    """Get an instance of AccumulationTracker"""
    return AccumulationTracker()
