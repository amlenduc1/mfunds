"""
Analytics Service
Performs all analytics calculations (overlap, SIP planning, sector analysis, etc.)
"""
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
from loguru import logger

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.analytics.overlap_engine import OverlapEngine
from src.analytics.sip_allocator import SIPAllocator
from src.analytics.sector_analyzer import SectorAnalyzer
from src.analytics.exposure_tracker import ExposureTracker
from src.analytics.accumulation import AccumulationTracker


class AnalyticsService:
    """
    Analytics service that performs all calculations
    Uses existing analytics modules but fetches data from Yahoo Finance
    """
    
    def __init__(self, yahoo_service):
        """
        Initialize analytics service
        
        Args:
            yahoo_service: YahooFinanceService instance
        """
        self.yahoo_service = yahoo_service
        
        # Initialize analytics engines
        self.overlap_engine = OverlapEngine()
        self.sip_allocator = SIPAllocator()
        self.sector_analyzer = SectorAnalyzer()
        self.exposure_tracker = ExposureTracker()
        self.accumulation_tracker = AccumulationTracker()
        
        logger.info("✅ Analytics service initialized")
    
    async def calculate_overlap(
        self,
        scheme_code_1: str,
        scheme_code_2: str
    ) -> Dict[str, Any]:
        """
        Calculate portfolio overlap between two funds
        
        Args:
            scheme_code_1: First fund scheme code
            scheme_code_2: Second fund scheme code
            
        Returns:
            Dictionary with overlap analysis results
        """
        try:
            logger.info(f"Calculating overlap: {scheme_code_1} vs {scheme_code_2}")
            
            # Fetch holdings for both funds from Yahoo Finance
            holdings_1 = await self.yahoo_service.get_holdings(scheme_code_1)
            holdings_2 = await self.yahoo_service.get_holdings(scheme_code_2)
            
            if not holdings_1 or not holdings_2:
                return {
                    "error": "Unable to fetch holdings for one or both funds",
                    "overlap_percentage": 0,
                    "common_stocks": []
                }
            
            # Calculate overlap using existing engine
            # Convert holdings to format expected by overlap engine
            holdings_dict_1 = {h['stock_name']: h for h in holdings_1}
            holdings_dict_2 = {h['stock_name']: h for h in holdings_2}
            
            # Find common stocks
            common_stocks = set(holdings_dict_1.keys()) & set(holdings_dict_2.keys())
            
            # Calculate overlap percentage
            overlap_percentage = (len(common_stocks) / max(len(holdings_dict_1), len(holdings_dict_2))) * 100
            
            # Get detailed common stock info
            common_stocks_detail = []
            for stock in common_stocks:
                common_stocks_detail.append({
                    "stock_name": stock,
                    "fund1_weight": holdings_dict_1[stock].get('weight_percentage', 0),
                    "fund2_weight": holdings_dict_2[stock].get('weight_percentage', 0),
                    "avg_weight": (holdings_dict_1[stock].get('weight_percentage', 0) + 
                                 holdings_dict_2[stock].get('weight_percentage', 0)) / 2
                })
            
            # Sort by average weight
            common_stocks_detail.sort(key=lambda x: x['avg_weight'], reverse=True)
            
            result = {
                "scheme_code_1": scheme_code_1,
                "scheme_code_2": scheme_code_2,
                "overlap_percentage": round(overlap_percentage, 2),
                "common_stocks_count": len(common_stocks),
                "total_stocks_fund1": len(holdings_1),
                "total_stocks_fund2": len(holdings_2),
                "common_stocks": common_stocks_detail[:20],  # Top 20
                "analysis": self._generate_overlap_analysis(overlap_percentage)
            }
            
            logger.info(f"✅ Overlap calculated: {overlap_percentage:.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"Error calculating overlap: {e}")
            raise
    
    async def generate_sip_plan(
        self,
        monthly_amount: float,
        risk_profile: str,
        horizon_years: int
    ) -> Dict[str, Any]:
        """
        Generate SIP allocation plan
        
        Args:
            monthly_amount: Monthly SIP amount
            risk_profile: Risk profile (conservative, moderate, aggressive)
            horizon_years: Investment horizon in years
            
        Returns:
            SIP allocation plan
        """
        try:
            logger.info(f"Generating SIP plan: ₹{monthly_amount}, {risk_profile}, {horizon_years}Y")
            
            # Use existing SIP allocator
            result = self.sip_allocator.recommend_sip_allocation(
                monthly_amount=monthly_amount,
                risk_profile=risk_profile.lower(),
                investment_horizon_years=horizon_years
            )
            
            logger.info(f"✅ SIP plan generated with {len(result.get('allocations', []))} funds")
            return result
            
        except Exception as e:
            logger.error(f"Error generating SIP plan: {e}")
            raise
    
    async def analyze_sector_exposure(
        self,
        scheme_codes: List[str]
    ) -> Dict[str, Any]:
        """
        Analyze sector exposure across multiple funds
        
        Args:
            scheme_codes: List of scheme codes
            
        Returns:
            Sector exposure analysis
        """
        try:
            logger.info(f"Analyzing sector exposure for {len(scheme_codes)} funds")
            
            # Fetch sector allocation for all funds
            all_sectors = {}
            fund_details = []
            
            for code in scheme_codes:
                sectors = await self.yahoo_service.get_sector_allocation(code)
                if sectors:
                    all_sectors[code] = sectors
                    fund_info = await self.yahoo_service.get_fund_details(code)
                    if fund_info:
                        fund_details.append({
                            "scheme_code": code,
                            "scheme_name": fund_info.get('scheme_name', code)
                        })
            
            # Aggregate sector exposure
            combined_sectors = {}
            for code, sectors in all_sectors.items():
                for sector, weight in sectors.items():
                    if sector not in combined_sectors:
                        combined_sectors[sector] = 0
                    combined_sectors[sector] += weight
            
            # Calculate percentages
            total_weight = sum(combined_sectors.values())
            sector_percentages = {
                sector: round((weight / total_weight) * 100, 2)
                for sector, weight in combined_sectors.items()
            }
            
            # Sort by percentage
            sorted_sectors = sorted(
                sector_percentages.items(),
                key=lambda x: x[1],
                reverse=True
            )
            
            result = {
                "funds_analyzed": len(scheme_codes),
                "funds": fund_details,
                "sectors": dict(sorted_sectors),
                "top_sectors": sorted_sectors[:5],
                "diversification_score": self._calculate_diversification_score(sector_percentages)
            }
            
            logger.info(f"✅ Sector analysis complete: {len(sorted_sectors)} sectors")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing sectors: {e}")
            raise
    
    async def track_stock_exposure(
        self,
        scheme_codes: List[str]
    ) -> Dict[str, Any]:
        """
        Track total stock exposure across multiple funds
        
        Args:
            scheme_codes: List of scheme codes
            
        Returns:
            Stock exposure analysis
        """
        try:
            logger.info(f"Tracking stock exposure for {len(scheme_codes)} funds")
            
            # Fetch holdings for all funds
            all_holdings = {}
            fund_details = []
            
            for code in scheme_codes:
                holdings = await self.yahoo_service.get_holdings(code)
                if holdings:
                    all_holdings[code] = holdings
                    fund_info = await self.yahoo_service.get_fund_details(code)
                    if fund_info:
                        fund_details.append({
                            "scheme_code": code,
                            "scheme_name": fund_info.get('scheme_name', code)
                        })
            
            # Aggregate stock exposure
            stock_exposure = {}
            for code, holdings in all_holdings.items():
                for holding in holdings:
                    stock_name = holding.get('stock_name')
                    weight = holding.get('weight_percentage', 0)
                    
                    if stock_name not in stock_exposure:
                        stock_exposure[stock_name] = {
                            "total_weight": 0,
                            "funds": []
                        }
                    
                    stock_exposure[stock_name]["total_weight"] += weight
                    stock_exposure[stock_name]["funds"].append({
                        "scheme_code": code,
                        "weight": weight
                    })
            
            # Sort by total weight
            sorted_exposure = sorted(
                [
                    {
                        "stock_name": stock,
                        "total_weight": data["total_weight"],
                        "fund_count": len(data["funds"]),
                        "funds": data["funds"]
                    }
                    for stock, data in stock_exposure.items()
                ],
                key=lambda x: x["total_weight"],
                reverse=True
            )
            
            result = {
                "funds_analyzed": len(scheme_codes),
                "funds": fund_details,
                "total_unique_stocks": len(stock_exposure),
                "top_exposures": sorted_exposure[:20],  # Top 20
                "hidden_concentrations": [s for s in sorted_exposure if s["fund_count"] > 1][:10]
            }
            
            logger.info(f"✅ Stock exposure tracked: {len(stock_exposure)} unique stocks")
            return result
            
        except Exception as e:
            logger.error(f"Error tracking stock exposure: {e}")
            raise
    
    async def get_accumulation_trends(
        self,
        lookback_months: int = 3
    ) -> Dict[str, Any]:
        """
        Get accumulation/reduction trends
        
        Args:
            lookback_months: Number of months to look back
            
        Returns:
            Accumulation trends analysis
        """
        try:
            logger.info(f"Getting accumulation trends (lookback: {lookback_months} months)")
            
            # Use existing accumulation tracker
            accumulated = self.accumulation_tracker.get_top_accumulated_stocks(
                months=lookback_months
            )
            reduced = self.accumulation_tracker.get_top_reduced_stocks(
                months=lookback_months
            )
            
            result = {
                "lookback_months": lookback_months,
                "top_accumulated": accumulated,
                "top_reduced": reduced,
                "analysis": {
                    "accumulated_count": len(accumulated),
                    "reduced_count": len(reduced)
                }
            }
            
            logger.info("✅ Accumulation trends retrieved")
            return result
            
        except Exception as e:
            logger.error(f"Error getting accumulation trends: {e}")
            raise
    
    def _generate_overlap_analysis(self, overlap_percentage: float) -> str:
        """Generate human-readable overlap analysis"""
        if overlap_percentage < 20:
            return "Low overlap - Good diversification"
        elif overlap_percentage < 40:
            return "Moderate overlap - Some common holdings"
        elif overlap_percentage < 60:
            return "High overlap - Consider diversifying"
        else:
            return "Very high overlap - Redundant allocation"
    
    def _calculate_diversification_score(self, sector_percentages: Dict[str, float]) -> float:
        """Calculate diversification score based on sector distribution"""
        if not sector_percentages:
            return 0.0
        
        # Higher score = better diversification
        # Perfect diversification would have equal sector weights
        n_sectors = len(sector_percentages)
        ideal_weight = 100 / n_sectors
        
        # Calculate variance from ideal
        variance = sum((weight - ideal_weight) ** 2 for weight in sector_percentages.values())
        max_variance = (100 - ideal_weight) ** 2 * n_sectors
        
        # Convert to score (0-100)
        score = max(0, 100 - (variance / max_variance) * 100)
        
        return round(score, 2)
