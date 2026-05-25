"""
Generate Sample Holdings from Existing Funds
Creates realistic holdings data for overlap analyzer testing
"""
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict
import uuid

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "mf-holdings"))

from src.search_client import AzureSearchClient
from azure.ai_search_indexer import HoldingsSearchIndexer
from parsers.normalizer import HoldingsNormalizer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

console = Console()

# Sample top Indian stocks by sector
SAMPLE_SECURITIES = {
    'Information Technology': [
        {'name': 'Tata Consultancy Services Ltd', 'isin': 'INE467B01029'},
        {'name': 'Infosys Ltd', 'isin': 'INE009A01021'},
        {'name': 'HCL Technologies Ltd', 'isin': 'INE860A01027'},
        {'name': 'Wipro Ltd', 'isin': 'INE075A01022'},
        {'name': 'Tech Mahindra Ltd', 'isin': 'INE669C01036'},
    ],
    'Financial Services': [
        {'name': 'HDFC Bank Ltd', 'isin': 'INE040A01034'},
        {'name': 'ICICI Bank Ltd', 'isin': 'INE090A01021'},
        {'name': 'Kotak Mahindra Bank Ltd', 'isin': 'INE237A01028'},
        {'name': 'Axis Bank Ltd', 'isin': 'INE238A01034'},
        {'name': 'State Bank of India', 'isin': 'INE062A01020'},
    ],
    'Energy': [
        {'name': 'Reliance Industries Ltd', 'isin': 'INE002A01018'},
        {'name': 'ONGC Ltd', 'isin': 'INE213A01029'},
        {'name': 'Power Grid Corporation', 'isin': 'INE752E01010'},
    ],
    'Pharmaceuticals': [
        {'name': 'Sun Pharmaceutical Industries Ltd', 'isin': 'INE044A01036'},
        {'name': 'Dr Reddys Laboratories Ltd', 'isin': 'INE089A01023'},
        {'name': 'Cipla Ltd', 'isin': 'INE059A01026'},
    ],
    'Consumer Goods': [
        {'name': 'Hindustan Unilever Ltd', 'isin': 'INE030A01027'},
        {'name': 'ITC Ltd', 'isin': 'INE154A01025'},
        {'name': 'Nestle India Ltd', 'isin': 'INE239A01016'},
    ],
    'Automobiles': [
        {'name': 'Maruti Suzuki India Ltd', 'isin': 'INE585B01010'},
        {'name': 'Tata Motors Ltd', 'isin': 'INE155A01022'},
        {'name': 'Mahindra & Mahindra Ltd', 'isin': 'INE101A01026'},
    ],
}


def generate_holdings_for_fund(fund: Dict, num_holdings: int = 25) -> List[Dict]:
    """Generate realistic holdings for a fund"""
    import random
    
    holdings = []
    category = fund.get('category', '').lower()
    
    # Determine sector allocation based on category
    if 'large cap' in category or 'multi cap' in category:
        # Diversified across sectors
        sectors = list(SAMPLE_SECURITIES.keys())
    elif 'technology' in category or 'it' in category.lower():
        sectors = ['Information Technology', 'Financial Services']
    elif 'banking' in category or 'financial' in category:
        sectors = ['Financial Services', 'Energy']
    elif 'pharma' in category or 'healthcare' in category:
        sectors = ['Pharmaceuticals', 'Consumer Goods']
    else:
        # Default diversification
        sectors = random.sample(list(SAMPLE_SECURITIES.keys()), 3)
    
    # Generate holdings
    total_weight = 100.0
    
    for i in range(num_holdings):
        # Pick random sector
        sector = random.choice(sectors)
        securities = SAMPLE_SECURITIES[sector]
        security = random.choice(securities)
        
        # Generate weight (decreasing for each position)
        if i == 0:
            weight = random.uniform(8, 12)  # Top holding 8-12%
        elif i < 5:
            weight = random.uniform(4, 8)   # Top 5: 4-8%
        elif i < 10:
            weight = random.uniform(2, 4)   # Top 10: 2-4%
        else:
            weight = random.uniform(0.5, 2)  # Others: 0.5-2%
        
        weight = min(weight, total_weight)
        total_weight -= weight
        
        holding = {
            'amc': fund.get('amc_name', 'Unknown AMC'),
            'amc_code': fund.get('amc_name', 'UNK')[:6].upper().replace(' ', ''),
            'scheme_name': fund.get('scheme_name'),
            'scheme_code': fund.get('scheme_code'),
            'report_date': '2026-05-01',
            'security_name': security['name'],
            'isin': security['isin'],
            'sector': sector,
            'asset_type': 'Equity',
            'quantity': None,
            'market_value': None,
            'weight_pct': round(weight, 2)
        }
        
        holdings.append(holding)
        
        if total_weight <= 0:
            break
    
    return holdings


def main():
    """Generate and index sample holdings"""
    console.print("\n[cyan]═══════════════════════════════════════════[/cyan]")
    console.print("[cyan]   Generate Sample Holdings Data[/cyan]")
    console.print("[cyan]═══════════════════════════════════════════[/cyan]\n")
    
    # Initialize clients
    console.print("🔍 Connecting to Azure Search...")
    search_client = AzureSearchClient()
    
    # Get equity funds from existing index
    console.print("📥 Fetching equity funds from Azure Search...")
    response = search_client.client.search(
        search_text="*",
        filter="category ne null",
        select="scheme_code,scheme_name,amc_name,category",
        top=500  # Generate holdings for 500 funds
    )
    
    funds = list(response)
    console.print(f"✅ Found {len(funds)} funds\n")
    
    # Generate holdings
    console.print("🎲 Generating sample holdings...")
    all_holdings = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console
    ) as progress:
        task = progress.add_task(f"Processing {len(funds)} funds...", total=len(funds))
        
        for fund in funds:
            # Generate 15-30 holdings per fund
            import random
            num_holdings = random.randint(15, 30)
            holdings = generate_holdings_for_fund(fund, num_holdings)
            all_holdings.extend(holdings)
            progress.update(task, advance=1)
    
    console.print(f"✅ Generated {len(all_holdings):,} total holdings\n")
    
    # Normalize
    console.print("🔧 Normalizing data...")
    normalizer = HoldingsNormalizer()
    normalized_holdings = normalizer.normalize(all_holdings)
    
    stats = normalizer.get_summary_stats(normalized_holdings)
    console.print(f"   Quality Score: {stats['avg_quality_score']:.2f}")
    console.print(f"   With ISIN: {stats['with_isin_pct']}%")
    console.print(f"   Asset Types: {stats['asset_types']}\n")
    
    # Create index
    console.print("📋 Creating holdings search index...")
    indexer = HoldingsSearchIndexer()
    indexer.create_index(delete_existing=True)
    
    # Index holdings
    console.print("☁️  Indexing to Azure Search...")
    index_results = indexer.index_holdings(normalized_holdings, batch_size=1000)
    
    console.print(f"\n[green]✅ Success: {index_results['success']:,} holdings indexed[/green]")
    if index_results['failed'] > 0:
        console.print(f"[yellow]⚠️  Failed: {index_results['failed']} holdings[/yellow]")
    
    # Verify
    stats = indexer.get_index_stats()
    console.print(f"\n[cyan]📊 Index Stats:[/cyan]")
    console.print(f"   Total documents: {stats.get('total_documents', 0):,}\n")
    
    console.print("[green]🎉 Sample holdings data ready for overlap analyzer![/green]\n")


if __name__ == "__main__":
    main()
