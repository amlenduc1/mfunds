"""
Fund Manager Style Drift Detector
Track changes in fund management strategies over time
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import pandas as pd
from loguru import logger

from ..database.models import get_session, Holding
from ..database import queries


class DriftDetector:
    """Detect style drift in fund management"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
    
    def detect_portfolio_drift(
        self,
        scheme_id: int,
        months_back: int = 6
    ) -> Dict:
        """
        Detect drift in portfolio composition over time
        Compares current holdings with historical holdings
        """
        try:
            # Get current holdings
            current_holdings = queries.get_latest_holdings(self.session, scheme_id)
            
            if not current_holdings:
                return {'error': 'No current holdings available'}
            
            current_date = current_holdings[0].as_of_date
            
            # Get historical holdings
            past_date = current_date - timedelta(days=months_back * 30)
            
            past_holdings = self.session.query(Holding).filter(
                Holding.scheme_id == scheme_id,
                Holding.as_of_date >= past_date,
                Holding.as_of_date < current_date
            ).order_by(Holding.as_of_date.desc()).all()
            
            if not past_holdings:
                return {'error': 'Insufficient historical data'}
            
            # Group past holdings by date
            past_by_date = {}
            for h in past_holdings:
                if h.as_of_date not in past_by_date:
                    past_by_date[h.as_of_date] = []
                past_by_date[h.as_of_date].append(h)
            
            # Get oldest available date
            oldest_date = min(past_by_date.keys())
            old_holdings = past_by_date[oldest_date]
            
            # Analyze changes
            drift_analysis = self._analyze_holdings_drift(
                old_holdings,
                current_holdings
            )
            
            drift_analysis['comparison_period'] = {
                'from_date': oldest_date,
                'to_date': current_date,
                'months': months_back
            }
            
            return drift_analysis
        
        except Exception as e:
            logger.error(f"Error detecting portfolio drift: {e}")
            return {'error': str(e)}
    
    def _analyze_holdings_drift(
        self,
        old_holdings: List[Holding],
        new_holdings: List[Holding]
    ) -> Dict:
        """Analyze drift between two sets of holdings"""
        # Create dictionaries
        old_dict = {h.security_name: h.weightage for h in old_holdings}
        new_dict = {h.security_name: h.weightage for h in new_holdings}
        
        old_stocks = set(old_dict.keys())
        new_stocks = set(new_dict.keys())
        
        # Calculate metrics
        stocks_added = new_stocks - old_stocks
        stocks_removed = old_stocks - new_stocks
        stocks_common = old_stocks & new_stocks
        
        # Calculate position changes
        position_changes = []
        for stock in stocks_common:
            old_weight = old_dict[stock]
            new_weight = new_dict[stock]
            change = new_weight - old_weight
            
            if abs(change) > 0.5:  # Significant change
                position_changes.append({
                    'stock': stock,
                    'old_weightage': round(old_weight, 2),
                    'new_weightage': round(new_weight, 2),
                    'change': round(change, 2)
                })
        
        position_changes.sort(key=lambda x: abs(x['change']), reverse=True)
        
        # Calculate turnover (simple approximation)
        turnover = (len(stocks_added) + len(stocks_removed)) / len(old_stocks) * 100 if old_stocks else 0
        
        # Drift severity
        drift_score = (
            len(stocks_added) * 2 +
            len(stocks_removed) * 2 +
            len([c for c in position_changes if abs(c['change']) > 2])
        )
        
        if drift_score > 20:
            drift_level = 'High'
        elif drift_score > 10:
            drift_level = 'Medium'
        else:
            drift_level = 'Low'
        
        return {
            'drift_level': drift_level,
            'drift_score': drift_score,
            'turnover_percentage': round(turnover, 2),
            'stocks_added': list(stocks_added)[:10],
            'stocks_removed': list(stocks_removed)[:10],
            'significant_position_changes': position_changes[:10],
            'summary': self._get_drift_summary(drift_level, turnover)
        }
    
    def detect_sector_drift(self, scheme_id: int, months_back: int = 6) -> Dict:
        """Detect drift in sector allocation"""
        try:
            # Get current and historical sector allocations
            current_date = datetime.now().date()
            past_date = current_date - timedelta(days=months_back * 30)
            
            # Calculate sector allocations from holdings
            current_holdings = queries.get_latest_holdings(self.session, scheme_id)
            
            if not current_holdings:
                return {'error': 'No holdings available'}
            
            current_sectors = self._calculate_sector_allocation(current_holdings)
            
            # Get historical
            current_date = current_holdings[0].as_of_date
            past_holdings = self.session.query(Holding).filter(
                Holding.scheme_id == scheme_id,
                Holding.as_of_date < current_date
            ).order_by(Holding.as_of_date.desc()).limit(100).all()
            
            if past_holdings:
                past_sectors = self._calculate_sector_allocation(past_holdings)
                
                # Calculate changes
                sector_changes = []
                all_sectors = set(current_sectors.keys()) | set(past_sectors.keys())
                
                for sector in all_sectors:
                    old_alloc = past_sectors.get(sector, 0)
                    new_alloc = current_sectors.get(sector, 0)
                    change = new_alloc - old_alloc
                    
                    if abs(change) > 2:  # >2% change
                        sector_changes.append({
                            'sector': sector,
                            'old_allocation': round(old_alloc, 2),
                            'new_allocation': round(new_alloc, 2),
                            'change': round(change, 2)
                        })
                
                sector_changes.sort(key=lambda x: abs(x['change']), reverse=True)
                
                return {
                    'sector_changes': sector_changes,
                    'significant_changes_count': len(sector_changes),
                    'interpretation': self._interpret_sector_changes(sector_changes)
                }
            
            return {'error': 'Insufficient historical sector data'}
        
        except Exception as e:
            logger.error(f"Error detecting sector drift: {e}")
            return {'error': str(e)}
    
    def _calculate_sector_allocation(self, holdings: List[Holding]) -> Dict[str, float]:
        """Calculate sector allocation from holdings"""
        sectors = {}
        for holding in holdings:
            sector = holding.sector or 'Other'
            weightage = holding.weightage or 0
            sectors[sector] = sectors.get(sector, 0) + weightage
        
        return sectors
    
    def _get_drift_summary(self, drift_level: str, turnover: float) -> str:
        """Generate drift summary"""
        if drift_level == 'High':
            return (
                f"Significant portfolio changes detected with {turnover:.1f}% turnover. "
                "Fund manager has materially altered the portfolio composition. "
                "Review if this aligns with the fund's stated strategy."
            )
        elif drift_level == 'Medium':
            return (
                f"Moderate portfolio changes with {turnover:.1f}% turnover. "
                "Some rebalancing activity detected. Monitor if pattern continues."
            )
        else:
            return (
                f"Low drift with {turnover:.1f}% turnover. "
                "Portfolio composition remains relatively stable."
            )
    
    def _interpret_sector_changes(self, changes: List[Dict]) -> str:
        """Interpret sector allocation changes"""
        if not changes:
            return "Sector allocation remains stable."
        
        increased = [c for c in changes if c['change'] > 0]
        decreased = [c for c in changes if c['change'] < 0]
        
        interpretation = "Sector allocation changes detected: "
        
        if increased:
            top_increase = increased[0]
            interpretation += f"Increased {top_increase['sector']} by {top_increase['change']:.1f}%. "
        
        if decreased:
            top_decrease = decreased[0]
            interpretation += f"Decreased {top_decrease['sector']} by {abs(top_decrease['change']):.1f}%."
        
        return interpretation


def get_drift_detector() -> DriftDetector:
    """Get an instance of DriftDetector"""
    return DriftDetector()
