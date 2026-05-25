"""
Azure-based Overlap Engine
Analyzes portfolio overlap using Azure AI Search holdings data
"""
import os
from typing import List, Dict, Set
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import pandas as pd
from loguru import logger

load_dotenv(".env.azure")


class AzureOverlapEngine:
    """Analyzes overlap between mutual funds using Azure Search"""
    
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
    
    def get_fund_holdings(self, scheme_code: str) -> Set[str]:
        """Get all ISINs held by a fund"""
        try:
            response = self.holdings_client.search(
                search_text="*",
                filter=f"scheme_code eq '{scheme_code}'",
                select="isin",
                top=1000
            )
            
            isins = {h['isin'] for h in response if h.get('isin')}
            return isins
        
        except Exception as e:
            logger.error(f"Error fetching holdings for {scheme_code}: {e}")
            return set()
    
    def get_fund_holdings_with_weights(self, scheme_code: str) -> Dict[str, float]:
        """Get holdings with their portfolio weights"""
        try:
            response = self.holdings_client.search(
                search_text="*",
                filter=f"scheme_code eq '{scheme_code}'",
                select="isin,security_name,weight_pct,sector",
                top=1000
            )
            
            holdings = {}
            for h in response:
                if h.get('isin'):
                    holdings[h['isin']] = {
                        'name': h.get('security_name'),
                        'weight': h.get('weight_pct', 0),
                        'sector': h.get('sector')
                    }
            
            return holdings
        
        except Exception as e:
            logger.error(f"Error fetching holdings for {scheme_code}: {e}")
            return {}
    
    def calculate_overlap(self, scheme_code1: str, scheme_code2: str) -> Dict:
        """
        Calculate overlap between two schemes
        
        Returns:
            Dict with overlap percentage, common holdings, etc.
        """
        try:
            # Get holdings for both funds
            holdings1 = self.get_fund_holdings_with_weights(scheme_code1)
            holdings2 = self.get_fund_holdings_with_weights(scheme_code2)
            
            if not holdings1 or not holdings2:
                return {
                    'overlap_percentage': 0,
                    'common_count': 0,
                    'common_holdings': [],
                    'error': 'No holdings data available for one or both funds'
                }
            
            # Find common ISINs
            isins1 = set(holdings1.keys())
            isins2 = set(holdings2.keys())
            common_isins = isins1 & isins2
            
            # Calculate weighted overlap
            total_common_weight_fund1 = sum(holdings1[isin]['weight'] for isin in common_isins)
            total_common_weight_fund2 = sum(holdings2[isin]['weight'] for isin in common_isins)
            
            # Average overlap percentage
            overlap_percentage = (total_common_weight_fund1 + total_common_weight_fund2) / 2
            
            # Build common holdings list
            common_holdings = []
            for isin in common_isins:
                h1 = holdings1[isin]
                h2 = holdings2[isin]
                
                common_holdings.append({
                    'isin': isin,
                    'security_name': h1['name'],
                    'sector': h1['sector'],
                    'weight_fund1': h1['weight'],
                    'weight_fund2': h2['weight'],
                    'combined_weight': (h1['weight'] + h2['weight']) / 2
                })
            
            # Sort by combined weight
            common_holdings.sort(key=lambda x: x['combined_weight'], reverse=True)
            
            return {
                'overlap_percentage': round(overlap_percentage, 2),
                'common_count': len(common_isins),
                'fund1_holdings_count': len(holdings1),
                'fund2_holdings_count': len(holdings2),
                'fund1_overlap_weight': round(total_common_weight_fund1, 2),
                'fund2_overlap_weight': round(total_common_weight_fund2, 2),
                'common_holdings': common_holdings,
                'unique_to_fund1': len(isins1 - isins2),
                'unique_to_fund2': len(isins2 - isins1)
            }
        
        except Exception as e:
            logger.error(f"Error calculating overlap: {e}")
            return {
                'overlap_percentage': 0,
                'common_count': 0,
                'common_holdings': [],
                'error': str(e)
            }
    
    def calculate_multi_fund_overlap(self, scheme_codes: List[str], scheme_names: List[str] = None) -> pd.DataFrame:
        """
        Calculate overlap matrix for multiple funds
        
        Args:
            scheme_codes: List of scheme codes
            scheme_names: Optional list of display names
        
        Returns:
            DataFrame with pairwise overlap percentages
        """
        try:
            n = len(scheme_codes)
            
            if scheme_names is None or len(scheme_names) != n:
                scheme_names = scheme_codes
            
            # Create empty matrix
            overlap_matrix = pd.DataFrame(
                index=scheme_names,
                columns=scheme_names,
                dtype=float
            )
            
            # Calculate pairwise overlaps
            for i in range(n):
                for j in range(n):
                    if i == j:
                        overlap_matrix.iloc[i, j] = 100.0
                    elif i < j:
                        result = self.calculate_overlap(scheme_codes[i], scheme_codes[j])
                        overlap = result.get('overlap_percentage', 0)
                        overlap_matrix.iloc[i, j] = overlap
                        overlap_matrix.iloc[j, i] = overlap
            
            return overlap_matrix
        
        except Exception as e:
            logger.error(f"Error calculating multi-fund overlap: {e}")
            return pd.DataFrame()
    
    def analyze_portfolio_overlap(self, scheme_codes: List[str]) -> Dict:
        """
        Analyze overall overlap in a portfolio
        
        Args:
            scheme_codes: List of scheme codes in portfolio
        
        Returns:
            Dict with portfolio overlap statistics
        """
        try:
            if len(scheme_codes) < 2:
                return {'error': 'Need at least 2 schemes to analyze overlap'}
            
            # Get overlap matrix
            overlap_matrix = self.calculate_multi_fund_overlap(scheme_codes)
            
            if overlap_matrix.empty:
                return {'error': 'Could not calculate overlap matrix'}
            
            # Calculate statistics
            import numpy as np
            
            # Get upper triangle (excluding diagonal)
            mask = np.triu(np.ones_like(overlap_matrix, dtype=bool), k=1)
            overlap_values = overlap_matrix.where(mask).stack().values
            
            avg_overlap = float(np.mean(overlap_values))
            max_overlap = float(np.max(overlap_values))
            min_overlap = float(np.min(overlap_values))
            
            # Find highest overlap pair
            max_idx = np.unravel_index(
                np.argmax(overlap_matrix.where(mask).values, axis=None),
                overlap_matrix.shape
            )
            
            highest_overlap_pair = {
                'fund1': overlap_matrix.index[max_idx[0]],
                'fund2': overlap_matrix.columns[max_idx[1]],
                'overlap': max_overlap
            }
            
            # Find lowest overlap pair
            min_idx = np.unravel_index(
                np.argmin(overlap_matrix.where(mask).values, axis=None),
                overlap_matrix.shape
            )
            
            lowest_overlap_pair = {
                'fund1': overlap_matrix.index[min_idx[0]],
                'fund2': overlap_matrix.columns[min_idx[1]],
                'overlap': min_overlap
            }
            
            # Diversification score (100 - average overlap)
            diversification_score = 100 - avg_overlap
            
            return {
                'average_overlap': round(avg_overlap, 2),
                'max_overlap': round(max_overlap, 2),
                'min_overlap': round(min_overlap, 2),
                'diversification_score': round(diversification_score, 2),
                'highest_overlap_pair': highest_overlap_pair,
                'lowest_overlap_pair': lowest_overlap_pair,
                'overlap_matrix': overlap_matrix
            }
        
        except Exception as e:
            logger.error(f"Error analyzing portfolio overlap: {e}")
            return {'error': str(e)}
