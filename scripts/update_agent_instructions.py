"""
Update Foundry Agent with Enhanced Instructions
Includes economic analysis and advanced metrics
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

# Add parent to path
sys.path.append(str(Path(__file__).parent.parent))

# Load environment
load_dotenv(".env.azure")

from src.llm.enhanced_prompts import get_agent_instructions_with_economic_data, ENHANCED_SYSTEM_INSTRUCTIONS
from src.data_ingestion.economic_data_fetcher import EconomicDataFetcher

console = Console()


def update_agent_instructions():
    """
    Update the agent with enhanced instructions including economic context
    """
    console.print("\n[cyan]═══════════════════════════════════════════════════════════[/cyan]")
    console.print("[bold cyan]   MFunds AI - Enhanced Agent Configuration[/bold cyan]")
    console.print("[cyan]═══════════════════════════════════════════════════════════[/cyan]\n")
    
    # Step 1: Fetch latest economic data
    console.print("[yellow]📊 Step 1: Fetching Latest Economic Data...[/yellow]")
    fetcher = EconomicDataFetcher()
    fetcher.update_economic_data()
    economic_context = fetcher.get_economic_context()
    
    console.print("[green]✅ Economic data updated[/green]\n")
    console.print(Panel(economic_context, title="Current Economic Context", border_style="green"))
    
    # Step 2: Generate enhanced instructions
    console.print("\n[yellow]📝 Step 2: Generating Enhanced Agent Instructions...[/yellow]")
    full_instructions = get_agent_instructions_with_economic_data(economic_context)
    
    console.print("[green]✅ Instructions generated[/green]")
    console.print(f"[dim]   Length: {len(full_instructions)} characters[/dim]\n")
    
    # Step 3: Show what will be updated
    console.print("[yellow]📋 Step 3: Agent Configuration Summary[/yellow]\n")
    
    config_summary = """
### Enhanced Agent Features:

✓ **Macroeconomic Analysis**
  - Interest rates and monetary policy impact
  - Inflation considerations
  - Market volatility (VIX) analysis
  - Currency and commodity factors

✓ **Advanced Fund Metrics**
  - Sharpe Ratio (risk-adjusted returns)
  - Alpha (excess returns vs benchmark)
  - Beta (market sensitivity)
  - Volatility (standard deviation)

✓ **Dynamic Allocation**
  - Risk-based portfolio construction
  - Economic cycle adjustments
  - Sector rotation strategies
  - Current market condition adaptations

✓ **Comprehensive Analysis**
  - Multi-layer analytical framework
  - Data-driven recommendations
  - Specific risk assessments
  - Clear reasoning for all suggestions
    """
    
    console.print(Markdown(config_summary))
    
    # Step 4: Save instructions to file
    console.print("\n[yellow]💾 Step 4: Saving Configuration...[/yellow]")
    
    config_file = Path(__file__).parent.parent / "agent_instructions.txt"
    with open(config_file, "w", encoding="utf-8") as f:
        f.write(full_instructions)
    
    console.print(f"[green]✅ Saved to: {config_file}[/green]\n")
    
    # Step 5: Instructions for deployment
    console.print("[yellow]🚀 Step 5: Next Steps[/yellow]\n")
    
    next_steps = """
### To Deploy the Enhanced Agent:

**Option A: Update Existing Agent (Recommended)**
```python
# Using Azure AI Foundry Portal
1. Go to https://ai.azure.com
2. Navigate to your project
3. Find your agent (mfunds-advisor-agent)
4. Click "Edit"
5. Replace instructions with content from agent_instructions.txt
6. Save and deploy
```

**Option B: Create New Agent**
```powershell
# Update database schema first
python scripts/init_database.py

# Update economic data
python -c "from src.data_ingestion.economic_data_fetcher import EconomicDataFetcher; EconomicDataFetcher().update_economic_data()"

# Update Azure Search index (if using search)
python scripts/ingest_to_azure_search.py --create-index

# Then create agent with enhanced instructions via portal
```

**Option C: Programmatic Update (Advanced)**
Use Azure AI Projects SDK to update agent instructions programmatically.
    """
    
    console.print(Markdown(next_steps))
    
    # Step 6: Show investment recommendations context
    console.print("\n[yellow]💡 Step 6: Current Investment Strategy Context[/yellow]\n")
    
    recs = fetcher.get_investment_recommendations_context()
    if recs.get('status') != 'unavailable':
        strategy_info = f"""
### Current Market-Based Strategy:

**Interest Rate Environment:** {recs['rate_environment'].upper()}
**Inflation Status:** {recs['inflation_status'].upper()}
**Market Volatility:** {recs['market_volatility'].upper()}
**Market Valuation:** {recs['market_valuation'].upper()}

**Recommended Equity Allocation:**
- Conservative: {recs['equity_allocation']['conservative']}%
- Moderate: {recs['equity_allocation']['moderate']}%
- Aggressive: {recs['equity_allocation']['aggressive']}%

**Sector Preferences:**
- Defensive (FMCG, Pharma): {'✓ Recommended' if recs['sector_preference']['defensive'] else '○ Neutral'}
- Cyclical (Banks, Auto): {'✓ Recommended' if recs['sector_preference']['cyclical'] else '○ Neutral'}
- Growth (IT, Tech): {'✓ Recommended' if recs['sector_preference']['growth'] else '○ Neutral'}

**Fund Type Preferences:**
- Debt Funds: {'✓ Favorable' if recs['fund_type_preference']['debt_funds'] else '○ Neutral'}
- Equity Funds: {'✓ Favorable' if recs['fund_type_preference']['equity_funds'] else '○ Neutral'}
- Gold Funds: {'✓ Favorable' if recs['fund_type_preference']['gold_funds'] else '○ Neutral'}
- International Funds: {'✓ Favorable' if recs['fund_type_preference']['international_funds'] else '○ Neutral'}
        """
        console.print(Panel(Markdown(strategy_info), title="Investment Strategy", border_style="blue"))
    
    console.print("\n[bold green]✅ Enhanced Agent Configuration Complete![/bold green]")
    console.print("[dim]Agent instructions have been enhanced with economic analysis and advanced metrics.[/dim]\n")
    
    console.print("[cyan]═══════════════════════════════════════════════════════════[/cyan]\n")
    
    return full_instructions


if __name__ == "__main__":
    try:
        instructions = update_agent_instructions()
        
        # Ask if user wants to see full instructions
        console.print("\n[yellow]Would you like to see the full agent instructions?[/yellow]")
        response = input("Show full instructions? (y/n): ").strip().lower()
        
        if response == 'y':
            console.print("\n" + "="*70)
            console.print(instructions)
            console.print("="*70 + "\n")
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
