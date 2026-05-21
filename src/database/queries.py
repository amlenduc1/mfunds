"""
Database query helpers
"""
from sqlalchemy import func, and_, or_, desc
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pandas as pd

from .models import (
    MutualFundScheme, Holding, NAVHistory, 
    SectorAllocation, UserPortfolio, DataFetchLog
)


def get_all_schemes(session: Session, active_only: bool = True) -> List[MutualFundScheme]:
    """Get all mutual fund schemes"""
    query = session.query(MutualFundScheme)
    if active_only:
        query = query.filter(MutualFundScheme.is_active == True)
    return query.all()


def search_schemes(session: Session, search_term: str, limit: int = 50) -> List[MutualFundScheme]:
    """Search schemes by name or AMC"""
    search_pattern = f"%{search_term}%"
    return session.query(MutualFundScheme).filter(
        or_(
            MutualFundScheme.scheme_name.ilike(search_pattern),
            MutualFundScheme.amc_name.ilike(search_pattern)
        )
    ).limit(limit).all()


def get_schemes_by_amc(session: Session, amc_name: str, active_only: bool = True) -> List[MutualFundScheme]:
    """Get all schemes from a specific AMC"""
    query = session.query(MutualFundScheme).filter(
        MutualFundScheme.amc_name == amc_name
    )
    if active_only:
        query = query.filter(MutualFundScheme.is_active == True)
    return query.all()


def get_schemes_by_category(session: Session, category: str, active_only: bool = True) -> List[MutualFundScheme]:
    """Get all schemes in a specific category"""
    query = session.query(MutualFundScheme).filter(
        MutualFundScheme.category == category
    )
    if active_only:
        query = query.filter(MutualFundScheme.is_active == True)
    return query.all()


def get_all_amc_names(session: Session) -> List[str]:
    """Get list of all unique AMC names"""
    results = session.query(MutualFundScheme.amc_name).distinct().filter(
        MutualFundScheme.amc_name.isnot(None)
    ).order_by(MutualFundScheme.amc_name).all()
    return [r[0] for r in results]


def get_all_categories(session: Session) -> List[str]:
    """Get list of all unique categories"""
    results = session.query(MutualFundScheme.category).distinct().filter(
        MutualFundScheme.category.isnot(None)
    ).order_by(MutualFundScheme.category).all()
    return [r[0] for r in results]


def get_scheme_by_code(session: Session, scheme_code: str) -> Optional[MutualFundScheme]:
    """Get scheme by scheme code"""
    return session.query(MutualFundScheme).filter(
        MutualFundScheme.scheme_code == scheme_code
    ).first()


def get_latest_holdings(session: Session, scheme_id: int) -> List[Holding]:
    """Get latest holdings for a scheme"""
    latest_date = session.query(func.max(Holding.as_of_date)).filter(
        Holding.scheme_id == scheme_id
    ).scalar()
    
    if not latest_date:
        return []
    
    return session.query(Holding).filter(
        and_(
            Holding.scheme_id == scheme_id,
            Holding.as_of_date == latest_date
        )
    ).all()


def get_holdings_on_date(session: Session, scheme_id: int, as_of_date: datetime.date) -> List[Holding]:
    """Get holdings for a specific date"""
    return session.query(Holding).filter(
        and_(
            Holding.scheme_id == scheme_id,
            Holding.as_of_date == as_of_date
        )
    ).all()


def get_common_holdings(session: Session, scheme_ids: List[int]) -> pd.DataFrame:
    """Get common holdings across multiple schemes"""
    if len(scheme_ids) < 2:
        return pd.DataFrame()
    
    # Get latest holdings for each scheme
    holdings_data = []
    for scheme_id in scheme_ids:
        holdings = get_latest_holdings(session, scheme_id)
        for holding in holdings:
            holdings_data.append({
                'scheme_id': scheme_id,
                'security_name': holding.security_name,
                'isin': holding.isin,
                'weightage': holding.weightage,
                'as_of_date': holding.as_of_date
            })
    
    df = pd.DataFrame(holdings_data)
    
    if df.empty:
        return df
    
    # Find common securities
    security_counts = df.groupby('security_name')['scheme_id'].nunique()
    common_securities = security_counts[security_counts == len(scheme_ids)].index.tolist()
    
    return df[df['security_name'].isin(common_securities)]


def calculate_overlap_percentage(session: Session, scheme_id1: int, scheme_id2: int) -> Dict:
    """Calculate portfolio overlap between two schemes"""
    holdings1 = get_latest_holdings(session, scheme_id1)
    holdings2 = get_latest_holdings(session, scheme_id2)
    
    if not holdings1 or not holdings2:
        return {
            'overlap_percentage': 0,
            'common_holdings': [],
            'unique_to_scheme1': [],
            'unique_to_scheme2': [],
            'common_holdings_count': 0,
            'fund1_holdings_count': len(holdings1) if holdings1 else 0,
            'fund2_holdings_count': len(holdings2) if holdings2 else 0
        }
    
    # Create dictionaries of holdings
    h1_dict = {h.security_name: h.weightage for h in holdings1}
    h2_dict = {h.security_name: h.weightage for h in holdings2}
    
    # Find common holdings
    common_securities = set(h1_dict.keys()) & set(h2_dict.keys())
    overlap = sum(min(h1_dict[sec], h2_dict[sec]) for sec in common_securities)
    
    # Unique holdings
    unique_to_1 = set(h1_dict.keys()) - set(h2_dict.keys())
    unique_to_2 = set(h2_dict.keys()) - set(h1_dict.keys())
    
    return {
        'overlap_percentage': round(overlap, 2),
        'common_holdings': list(common_securities),
        'unique_to_scheme1': list(unique_to_1),
        'unique_to_scheme2': list(unique_to_2),
        'common_holdings_count': len(common_securities),
        'fund1_holdings_count': len(holdings1),
        'fund2_holdings_count': len(holdings2)
    }


def get_latest_sector_allocation(session: Session, scheme_id: int) -> List[SectorAllocation]:
    """Get sector allocation for a scheme"""
    latest_date = session.query(func.max(SectorAllocation.as_of_date)).filter(
        SectorAllocation.scheme_id == scheme_id
    ).scalar()
    
    if not latest_date:
        return []
    
    return session.query(SectorAllocation).filter(
        and_(
            SectorAllocation.scheme_id == scheme_id,
            SectorAllocation.as_of_date == latest_date
        )
    ).all()


def get_schemes_by_stock(session: Session, stock_name: str) -> List[Dict]:
    """Find all schemes that hold a particular stock"""
    # Get latest holdings for each scheme
    subquery = session.query(
        Holding.scheme_id,
        func.max(Holding.as_of_date).label('latest_date')
    ).group_by(Holding.scheme_id).subquery()
    
    results = session.query(
        MutualFundScheme,
        Holding
    ).join(
        Holding, Holding.scheme_id == MutualFundScheme.id
    ).join(
        subquery,
        and_(
            Holding.scheme_id == subquery.c.scheme_id,
            Holding.as_of_date == subquery.c.latest_date
        )
    ).filter(
        Holding.security_name.ilike(f"%{stock_name}%")
    ).all()
    
    return [
        {
            'scheme_name': scheme.scheme_name,
            'amc_name': scheme.amc_name,
            'weightage': holding.weightage,
            'market_value': holding.market_value,
            'as_of_date': holding.as_of_date
        }
        for scheme, holding in results
    ]


def get_nav_history(session: Session, scheme_id: int, days: int = 365) -> pd.DataFrame:
    """Get NAV history for a scheme"""
    start_date = datetime.now() - timedelta(days=days)
    
    results = session.query(NAVHistory).filter(
        and_(
            NAVHistory.scheme_id == scheme_id,
            NAVHistory.date >= start_date
        )
    ).order_by(NAVHistory.date).all()
    
    return pd.DataFrame([
        {'date': r.date, 'nav': r.nav}
        for r in results
    ])


def get_user_portfolio(session: Session, portfolio_name: str = "My Portfolio") -> List[Dict]:
    """Get user's portfolio with current values"""
    portfolio = session.query(
        UserPortfolio, MutualFundScheme
    ).join(
        MutualFundScheme, UserPortfolio.scheme_id == MutualFundScheme.id
    ).filter(
        UserPortfolio.portfolio_name == portfolio_name
    ).all()
    
    return [
        {
            'scheme_name': scheme.scheme_name,
            'amc_name': scheme.amc_name,
            'units': up.units,
            'current_nav': scheme.nav,
            'invested_amount': up.invested_amount,
            'current_value': up.units * (scheme.nav or 0),
            'gain_loss': (up.units * (scheme.nav or 0)) - (up.invested_amount or 0),
            'is_sip': up.is_sip
        }
        for up, scheme in portfolio
    ]


def get_top_accumulated_stocks(session: Session, months: int = 1) -> pd.DataFrame:
    """Get stocks most accumulated by funds in recent months"""
    cutoff_date = datetime.now() - timedelta(days=months * 30)
    
    # Get holdings from last month and this month
    recent_holdings = session.query(
        Holding.security_name,
        Holding.as_of_date,
        func.sum(Holding.weightage).label('total_weightage'),
        func.count(Holding.scheme_id).label('fund_count')
    ).filter(
        and_(
            Holding.as_of_date >= cutoff_date,
            Holding.security_type == 'Equity'
        )
    ).group_by(
        Holding.security_name,
        Holding.as_of_date
    ).all()
    
    df = pd.DataFrame([
        {
            'security_name': r.security_name,
            'as_of_date': r.as_of_date,
            'total_weightage': r.total_weightage,
            'fund_count': r.fund_count
        }
        for r in recent_holdings
    ])
    
    return df


def get_latest_data_fetch_status(session: Session) -> Dict:
    """Get status of latest data fetches"""
    latest_fetches = {}
    
    for fetch_type in ['schemes', 'holdings', 'nav']:
        latest = session.query(DataFetchLog).filter(
            DataFetchLog.fetch_type == fetch_type
        ).order_by(desc(DataFetchLog.fetch_date)).first()
        
        if latest:
            latest_fetches[fetch_type] = {
                'date': latest.fetch_date,
                'status': latest.status,
                'records': latest.records_fetched,
                'duration': latest.duration_seconds
            }
    
    return latest_fetches


def get_scheme_statistics(session: Session) -> Dict:
    """Get overall database statistics"""
    stats = {
        'total_schemes': session.query(func.count(MutualFundScheme.id)).scalar(),
        'active_schemes': session.query(func.count(MutualFundScheme.id)).filter(
            MutualFundScheme.is_active == True
        ).scalar(),
        'total_amcs': session.query(func.count(func.distinct(MutualFundScheme.amc_name))).scalar(),
        'schemes_with_holdings': session.query(
            func.count(func.distinct(Holding.scheme_id))
        ).scalar(),
        'latest_holdings_date': session.query(func.max(Holding.as_of_date)).scalar()
    }
    return stats


class DatabaseQueries:
    """
    Wrapper class for database queries with session management
    Used by Streamlit app and other clients
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize with database path"""
        from .models import get_session, init_database
        
        if db_path:
            import config
            config.DB_PATH = db_path
        
        # Initialize database if needed
        init_database()
        self.session = get_session()
    
    def get_all_funds(self) -> List[Dict]:
        """Get all mutual funds as dictionaries"""
        schemes = get_all_schemes(self.session, active_only=True)
        return [
            {
                'scheme_code': s.scheme_code,
                'scheme_name': s.scheme_name,
                'amc': s.amc_name,
                'category': s.category,
                'aum': s.aum,
                'expense_ratio': s.expense_ratio,
                'nav': s.nav,
                'nav_date': s.nav_date,
                'is_active': s.is_active,
                'is_direct': s.is_direct,
                'scheme_type': s.scheme_type
            }
            for s in schemes
        ]
    
    def get_fund_by_code(self, scheme_code: str) -> Optional[Dict]:
        """Get single fund by scheme code"""
        scheme = get_scheme_by_code(self.session, scheme_code)
        if not scheme:
            return None
        
        return {
            'scheme_code': scheme.scheme_code,
            'scheme_name': scheme.scheme_name,
            'amc': scheme.amc_name,
            'category': scheme.category,
            'aum': scheme.aum,
            'expense_ratio': scheme.expense_ratio,
            'nav': scheme.nav,
            'nav_date': scheme.nav_date,
            'is_active': scheme.is_active,
            'is_direct': scheme.is_direct,
            'scheme_type': scheme.scheme_type
        }
    
    def get_holdings(self, scheme_code: str) -> List[Dict]:
        """Get holdings for a fund"""
        scheme = get_scheme_by_code(self.session, scheme_code)
        if not scheme:
            return []
        
        holdings = get_latest_holdings(self.session, scheme.id)
        return [
            {
                'stock_name': h.security_name,
                'weightage': h.weightage,
                'security_type': h.security_type,
                'isin': h.isin
            }
            for h in holdings
        ]
    
    def get_sector_allocation(self, scheme_code: str) -> List[Dict]:
        """Get sector allocation for a fund"""
        scheme = get_scheme_by_code(self.session, scheme_code)
        if not scheme:
            return []
        
        sectors = get_latest_sector_allocation(self.session, scheme.id)
        return [
            {
                'sector': s.sector_name,
                'weightage': s.weightage
            }
            for s in sectors
        ]
    
    def get_database_stats(self) -> Dict:
        """Get database statistics"""
        stats = get_scheme_statistics(self.session)
        
        # Get total holdings count
        total_holdings = self.session.query(func.count(Holding.id)).scalar()
        
        return {
            'total_funds': stats['total_schemes'],
            'active_funds': stats['active_schemes'],
            'total_amcs': stats['total_amcs'],
            'funds_with_holdings': stats['schemes_with_holdings'],
            'total_holdings': total_holdings,
            'latest_holdings_date': stats['latest_holdings_date']
        }
    
    def search_funds(self, search_term: str, limit: int = 50) -> List[Dict]:
        """Search funds by name or AMC"""
        schemes = search_schemes(self.session, search_term, limit)
        return [
            {
                'scheme_code': s.scheme_code,
                'scheme_name': s.scheme_name,
                'amc': s.amc_name,
                'category': s.category,
                'aum': s.aum,
                'expense_ratio': s.expense_ratio,
                'nav': s.nav,
                'is_active': s.is_active
            }
            for s in schemes
        ]
    
    def get_schemes_with_holdings(self) -> List[Dict]:
        """Get all schemes that have holdings data"""
        # Get schemes that have at least one holding record
        schemes_with_holdings = self.session.query(MutualFundScheme).join(
            Holding, MutualFundScheme.id == Holding.scheme_id
        ).distinct().all()
        
        return [
            {
                'id': s.id,
                'scheme_code': s.scheme_code,
                'scheme_name': s.scheme_name,
                'amc': s.amc_name,
                'category': s.category,
                'aum': s.aum,
                'expense_ratio': s.expense_ratio,
                'nav': s.nav,
                'is_active': s.is_active
            }
            for s in schemes_with_holdings
        ]
    
    def get_all_categories(self) -> List[str]:
        """Get list of all unique categories"""
        return get_all_categories(self.session)
    
    def get_all_amc_names(self) -> List[str]:
        """Get list of all unique AMC names"""
        return get_all_amc_names(self.session)
    
    def get_recent_data_fetch_logs(self, limit: int = 10) -> List[Dict]:
        """Get recent data fetch logs"""
        logs = self.session.query(DataFetchLog).order_by(
            desc(DataFetchLog.timestamp)
        ).limit(limit).all()
        
        return [
            {
                'timestamp': log.timestamp,
                'source': log.source,
                'status': log.status,
                'records_count': log.records_count,
                'duration_seconds': log.duration_seconds,
                'error_message': log.error_message
            }
            for log in logs
        ]
    
    def close(self):
        """Close database session"""
        if self.session:
            self.session.close()

