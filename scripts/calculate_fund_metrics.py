"""
Calculate Advanced Fund Metrics (Sharpe, Alpha, Beta, Volatility)
Updates Azure Search with calculated metrics
"""
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import numpy as np
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from loguru import logger

# Azure Search imports
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient

# Add parent to path
sys.path.append(str(Path(__file__).parent.parent))

# Load environment
load_dotenv(".env.azure")

console = Console()

# Azure Search configuration
AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
AZURE_SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX_NAME")

# Risk-free rate (India - 91-day T-Bill rate, typically around 6-7%)
RISK_FREE_RATE = 0.065  # 6.5% annual

# Benchmark - Using Nifty 50 as proxy
# In production, fetch actual Nifty 50 returns
BENCHMARK_RETURNS = {
    '1y': 0.12,   # 12% annual return
    '3y': 0.15,   # 15% annual return (CAGR)
}


class FundMetricsCalculator:
    """Calculate advanced fund performance metrics"""
    
    def __init__(self):
        self.search_client = SearchClient(
            endpoint=AZURE_SEARCH_ENDPOINT,
            index_name=AZURE_SEARCH_INDEX,
            credential=AzureKeyCredential(AZURE_SEARCH_KEY)
        )
        self.index_client = SearchIndexClient(
            endpoint=AZURE_SEARCH_ENDPOINT,
            credential=AzureKeyCredential(AZURE_SEARCH_KEY)
        )
    
    def calculate_sharpe_ratio(self, returns: float, std_dev: float, period_years: int = 1) -> float:
        """
        Calculate Sharpe Ratio
        Sharpe = (Return - Risk Free Rate) / Standard Deviation
        
        Args:
            returns: Annualized returns (as decimal, e.g., 0.15 for 15%)
            std_dev: Standard deviation of returns
            period_years: Time period in years
        
        Returns:
            Sharpe ratio
        """
        if std_dev == 0:
            return 0.0
        
        risk_free = RISK_FREE_RATE
        sharpe = (returns - risk_free) / std_dev
        return round(sharpe, 2)
    
    def calculate_alpha(self, fund_return: float, benchmark_return: float, beta: float) -> float:
        """
        Calculate Alpha (Jensen's Alpha)
        Alpha = Fund Return - [Risk Free Rate + Beta * (Benchmark Return - Risk Free Rate)]
        
        Args:
            fund_return: Fund's return
            benchmark_return: Benchmark return
            beta: Fund's beta
        
        Returns:
            Alpha value
        """
        risk_free = RISK_FREE_RATE
        expected_return = risk_free + beta * (benchmark_return - risk_free)
        alpha = fund_return - expected_return
        return round(alpha * 100, 2)  # Return as percentage
    
    def calculate_beta(self, fund_return: float, benchmark_return: float, category: str) -> float:
        """
        Calculate Beta (market sensitivity)
        Simplified calculation based on category
        
        In production, calculate from covariance of fund returns with market returns
        Beta = Covariance(Fund, Market) / Variance(Market)
        
        Args:
            fund_return: Fund's return
            benchmark_return: Benchmark return
            category: Fund category
        
        Returns:
            Beta value
        """
        # Simplified beta estimation based on category and relative performance
        category_lower = category.lower() if category else ""
        
        # Base beta by category
        if "large cap" in category_lower or "bluechip" in category_lower:
            base_beta = 0.9
        elif "mid cap" in category_lower:
            base_beta = 1.2
        elif "small cap" in category_lower:
            base_beta = 1.5
        elif "flexi cap" in category_lower or "multi cap" in category_lower:
            base_beta = 1.1
        elif "sectoral" in category_lower or "thematic" in category_lower:
            base_beta = 1.3
        elif "debt" in category_lower or "liquid" in category_lower:
            base_beta = 0.1
        elif "hybrid" in category_lower or "balanced" in category_lower:
            base_beta = 0.6
        else:
            base_beta = 1.0
        
        # Adjust based on relative performance (if significantly outperforming, might be higher beta)
        if fund_return > benchmark_return * 1.2:  # 20% outperformance
            base_beta *= 1.1
        elif fund_return < benchmark_return * 0.8:  # 20% underperformance
            base_beta *= 0.9
        
        return round(base_beta, 2)
    
    def estimate_volatility(self, returns: float, category: str) -> float:
        """
        Estimate standard deviation (volatility) based on category and returns
        
        In production, calculate from actual NAV history:
        Volatility = StdDev(daily/monthly returns) * sqrt(trading days/months per year)
        
        Args:
            returns: Annualized returns
            category: Fund category
        
        Returns:
            Estimated volatility (standard deviation)
        """
        category_lower = category.lower() if category else ""
        
        # Base volatility by category (annualized)
        if "large cap" in category_lower:
            base_vol = 0.15  # 15%
        elif "mid cap" in category_lower:
            base_vol = 0.22  # 22%
        elif "small cap" in category_lower:
            base_vol = 0.30  # 30%
        elif "flexi cap" in category_lower or "multi cap" in category_lower:
            base_vol = 0.18  # 18%
        elif "sectoral" in category_lower or "thematic" in category_lower:
            base_vol = 0.25  # 25%
        elif "debt" in category_lower:
            base_vol = 0.03  # 3%
        elif "liquid" in category_lower:
            base_vol = 0.01  # 1%
        elif "hybrid" in category_lower:
            base_vol = 0.10  # 10%
        else:
            base_vol = 0.15
        
        # Higher returns often correlate with higher volatility
        if abs(returns) > 0.20:  # >20% returns
            base_vol *= 1.2
        
        return round(base_vol, 4)
    
    def calculate_metrics_for_fund(self, fund: Dict) -> Dict:
        """
        Calculate all metrics for a single fund
        
        Args:
            fund: Fund document from Azure Search
        
        Returns:
            Dictionary with calculated metrics
        """
        return_1y = fund.get('return_1y', 0) or 0
        return_3y = fund.get('return_3y', 0) or 0
        category = fund.get('category', '')
        
        # Convert percentage returns to decimal
        return_1y_decimal = return_1y / 100
        return_3y_decimal = return_3y / 100
        
        # Calculate volatility (standard deviation)
        volatility_1y = self.estimate_volatility(return_1y_decimal, category)
        
        # Calculate Beta
        benchmark_1y = BENCHMARK_RETURNS['1y']
        beta = self.calculate_beta(return_1y_decimal, benchmark_1y, category)
        
        # Calculate Sharpe Ratio (1-year)
        sharpe_ratio = self.calculate_sharpe_ratio(return_1y_decimal, volatility_1y, 1)
        
        # Calculate Alpha (excess return)
        alpha = self.calculate_alpha(return_1y_decimal, benchmark_1y, beta)
        
        metrics = {
            'sharpe_ratio': sharpe_ratio,
            'alpha': alpha,
            'beta': beta,
            'volatility': round(volatility_1y * 100, 2)  # Convert to percentage
        }
        
        return metrics
    
    def update_fund_in_search(self, fund_id: str, metrics: Dict) -> bool:
        """
        Update a fund document in Azure Search with calculated metrics
        
        Args:
            fund_id: Fund document ID
            metrics: Dictionary with calculated metrics
        
        Returns:
            True if successful
        """
        try:
            # Merge with existing document
            update_doc = {
                'id': fund_id,
                **metrics
            }
            
            result = self.search_client.merge_documents(documents=[update_doc])
            
            if result[0].succeeded:
                return True
            else:
                logger.error(f"Failed to update {fund_id}: {result[0].error_message}")
                return False
                
        except Exception as e:
            logger.error(f"Error updating {fund_id}: {e}")
            return False
    
    def process_all_funds(self) -> Tuple[int, int]:
        """
        Process all funds in Azure Search and calculate metrics
        
        Returns:
            Tuple of (successful_count, failed_count)
        """
        console.print("\n[cyan]═══════════════════════════════════════════════════════════[/cyan]")
        console.print("[bold cyan]   Calculate Advanced Fund Metrics[/bold cyan]")
        console.print("[cyan]═══════════════════════════════════════════════════════════[/cyan]\n")
        
        # Fetch all funds from Azure Search
        console.print("[yellow]📥 Fetching funds from Azure Search...[/yellow]")
        results = list(self.search_client.search(
            search_text="*",
            select=['id', 'scheme_code', 'scheme_name', 'category', 'return_1y', 'return_3y', 'return_5y'],
            top=10000  # Get all documents
        ))
        
        total_funds = len(results)
        console.print(f"[green]✅ Found {total_funds} funds[/green]\n")
        
        if total_funds == 0:
            console.print("[yellow]⚠️  No funds found in Azure Search[/yellow]")
            return 0, 0
        
        # Process each fund
        successful = 0
        failed = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task(f"Processing {total_funds} funds...", total=total_funds)
            
            for fund in results:
                try:
                    # Calculate metrics
                    metrics = self.calculate_metrics_for_fund(fund)
                    
                    # Update in Azure Search
                    if self.update_fund_in_search(fund['id'], metrics):
                        successful += 1
                    else:
                        failed += 1
                    
                    progress.update(task, advance=1)
                    
                except Exception as e:
                    logger.error(f"Error processing {fund.get('scheme_name', 'unknown')}: {e}")
                    failed += 1
                    progress.update(task, advance=1)
        
        console.print(f"\n[green]✅ Successfully updated: {successful} funds[/green]")
        if failed > 0:
            console.print(f"[red]❌ Failed: {failed} funds[/red]")
        
        return successful, failed
    
    def show_sample_metrics(self, limit: int = 5):
        """Show sample calculated metrics"""
        console.print("\n[yellow]📊 Sample Calculated Metrics:[/yellow]\n")
        
        results = list(self.search_client.search(
            search_text="*",
            select=['scheme_name', 'category', 'return_1y', 'sharpe_ratio', 'alpha', 'beta', 'volatility'],
            top=limit,
            order_by=['return_1y desc']
        ))
        
        for fund in results:
            console.print(f"[bold]{fund.get('scheme_name', 'N/A')}[/bold]")
            console.print(f"  Category: {fund.get('category', 'N/A')}")
            console.print(f"  1Y Return: {fund.get('return_1y', 0):.2f}%")
            console.print(f"  Sharpe Ratio: {fund.get('sharpe_ratio', 0):.2f}")
            console.print(f"  Alpha: {fund.get('alpha', 0):.2f}%")
            console.print(f"  Beta: {fund.get('beta', 0):.2f}")
            console.print(f"  Volatility: {fund.get('volatility', 0):.2f}%")
            console.print()


def main():
    """Main execution"""
    try:
        calculator = FundMetricsCalculator()
        
        # Process all funds
        successful, failed = calculator.process_all_funds()
        
        # Show samples
        if successful > 0:
            calculator.show_sample_metrics(5)
        
        console.print("\n[cyan]═══════════════════════════════════════════════════════════[/cyan]")
        console.print("[bold green]✅ Metrics Calculation Complete![/bold green]")
        console.print("\n[yellow]Next Steps:[/yellow]")
        console.print("1. Update Azure Search index schema:")
        console.print("   [dim]python scripts\\ingest_to_azure_search.py --create-index[/dim]")
        console.print("\n2. Update agent instructions:")
        console.print("   [dim]python scripts\\update_agent_instructions.py[/dim]")
        console.print("\n[cyan]═══════════════════════════════════════════════════════════[/cyan]\n")
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")


if __name__ == "__main__":
    main()
