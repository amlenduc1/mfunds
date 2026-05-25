"""
Economic Data Fetcher
Fetches and stores economic indicators for better fund analysis
Uses publicly available APIs and data sources
"""
import requests
from datetime import datetime, timedelta
from typing import Dict, Optional
from loguru import logger
from sqlalchemy import desc

from ..database.models import EconomicIndicators, get_session


class EconomicDataFetcher:
    """Fetch economic indicators from various sources"""
    
    def __init__(self):
        self.session = get_session()
    
    def get_latest_indicators(self) -> Optional[Dict]:
        """Get the most recent economic indicators from database"""
        try:
            latest = self.session.query(EconomicIndicators).order_by(
                desc(EconomicIndicators.indicator_date)
            ).first()
            
            if latest:
                return {
                    'date': latest.indicator_date,
                    'repo_rate': latest.repo_rate,
                    'inflation_rate': latest.inflation_rate,
                    'gdp_growth_rate': latest.gdp_growth_rate,
                    'nifty_50': latest.nifty_50,
                    'sensex': latest.sensex,
                    'vix_india': latest.vix_india,
                    'pe_ratio_nifty': latest.pe_ratio_nifty,
                    'usd_inr': latest.usd_inr,
                    'crude_oil_price': latest.crude_oil_price,
                    'gold_price_inr': latest.gold_price_inr,
                    'us_fed_rate': latest.us_fed_rate
                }
            return None
        except Exception as e:
            logger.error(f"Error fetching latest indicators: {e}")
            return None
    
    def fetch_rbi_data(self) -> Dict:
        """
        Fetch RBI data (repo rate, inflation, etc.)
        Note: This is a placeholder. In production, you'd use RBI's official API
        or a financial data provider like Alpha Vantage, Yahoo Finance, etc.
        """
        # Default values (as of May 2026 - hypothetical)
        return {
            'repo_rate': 6.50,  # RBI Repo Rate
            'inflation_rate': 4.87,  # CPI Inflation
            'gdp_growth_rate': 7.2,  # GDP Growth
            'fiscal_deficit': 5.9  # As % of GDP
        }
    
    def fetch_market_data(self) -> Dict:
        """
        Fetch market indices data
        Uses Yahoo Finance or similar APIs
        """
        try:
            # Example: Fetch Nifty 50 from Yahoo Finance
            # In production, use yfinance library: yf.Ticker("^NSEI")
            
            # For now, return sample data
            return {
                'nifty_50': 22500.50,
                'sensex': 74250.75,
                'vix_india': 12.5,
                'pe_ratio_nifty': 21.5,
                'pb_ratio_nifty': 3.8
            }
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            return {}
    
    def fetch_currency_commodities(self) -> Dict:
        """Fetch currency and commodity prices"""
        try:
            # In production, use APIs like:
            # - Forex: exchangerate-api.com, fixer.io
            # - Commodities: commodities-api.com, Quandl
            
            return {
                'usd_inr': 83.15,
                'crude_oil_price': 78.50,  # Brent USD/barrel
                'gold_price_inr': 62500.00  # Per 10g
            }
        except Exception as e:
            logger.error(f"Error fetching currency/commodities: {e}")
            return {}
    
    def fetch_global_indicators(self) -> Dict:
        """Fetch global economic indicators"""
        return {
            'us_fed_rate': 5.25,  # US Federal Reserve rate
            'us_10y_yield': 4.35  # US 10-year treasury yield
        }
    
    def fetch_fii_dii_data(self) -> Dict:
        """Fetch FII/DII investment data"""
        # In production, scrape from NSE or use financial data APIs
        return {
            'fii_net_investment': -2500.0,  # Crores (monthly)
            'dii_net_investment': 8750.0  # Crores (monthly)
        }
    
    def update_economic_data(self) -> bool:
        """Fetch and store latest economic data"""
        try:
            logger.info("Fetching economic indicators...")
            
            # Fetch from various sources
            rbi_data = self.fetch_rbi_data()
            market_data = self.fetch_market_data()
            currency_data = self.fetch_currency_commodities()
            global_data = self.fetch_global_indicators()
            fii_dii_data = self.fetch_fii_dii_data()
            
            # Combine all data
            indicator_data = {
                'indicator_date': datetime.now().date(),
                **rbi_data,
                **market_data,
                **currency_data,
                **global_data,
                **fii_dii_data
            }
            
            # Check if data for today already exists
            existing = self.session.query(EconomicIndicators).filter(
                EconomicIndicators.indicator_date == indicator_data['indicator_date']
            ).first()
            
            if existing:
                # Update existing record
                for key, value in indicator_data.items():
                    if key != 'indicator_date':
                        setattr(existing, key, value)
                logger.info("Updated existing economic indicators")
            else:
                # Create new record
                indicator = EconomicIndicators(**indicator_data)
                self.session.add(indicator)
                logger.info("Added new economic indicators")
            
            self.session.commit()
            logger.success("✅ Economic data updated successfully")
            return True
            
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error updating economic data: {e}")
            return False
        finally:
            self.session.close()
    
    def get_economic_context(self) -> str:
        """
        Get economic context as formatted string for AI agent
        """
        indicators = self.get_latest_indicators()
        
        if not indicators:
            return "Economic data unavailable."
        
        context = f"""
📊 CURRENT ECONOMIC ENVIRONMENT (as of {indicators['date']})

🏦 Monetary Policy:
- RBI Repo Rate: {indicators.get('repo_rate', 'N/A')}%
- Inflation (CPI): {indicators.get('inflation_rate', 'N/A')}%
- US Fed Rate: {indicators.get('us_fed_rate', 'N/A')}%

📈 Market Conditions:
- Nifty 50: {indicators.get('nifty_50', 'N/A'):,.2f}
- India VIX (Volatility): {indicators.get('vix_india', 'N/A')}
- Nifty PE Ratio: {indicators.get('pe_ratio_nifty', 'N/A')}x

💱 Currency & Commodities:
- USD/INR: ₹{indicators.get('usd_inr', 'N/A')}
- Crude Oil: ${indicators.get('crude_oil_price', 'N/A')}/barrel
- Gold: ₹{indicators.get('gold_price_inr', 'N/A'):,.0f}/10g

📊 Economic Growth:
- GDP Growth: {indicators.get('gdp_growth_rate', 'N/A')}%

💡 Investment Implications:
- {'High' if indicators.get('repo_rate', 0) > 6.5 else 'Moderate' if indicators.get('repo_rate', 0) > 6.0 else 'Low'} interest rate environment
- {'High' if indicators.get('vix_india', 0) > 20 else 'Moderate' if indicators.get('vix_india', 0) > 15 else 'Low'} market volatility
- {'Expensive' if indicators.get('pe_ratio_nifty', 0) > 22 else 'Fair' if indicators.get('pe_ratio_nifty', 0) > 18 else 'Attractive'} market valuations
"""
        return context
    
    def get_investment_recommendations_context(self) -> Dict:
        """
        Provide investment strategy recommendations based on economic conditions
        """
        indicators = self.get_latest_indicators()
        
        if not indicators:
            return {'status': 'unavailable'}
        
        repo_rate = indicators.get('repo_rate', 6.5)
        inflation = indicators.get('inflation_rate', 5.0)
        vix = indicators.get('vix_india', 15.0)
        pe_ratio = indicators.get('pe_ratio_nifty', 20.0)
        
        recommendations = {
            'rate_environment': 'high' if repo_rate > 6.5 else 'moderate' if repo_rate > 6.0 else 'low',
            'inflation_status': 'high' if inflation > 6.0 else 'moderate' if inflation > 4.0 else 'low',
            'market_volatility': 'high' if vix > 20 else 'moderate' if vix > 15 else 'low',
            'market_valuation': 'expensive' if pe_ratio > 22 else 'fair' if pe_ratio > 18 else 'attractive',
            
            'equity_allocation': {
                'conservative': 20 if repo_rate > 7.0 else 30,
                'moderate': 50 if pe_ratio > 22 else 60,
                'aggressive': 70 if vix > 20 else 80
            },
            
            'sector_preference': {
                'defensive': vix > 20 or inflation > 6.0,  # FMCG, Pharma, Utilities
                'cyclical': vix < 15 and pe_ratio < 20,  # Banks, Auto, Real Estate
                'growth': repo_rate < 6.0 and inflation < 5.0  # IT, Tech, Consumer Discretionary
            },
            
            'fund_type_preference': {
                'debt_funds': repo_rate > 6.5,  # Good for debt funds
                'equity_funds': pe_ratio < 20 and vix < 15,  # Good entry point
                'gold_funds': inflation > 6.0 or indicators.get('usd_inr', 83) > 85,  # Inflation hedge
                'international_funds': indicators.get('usd_inr', 83) < 82  # Favorable for foreign investment
            }
        }
        
        return recommendations


# Utility function
def get_economic_summary() -> str:
    """Quick function to get economic summary"""
    fetcher = EconomicDataFetcher()
    return fetcher.get_economic_context()


if __name__ == "__main__":
    from rich.console import Console
    console = Console()
    
    console.print("\n[cyan]Fetching Economic Data...[/cyan]\n")
    
    fetcher = EconomicDataFetcher()
    success = fetcher.update_economic_data()
    
    if success:
        console.print("\n[green]Economic Context:[/green]")
        console.print(fetcher.get_economic_context())
        
        console.print("\n[yellow]Investment Recommendations:[/yellow]")
        recs = fetcher.get_investment_recommendations_context()
        console.print(recs)
