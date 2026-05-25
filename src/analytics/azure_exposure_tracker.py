"""
Azure Stock Exposure Tracker
Find hidden stock exposure across your portfolio using Azure Search
"""
from typing import List, Dict, Optional
import pandas as pd
from loguru import logger
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import os
from dotenv import load_dotenv

# Load Azure configuration
load_dotenv('.env.azure')


class AzureExposureTracker:
    """Track stock-level exposure across portfolio using Azure AI Search"""
    
    def __init__(self):
        """Initialize Azure Search client for holdings"""
        endpoint = os.getenv('AZURE_SEARCH_ENDPOINT')
        key = os.getenv('AZURE_SEARCH_KEY')
        
        if not endpoint or not key:
            raise ValueError("Azure Search credentials not found in .env.azure")
        
        self.search_client = SearchClient(
            endpoint=endpoint,
            index_name="mfunds-holdings-detailed",
            credential=AzureKeyCredential(key)
        )
        
        logger.info("AzureExposureTracker initialized with mfunds-holdings-detailed index")
    
    def get_fund_holdings(self, scheme_code: str) -> pd.DataFrame:
        """
        Get all holdings for a fund with details
        
        Returns:
            DataFrame with columns: security_name, isin, weight_pct, sector, market_value
        """
        try:
            # Search for holdings of this fund
            results = self.search_client.search(
                search_text="",
                filter=f"scheme_code eq '{scheme_code}'",
                select="security_name,isin,weight_pct,sector,market_value",
                top=1000
            )
            
            holdings = []
            for doc in results:
                holdings.append({
                    'security_name': doc.get('security_name', 'Unknown'),
                    'isin': doc.get('isin', ''),
                    'weight_pct': doc.get('weight_pct', 0.0),
                    'sector': doc.get('sector', 'Unknown'),
                    'market_value': doc.get('market_value', 0.0)
                })
            
            return pd.DataFrame(holdings)
        
        except Exception as e:
            logger.error(f"Error fetching holdings for {scheme_code}: {e}")
            return pd.DataFrame()
    
    def get_total_stock_exposure(
        self,
        scheme_codes: List[str],
        min_exposure: float = 0.5
    ) -> pd.DataFrame:
        """
        Calculate total exposure to each stock across multiple funds
        
        Args:
            scheme_codes: List of scheme codes
            min_exposure: Minimum exposure percentage to include
        
        Returns:
            DataFrame with columns: stock, total_exposure, num_funds, avg_exposure_per_fund, 
                                   sector, funds_holding (list)
        """
        try:
            stock_exposure = {}  # stock -> total exposure
            stock_details = {}   # stock -> {sector, isin, funds: [{code, weight}]}
            
            for scheme_code in scheme_codes:
                holdings_df = self.get_fund_holdings(scheme_code)
                
                if holdings_df.empty:
                    logger.warning(f"No holdings found for scheme {scheme_code}")
                    continue
                
                for _, holding in holdings_df.iterrows():
                    stock = holding['security_name']
                    weight = holding['weight_pct']
                    sector = holding['sector']
                    isin = holding['isin']
                    
                    if stock not in stock_exposure:
                        stock_exposure[stock] = 0.0
                        stock_details[stock] = {
                            'sector': sector,
                            'isin': isin,
                            'funds': []
                        }
                    
                    stock_exposure[stock] += weight
                    stock_details[stock]['funds'].append({
                        'scheme_code': scheme_code,
                        'weight': weight
                    })
            
            # Build result dataframe
            data = []
            for stock, total_exposure in stock_exposure.items():
                if total_exposure >= min_exposure:
                    details = stock_details[stock]
                    num_funds = len(details['funds'])
                    
                    data.append({
                        'stock': stock,
                        'total_exposure': round(total_exposure, 2),
                        'num_funds': num_funds,
                        'avg_exposure_per_fund': round(total_exposure / num_funds, 2),
                        'sector': details['sector'],
                        'isin': details['isin'],
                        'funds_holding': ', '.join([f['scheme_code'] for f in details['funds']])
                    })
            
            df = pd.DataFrame(data)
            
            if not df.empty:
                df = df.sort_values('total_exposure', ascending=False)
            
            logger.info(f"Calculated exposure for {len(df)} stocks across {len(scheme_codes)} funds")
            return df
        
        except Exception as e:
            logger.error(f"Error calculating total stock exposure: {e}")
            return pd.DataFrame()
    
    def identify_overexposed_stocks(
        self,
        scheme_codes: List[str],
        threshold: float = 10.0
    ) -> Dict:
        """
        Identify stocks with excessive combined exposure
        
        Args:
            scheme_codes: List of scheme codes
            threshold: Exposure threshold to flag as overexposed
        
        Returns:
            Dict with overexposed_stocks (list), risk_level, max_exposure, recommendations
        """
        try:
            exposure_df = self.get_total_stock_exposure(scheme_codes)
            
            if exposure_df.empty:
                return {
                    'overexposed_stocks': [],
                    'risk_level': 'Unknown',
                    'max_exposure': 0.0,
                    'recommendation': 'No holdings data available'
                }
            
            # Find overexposed stocks
            overexposed = exposure_df[
                exposure_df['total_exposure'] > threshold
            ].to_dict('records')
            
            # Calculate risk level
            max_exposure = exposure_df['total_exposure'].max()
            
            if max_exposure > 20:
                risk_level = 'High'
                recommendation = f"⚠️ Critical: Top stock has {max_exposure:.1f}% exposure. Consider rebalancing to reduce concentration risk."
            elif max_exposure > 15:
                risk_level = 'Medium'
                recommendation = f"⚠️ Moderate risk: Top stock has {max_exposure:.1f}% exposure. Monitor concentration levels."
            else:
                risk_level = 'Low'
                recommendation = f"✅ Good diversification: Max stock exposure is {max_exposure:.1f}%."
            
            return {
                'overexposed_stocks': overexposed,
                'risk_level': risk_level,
                'max_exposure': round(max_exposure, 2),
                'num_overexposed': len(overexposed),
                'recommendation': recommendation
            }
        
        except Exception as e:
            logger.error(f"Error identifying overexposed stocks: {e}")
            return {
                'overexposed_stocks': [],
                'risk_level': 'Error',
                'max_exposure': 0.0,
                'recommendation': f'Error: {str(e)}'
            }
    
    def get_stock_fund_breakdown(
        self,
        stock_name: str,
        scheme_codes: List[str]
    ) -> pd.DataFrame:
        """
        Get breakdown of which funds hold a specific stock
        
        Args:
            stock_name: Name of the stock to analyze
            scheme_codes: List of scheme codes to check
        
        Returns:
            DataFrame with fund details and their holdings of this stock
        """
        try:
            breakdown = []
            
            for scheme_code in scheme_codes:
                holdings_df = self.get_fund_holdings(scheme_code)
                
                if holdings_df.empty:
                    continue
                
                # Check if this fund holds the stock
                stock_holding = holdings_df[
                    holdings_df['security_name'] == stock_name
                ]
                
                if not stock_holding.empty:
                    breakdown.append({
                        'scheme_code': scheme_code,
                        'weight_pct': stock_holding.iloc[0]['weight_pct'],
                        'sector': stock_holding.iloc[0]['sector'],
                        'market_value': stock_holding.iloc[0]['market_value']
                    })
            
            df = pd.DataFrame(breakdown)
            
            if not df.empty:
                df = df.sort_values('weight_pct', ascending=False)
            
            return df
        
        except Exception as e:
            logger.error(f"Error getting stock fund breakdown: {e}")
            return pd.DataFrame()
    
    def calculate_concentration_metrics(
        self,
        scheme_codes: List[str]
    ) -> Dict:
        """
        Calculate various concentration metrics for the portfolio
        
        Returns:
            Dict with metrics like top_10_exposure, herfindahl_index, effective_stocks
        """
        try:
            exposure_df = self.get_total_stock_exposure(scheme_codes, min_exposure=0.0)
            
            if exposure_df.empty:
                return {
                    'top_10_exposure': 0.0,
                    'top_20_exposure': 0.0,
                    'unique_stocks': 0,
                    'effective_stocks': 0,
                    'herfindahl_index': 0.0
                }
            
            # Sort by exposure
            sorted_df = exposure_df.sort_values('total_exposure', ascending=False)
            
            # Calculate metrics
            top_10_exposure = sorted_df.head(10)['total_exposure'].sum()
            top_20_exposure = sorted_df.head(20)['total_exposure'].sum()
            unique_stocks = len(exposure_df)
            
            # Herfindahl Index (concentration measure)
            # Sum of squared market shares
            herfindahl = (exposure_df['total_exposure'] ** 2).sum() / 100
            
            # Effective number of stocks
            effective_stocks = int(100 / herfindahl) if herfindahl > 0 else unique_stocks
            
            return {
                'top_10_exposure': round(top_10_exposure, 2),
                'top_20_exposure': round(top_20_exposure, 2),
                'unique_stocks': unique_stocks,
                'effective_stocks': effective_stocks,
                'herfindahl_index': round(herfindahl, 2)
            }
        
        except Exception as e:
            logger.error(f"Error calculating concentration metrics: {e}")
            return {
                'top_10_exposure': 0.0,
                'top_20_exposure': 0.0,
                'unique_stocks': 0,
                'effective_stocks': 0,
                'herfindahl_index': 0.0
            }
