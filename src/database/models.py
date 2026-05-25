"""
Database models for MFunds application
"""
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Date, 
    DateTime, Boolean, Text, ForeignKey, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import config

Base = declarative_base()


class MutualFundScheme(Base):
    """Mutual Fund Scheme master table"""
    __tablename__ = "schemes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_code = Column(String(50), unique=True, nullable=False, index=True)
    amfi_code = Column(String(50), index=True)
    isin = Column(String(20), index=True)
    scheme_name = Column(String(500), nullable=False)
    amc_name = Column(String(200), nullable=False, index=True)
    scheme_type = Column(String(100))  # Equity, Debt, Hybrid, etc.
    category = Column(String(200))  # Large Cap, Mid Cap, etc.
    sub_category = Column(String(200))
    is_direct = Column(Boolean, default=False)
    launch_date = Column(Date)
    closure_date = Column(Date)
    is_active = Column(Boolean, default=True)
    nav = Column(Float)
    nav_date = Column(Date)
    aum = Column(Float)  # Assets Under Management in Crores
    expense_ratio = Column(Float)
    min_sip_amount = Column(Float)
    min_lumpsum_amount = Column(Float)
    
    # Performance metrics (denormalized for quick access)
    return_1y = Column(Float)
    return_3y = Column(Float)
    return_5y = Column(Float)
    sharpe_ratio = Column(Float)
    alpha = Column(Float)
    beta = Column(Float)
    volatility = Column(Float)  # Standard deviation
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    holdings = relationship("Holding", back_populates="scheme", cascade="all, delete-orphan")
    nav_history = relationship("NAVHistory", back_populates="scheme", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Scheme(code={self.scheme_code}, name={self.scheme_name})>"


class Holding(Base):
    """Portfolio holdings for each scheme"""
    __tablename__ = "holdings"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False, index=True)
    as_of_date = Column(Date, nullable=False, index=True)
    security_name = Column(String(500), nullable=False)
    isin = Column(String(20), index=True)
    security_type = Column(String(100))  # Equity, Debt, Cash, etc.
    sector = Column(String(200), index=True)
    industry = Column(String(200))
    quantity = Column(Float)
    market_value = Column(Float)  # In Crores
    weightage = Column(Float)  # Percentage
    rating = Column(String(50))  # For debt instruments
    maturity_date = Column(Date)  # For debt instruments
    coupon_rate = Column(Float)  # For debt instruments
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    scheme = relationship("MutualFundScheme", back_populates="holdings")
    
    # Indexes
    __table_args__ = (
        Index("idx_holding_scheme_date", "scheme_id", "as_of_date"),
        Index("idx_holding_security", "security_name", "as_of_date"),
    )
    
    def __repr__(self):
        return f"<Holding(scheme_id={self.scheme_id}, security={self.security_name}, weightage={self.weightage})>"


class NAVHistory(Base):
    """Historical NAV data"""
    __tablename__ = "nav_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    nav = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    scheme = relationship("MutualFundScheme", back_populates="nav_history")
    
    # Indexes
    __table_args__ = (
        Index("idx_nav_scheme_date", "scheme_id", "date"),
    )
    
    def __repr__(self):
        return f"<NAVHistory(scheme_id={self.scheme_id}, date={self.date}, nav={self.nav})>"


class SectorAllocation(Base):
    """Sector-wise allocation for schemes"""
    __tablename__ = "sector_allocations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False, index=True)
    as_of_date = Column(Date, nullable=False, index=True)
    sector = Column(String(200), nullable=False)
    allocation_percentage = Column(Float, nullable=False)
    market_value = Column(Float)  # In Crores
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index("idx_sector_scheme_date", "scheme_id", "as_of_date"),
    )
    
    def __repr__(self):
        return f"<SectorAllocation(scheme_id={self.scheme_id}, sector={self.sector}, allocation={self.allocation_percentage})>"


class UserPortfolio(Base):
    """User's portfolio (for local tracking)"""
    __tablename__ = "user_portfolios"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_name = Column(String(200), default="My Portfolio")
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False)
    units = Column(Float, nullable=False)
    average_nav = Column(Float)
    invested_amount = Column(Float)
    purchase_date = Column(Date)
    is_sip = Column(Boolean, default=False)
    sip_amount = Column(Float)
    sip_day = Column(Integer)  # Day of month
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<UserPortfolio(scheme_id={self.scheme_id}, units={self.units})>"


class FundPerformanceMetrics(Base):
    """Advanced performance metrics for funds"""
    __tablename__ = "fund_performance_metrics"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False, index=True)
    as_of_date = Column(Date, nullable=False, index=True)
    
    # Returns
    return_1m = Column(Float)
    return_3m = Column(Float)
    return_6m = Column(Float)
    return_1y = Column(Float)
    return_3y = Column(Float)
    return_5y = Column(Float)
    return_since_inception = Column(Float)
    
    # Risk-adjusted metrics
    sharpe_ratio_1y = Column(Float)  # Risk-adjusted return
    sharpe_ratio_3y = Column(Float)
    alpha_1y = Column(Float)  # Excess return vs benchmark
    alpha_3y = Column(Float)
    beta_1y = Column(Float)  # Market sensitivity
    beta_3y = Column(Float)
    standard_deviation_1y = Column(Float)  # Volatility
    standard_deviation_3y = Column(Float)
    
    # Comparison metrics
    benchmark_return_1y = Column(Float)
    benchmark_return_3y = Column(Float)
    category_avg_return_1y = Column(Float)
    category_avg_return_3y = Column(Float)
    
    # Rankings
    rank_in_category = Column(Integer)
    percentile_in_category = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index("idx_perf_scheme_date", "scheme_id", "as_of_date"),
    )
    
    def __repr__(self):
        return f"<FundPerformanceMetrics(scheme_id={self.scheme_id}, date={self.as_of_date})>"


class EconomicIndicators(Base):
    """Economic indicators and market data"""
    __tablename__ = "economic_indicators"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    indicator_date = Column(Date, nullable=False, index=True, unique=True)
    
    # India-specific indicators
    repo_rate = Column(Float)  # RBI repo rate
    inflation_rate = Column(Float)  # CPI inflation
    gdp_growth_rate = Column(Float)  # GDP growth (quarterly)
    iip_index = Column(Float)  # Index of Industrial Production
    fiscal_deficit = Column(Float)  # As % of GDP
    
    # Market indicators
    nifty_50 = Column(Float)  # Nifty 50 index
    sensex = Column(Float)  # BSE Sensex
    vix_india = Column(Float)  # India VIX (volatility)
    pe_ratio_nifty = Column(Float)  # Nifty PE ratio
    pb_ratio_nifty = Column(Float)  # Nifty PB ratio
    
    # Currency and commodities
    usd_inr = Column(Float)  # Dollar-Rupee exchange rate
    crude_oil_price = Column(Float)  # Brent crude USD/barrel
    gold_price_inr = Column(Float)  # Gold per 10g in INR
    
    # Global indicators
    us_fed_rate = Column(Float)  # US Federal Reserve rate
    us_10y_yield = Column(Float)  # US 10-year treasury yield
    
    # Market sentiment
    fii_net_investment = Column(Float)  # FII net investment (monthly)
    dii_net_investment = Column(Float)  # DII net investment (monthly)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<EconomicIndicators(date={self.indicator_date}, repo={self.repo_rate})>"


class DataFetchLog(Base):
    """Track data fetching operations"""
    __tablename__ = "data_fetch_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    fetch_type = Column(String(100), nullable=False)  # schemes, holdings, nav, etc.
    source = Column(String(100))  # AMFI, mfdata.in, etc.
    status = Column(String(50))  # success, failed, partial
    records_fetched = Column(Integer, default=0)
    error_message = Column(Text)
    fetch_date = Column(DateTime, default=datetime.utcnow, index=True)
    duration_seconds = Column(Float)
    
    def __repr__(self):
        return f"<DataFetchLog(type={self.fetch_type}, status={self.status}, date={self.fetch_date})>"


# Database initialization
def get_engine():
    """Create and return database engine"""
    engine = create_engine(
        f"sqlite:///{config.DB_PATH}",
        connect_args={"timeout": config.DB_CONNECTION_TIMEOUT},
        echo=config.DEBUG_MODE
    )
    return engine


def get_session():
    """Create and return database session"""
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    return Session()


def init_database():
    """Initialize database tables"""
    engine = get_engine()
    Base.metadata.create_all(engine)
    print(f"✅ Database initialized at: {config.DB_PATH}")
    return engine


def reset_database():
    """Drop all tables and recreate"""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    print(f"✅ Database reset complete at: {config.DB_PATH}")
    return engine
