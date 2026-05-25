"""
Generate Sample Holdings - Standalone Script
Creates realistic holdings data directly in Azure Search
"""
import os
import sys
import random
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv(".env.azure")

from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchFieldDataType
)
from azure.core.credentials import AzureKeyCredential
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


def create_holdings_index(index_client):
    """Create holdings index in Azure Search"""
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="amc", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="amc_code", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="scheme_name", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SimpleField(name="scheme_code", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="report_date", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SearchableField(name="security_name", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SimpleField(name="isin", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="sector", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="asset_type", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="quantity", type=SearchFieldDataType.Double, filterable=True, sortable=True),
        SimpleField(name="market_value", type=SearchFieldDataType.Double, filterable=True, sortable=True),
        SimpleField(name="weight_pct", type=SearchFieldDataType.Double, filterable=True, sortable=True),
        SimpleField(name="data_quality_score", type=SearchFieldDataType.Double, filterable=True, sortable=True),
        SimpleField(name="created_at", type=SearchFieldDataType.String, filterable=True, sortable=True)
    ]
    
    index = SearchIndex(name="mfunds-holdings-detailed", fields=fields)
    
    try:
        index_client.delete_index("mfunds-holdings-detailed")
        console.print("🗑️  Deleted existing index")
    except:
        pass
    
    index_client.create_index(index)
    console.print("✅ Created holdings index")


def generate_holdings_for_fund(fund, num_holdings=25):
    """Generate realistic holdings for a fund"""
    holdings = []
    category = fund.get('category', '').lower() if fund.get('category') else ''
    
    # Determine sector allocation
    if 'large cap' in category or 'multi cap' in category:
        sectors = list(SAMPLE_SECURITIES.keys())
    elif 'technology' in category or 'it' in category:
        sectors = ['Information Technology', 'Financial Services']
    elif 'banking' in category or 'financial' in category:
        sectors = ['Financial Services', 'Energy']
    elif 'pharma' in category or 'healthcare' in category:
        sectors = ['Pharmaceuticals', 'Consumer Goods']
    else:
        sectors = random.sample(list(SAMPLE_SECURITIES.keys()), min(3, len(SAMPLE_SECURITIES)))
    
    total_weight = 100.0
    
    for i in range(num_holdings):
        sector = random.choice(sectors)
        securities = SAMPLE_SECURITIES[sector]
        security = random.choice(securities)
        
        # Generate weight
        if i == 0:
            weight = random.uniform(8, 12)
        elif i < 5:
            weight = random.uniform(4, 8)
        elif i < 10:
            weight = random.uniform(2, 4)
        else:
            weight = random.uniform(0.5, 2)
        
        weight = min(weight, total_weight)
        total_weight -= weight
        
        amc_code = fund.get('amc', 'UNK')[:6].upper().replace(' ', '')
        holding_id = f"{amc_code}_{fund.get('scheme_code', 'NA')}_{security['isin']}_{i}"
        
        holding = {
            'id': holding_id,
            'amc': fund.get('amc', 'Unknown AMC'),
            'amc_code': amc_code,
            'scheme_name': fund.get('scheme_name'),
            'scheme_code': fund.get('scheme_code'),
            'report_date': '2026-05-01',
            'security_name': security['name'],
            'isin': security['isin'],
            'sector': sector,
            'asset_type': 'Equity',
            'quantity': None,
            'market_value': None,
            'weight_pct': round(weight, 2),
            'data_quality_score': 0.8,
            'created_at': datetime.now().isoformat()
        }
        
        holdings.append(holding)
        
        if total_weight <= 0:
            break
    
    return holdings


def main():
    console.print("\n[cyan]═══════════════════════════════════════════[/cyan]")
    console.print("[cyan]   Generate Sample Holdings Data[/cyan]")
    console.print("[cyan]═══════════════════════════════════════════[/cyan]\n")
    
    # Get credentials
    endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
    api_key = os.getenv("AZURE_SEARCH_KEY")
    
    if not endpoint or not api_key:
        console.print("[red]❌ Missing Azure Search credentials in .env.azure[/red]\n")
        return 1
    
    credential = AzureKeyCredential(api_key)
    
    # Create holdings index
    console.print("📋 Creating holdings search index...")
    index_client = SearchIndexClient(endpoint=endpoint, credential=credential)
    create_holdings_index(index_client)
    
    # Get funds from existing index
    console.print("\n📥 Fetching funds from Azure Search...")
    funds_client = SearchClient(
        endpoint=endpoint,
        index_name="mfunds-holdings",
        credential=credential
    )
    
    response = funds_client.search(
        search_text="*",
        filter="category ne null",
        select="scheme_code,scheme_name,amc,category",
        top=500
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
            num_holdings = random.randint(15, 30)
            holdings = generate_holdings_for_fund(fund, num_holdings)
            all_holdings.extend(holdings)
            progress.update(task, advance=1)
    
    console.print(f"✅ Generated {len(all_holdings):,} total holdings\n")
    
    # Index to Azure Search
    console.print("☁️  Indexing to Azure Search...")
    holdings_client = SearchClient(
        endpoint=endpoint,
        index_name="mfunds-holdings-detailed",
        credential=credential
    )
    
    # Upload in batches
    batch_size = 1000
    success_count = 0
    fail_count = 0
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console
    ) as progress:
        task = progress.add_task(f"Indexing {len(all_holdings):,} holdings...", total=len(all_holdings))
        
        for i in range(0, len(all_holdings), batch_size):
            batch = all_holdings[i:i + batch_size]
            try:
                results = holdings_client.upload_documents(documents=batch)
                success_count += sum(1 for r in results if r.succeeded)
                fail_count += sum(1 for r in results if not r.succeeded)
            except Exception as e:
                console.print(f"\n[red]Error indexing batch: {e}[/red]")
                fail_count += len(batch)
            
            progress.update(task, advance=len(batch))
    
    console.print(f"\n[green]✅ Success: {success_count:,} holdings indexed[/green]")
    if fail_count > 0:
        console.print(f"[yellow]⚠️  Failed: {fail_count} holdings[/yellow]")
    
    # Verify
    import time
    time.sleep(2)  # Wait for indexing
    
    result = holdings_client.search(search_text="*", include_total_count=True, top=0)
    total = result.get_count()
    
    console.print(f"\n[cyan]📊 Index Stats:[/cyan]")
    console.print(f"   Total documents: {total:,}\n")
    
    console.print("[green]🎉 Sample holdings data ready for overlap analyzer![/green]\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
