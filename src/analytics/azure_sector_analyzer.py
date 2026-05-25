"""
Azure-based Sector Analyzer
Analyzes sector exposure using Azure AI Search holdings data
"""
import os
from typing import List, Dict
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import pandas as pd
from loguru import logger

load_dotenv(".env.azure")


class AzureSectorAnalyzer:
    """Analyze sector concentration using Azure Search holdings"""
    
    def __init__(self):
        """Initialize Azure Search client for holdings"""
        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        api_key = os.getenv("AZURE_SEARCH_KEY")
        
        if not endpoint or not api_key:
            raise ValueError("Missing Azure Search credentials in .env.azure")
        
        self.holdings_client = SearchClient(
            endpoint=endpoint,
            index_name="mfunds-holdings-detailed",
            credential=AzureKeyCredential(api_key)
        )
    
    def get_fund_sector_allocation(self, scheme_code: str) -> pd.DataFrame:
        """Get sector allocation for a single fund"""
        try:
            response = self.holdings_client.search(
                search_text="*",
                filter=f"scheme_code eq '{scheme_code}'",
                select="sector,weight_pct",
                top=1000
            )
            
            # Aggregate by sector
            sector_data = {}
            for holding in response:
                sector = holding.get('sector', 'Other')
                weight = holding.get('weight_pct', 0)
                sector_data[sector] = sector_data.get(sector, 0) + weight
            
            if not sector_data:
                return pd.DataFrame()
            
            df = pd.DataFrame([
                {'sector': sector, 'allocation': allocation}
                for sector, allocation in sector_data.items()
            ])
            
            df = df.sort_values('allocation', ascending=False)
            return df
        
        except Exception as e:
            logger.error(f"Error getting sector allocation for {scheme_code}: {e}")
            return pd.DataFrame()
    
    def get_portfolio_sector_exposure(self, scheme_codes: List[str]) -> pd.DataFrame:
        """Get combined sector exposure across multiple funds"""
        try:
            all_sectors = {}
            
            for scheme_code in scheme_codes:
                response = self.holdings_client.search(
                    search_text="*",
                    filter=f"scheme_code eq '{scheme_code}'",
                    select="sector,weight_pct",
                    top=1000
                )
                
                for holding in response:
                    sector = holding.get('sector', 'Other')
                    weight = holding.get('weight_pct', 0)
                    all_sectors[sector] = all_sectors.get(sector, 0) + weight
            
            if not all_sectors:
                return pd.DataFrame()
            
            # Normalize to percentage (average across funds)
            num_funds = len(scheme_codes)
            all_sectors = {k: v / num_funds for k, v in all_sectors.items()}
            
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
        scheme_codes: List[str],
        threshold: float = 25.0
    ) -> Dict:
        """Identify sectors with excessive concentration"""
        try:
            exposure_df = self.get_portfolio_sector_exposure(scheme_codes)
            
            if exposure_df.empty:
                return {
                    'concentrated_sectors': [],
                    'risk_level': 'Unknown',
                    'recommendation': 'No sector data available'
                }
            
            # Find concentrated sectors
            concentrated = exposure_df[exposure_df['exposure_percentage'] > threshold]
            
            # Determine risk level
            max_exposure = exposure_df['exposure_percentage'].max()
            top_3_exposure = exposure_df.head(3)['exposure_percentage'].sum()
            
            if max_exposure > 40 or top_3_exposure > 70:
                risk_level = 'High'
                recommendation = 'Consider reducing exposure to over-concentrated sectors'
            elif max_exposure > 25 or top_3_exposure > 50:
                risk_level = 'Medium'
                recommendation = 'Monitor sector concentration and consider rebalancing'
            else:
                risk_level = 'Low'
                recommendation = 'Portfolio is well diversified across sectors'
            
            return {
                'concentrated_sectors': concentrated.to_dict('records'),
                'risk_level': risk_level,
                'max_exposure': max_exposure,
                'top_3_exposure': top_3_exposure,
                'recommendation': recommendation,
                'sector_count': len(exposure_df)
            }
        
        except Exception as e:
            logger.error(f"Error identifying concentration risk: {e}")
            return {
                'concentrated_sectors': [],
                'risk_level': 'Unknown',
                'recommendation': f'Error: {str(e)}'
            }
    
    def get_sector_details(self, scheme_codes: List[str]) -> Dict[str, List[Dict]]:
        """Get detailed holdings for each sector"""
        try:
            sector_holdings = {}
            
            for scheme_code in scheme_codes:
                response = self.holdings_client.search(
                    search_text="*",
                    filter=f"scheme_code eq '{scheme_code}'",
                    select="security_name,sector,weight_pct,isin",
                    top=1000
                )
                
                for holding in response:
                    sector = holding.get('sector', 'Other')
                    if sector not in sector_holdings:
                        sector_holdings[sector] = []
                    
                    sector_holdings[sector].append({
                        'security': holding.get('security_name'),
                        'weight': holding.get('weight_pct', 0),
                        'isin': holding.get('isin')
                    })
            
            # Aggregate and sort holdings within each sector
            for sector in sector_holdings:
                # Combine duplicate securities
                security_weights = {}
                for holding in sector_holdings[sector]:
                    security = holding['security']
                    if security in security_weights:
                        security_weights[security]['weight'] += holding['weight']
                    else:
                        security_weights[security] = holding
                
                # Convert back to list and sort
                sector_holdings[sector] = sorted(
                    security_weights.values(),
                    key=lambda x: x['weight'],
                    reverse=True
                )
            
            return sector_holdings
        
        except Exception as e:
            logger.error(f"Error getting sector details: {e}")
            return {}
    
    def compare_sector_allocations(self, scheme_codes: List[str]) -> pd.DataFrame:
        """Compare sector allocations across multiple funds"""
        try:
            all_allocations = {}
            
            for scheme_code in scheme_codes:
                allocation_df = self.get_fund_sector_allocation(scheme_code)
                if not allocation_df.empty:
                    all_allocations[scheme_code] = dict(
                        zip(allocation_df['sector'], allocation_df['allocation'])
                    )
            
            if not all_allocations:
                return pd.DataFrame()
            
            # Create comparison DataFrame
            df = pd.DataFrame(all_allocations).fillna(0)
            
            # Add average column
            df['Average'] = df.mean(axis=1)
            
            # Sort by average
            df = df.sort_values('Average', ascending=False)
            
            return df
        
        except Exception as e:
            logger.error(f"Error comparing sector allocations: {e}")
            return pd.DataFrame()
