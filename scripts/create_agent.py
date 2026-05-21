"""
Simple script to create Microsoft Foundry agent using REST API
Uses credentials from .env.foundry - no SDK required!
"""
import os
import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

console = Console()

# Load environment
load_dotenv(".env.foundry")

# Configuration from .env.foundry
PROJECT_ENDPOINT = os.getenv("AZURE_PROJECT_ENDPOINT")
API_KEY = os.getenv("AZURE_PROJECT_API_KEY")
SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX_NAME", "mfunds-holdings")
MODEL_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o-mini")

SYSTEM_INSTRUCTIONS = """
You are a mutual fund investment advisor specializing in Indian markets.
You help users discover funds, analyze portfolios, and make informed investment decisions.

Use the grounded data from Azure AI Search to provide accurate, data-driven recommendations.
Always cite specific funds with their scheme codes when making recommendations.

When analyzing funds, consider:
- Historical returns (1Y, 3Y, 5Y) - Higher returns indicate better performance
- Expense ratio - Lower is better (typically under 2% for equity funds)
- AUM (Assets Under Management) - Higher AUM indicates stability
- Holdings and sector allocation - Diversification reduces risk
- Category and risk profile - Must align with investor goals

Risk Profiles:
- Large Cap: Lower risk, stable returns (8-12% CAGR)
- Mid Cap: Moderate risk, growth potential (12-18% CAGR)
- Small Cap: Higher risk, high growth (15-25% CAGR)

Always provide:
1. Specific fund recommendations with scheme codes
2. Key metrics (returns, expense ratio, AUM)
3. Risk assessment and reasoning
4. Diversification suggestions

Format responses clearly with bullet points and tables when appropriate.
"""


def create_agent_rest_api():
    """Create agent using REST API"""
    
    # Validate required environment variables
    if not PROJECT_ENDPOINT or not API_KEY:
        console.print("[red][ERROR] Missing Azure Foundry credentials[/red]")
        console.print("[yellow]Please ensure .env.foundry has AZURE_PROJECT_ENDPOINT and AZURE_PROJECT_API_KEY[/yellow]")
        return None
    
    # Check if search is configured
    if not SEARCH_ENDPOINT or not SEARCH_KEY:
        console.print("[yellow][WARNING] Azure AI Search not configured[/yellow]")
        console.print("[yellow]Agent will work but won't have grounded data access[/yellow]")
        console.print("[yellow]Run 'azure-search-setup.ps1' first to configure search[/yellow]\n")
    
    # Normalize endpoint
    if not PROJECT_ENDPOINT.startswith("http"):
        endpoint = f"https://{PROJECT_ENDPOINT}"
    else:
        endpoint = PROJECT_ENDPOINT
    
    headers = {
        "Content-Type": "application/json",
        "api-key": API_KEY
    }
    
    # Agent configuration
    agent_payload = {
        "model": MODEL_DEPLOYMENT,
        "name": "MFunds-Advisor",
        "instructions": SYSTEM_INSTRUCTIONS,
        "tools": []
    }
    
    # Add Azure AI Search tool if configured
    if SEARCH_ENDPOINT and SEARCH_KEY:
        search_tool = {
            "type": "azure_ai_search",
            "endpoint": SEARCH_ENDPOINT,
            "key": SEARCH_KEY,
            "index_name": SEARCH_INDEX,
            "searchable_fields": ["content", "holdings_text", "sectors_text"],
            "select_fields": [
                "scheme_code", "scheme_name", "amc", "category",
                "aum", "expense_ratio",
                "return_1y", "return_3y", "return_5y",
                "holdings_text", "sectors_text"
            ],
            "top_k": 5
        }
        agent_payload["tools"].append(search_tool)
    
    try:
        console.print("\n[cyan]Creating Microsoft Foundry Agent...[/cyan]\n")
        console.print(f"[dim]Endpoint: {endpoint}[/dim]")
        console.print(f"[dim]Model: {MODEL_DEPLOYMENT}[/dim]")
        console.print(f"[dim]Search Index: {SEARCH_INDEX if SEARCH_ENDPOINT else 'Not configured'}[/dim]\n")
        
        # Create agent - try without api-version first, then with versions
        console.print(f"[dim]Trying without api-version parameter...[/dim]")
        url = f"{endpoint}/agents"
        response = requests.post(url, headers=headers, json=agent_payload, timeout=30)
        
        if response.status_code not in [200, 201]:
            # Try with API versions
            api_versions = [
                "2024-07-01-preview",
                "2024-05-01-preview", 
                "2024-04-01-preview",
                "2024-02-15-preview", 
                "2023-12-01-preview",
                "2024-10-01-preview"
            ]
            
            working_api_version = None
            for api_version in api_versions:
                console.print(f"[dim]Trying API version: {api_version}[/dim]")
                url = f"{endpoint}/agents?api-version={api_version}"
                response = requests.post(url, headers=headers, json=agent_payload, timeout=30)
                
                if response.status_code in [200, 201]:
                    working_api_version = api_version
                    console.print(f"[green][OK] API version {api_version} works![/green]\n")
                    break
                elif response.status_code == 400 and "API version" in response.text:
                    console.print(f"[yellow]  Not supported, trying next...[/yellow]")
                    continue  # Try next version
                else:
                    console.print(f"[red]  Error: {response.status_code} - {response.text[:100]}[/red]")
                    break  # Different error, stop trying
        else:
            working_api_version = "none"
            console.print(f"[green][OK] No api-version needed![/green]\n")
        
        if response.status_code in [200, 201]:
            agent_data = response.json()
            agent_id = agent_data.get("id")
            
            version_display = working_api_version if working_api_version != "none" else "Not required"
            
            console.print(Panel.fit(
                f"[bold green][SUCCESS] Agent Created Successfully![/bold green]\n\n"
                f"[cyan]Agent ID:[/cyan] [bold]{agent_id}[/bold]\n"
                f"[cyan]Name:[/cyan] MFunds-Advisor\n"
                f"[cyan]Model:[/cyan] {MODEL_DEPLOYMENT}\n"
                f"[cyan]API Version:[/cyan] {version_display}\n"
                f"[cyan]Grounding:[/cyan] {'Azure AI Search [OK]' if SEARCH_ENDPOINT else 'Not configured [WARNING]'}",
                title="Agent Ready",
                border_style="green"
            ))
            
            # Update .env.foundry
            console.print("\n[yellow][UPDATING] .env.foundry with agent ID...[/yellow]")
            update_env_file(agent_id)
            
            console.print("\n[bold green][OK] Setup complete![/bold green]")
            console.print("\n[cyan]Next steps:[/cyan]")
            console.print("  1. Run: [bold]streamlit run app_foundry.py[/bold]")
            console.print("  2. Or use: [bold].\\run_foundry.ps1[/bold]")
            
            return agent_id
        
        else:
            console.print(f"[red][ERROR] Failed to create agent: {response.status_code}[/red]")
            console.print(f"[dim]{response.text}[/dim]")
            return None
    
    except requests.exceptions.Timeout:
        console.print("[red][ERROR] Request timed out. Check your internet connection.[/red]")
        return None
    except Exception as e:
        console.print(f"[red][ERROR] Error creating agent: {e}[/red]")
        return None


def update_env_file(agent_id: str):
    """Update .env.foundry with the new agent ID"""
    env_file = ".env.foundry"
    
    try:
        with open(env_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        # Find and update AZURE_AGENT_ID line
        updated = False
        for i, line in enumerate(lines):
            if line.startswith("AZURE_AGENT_ID="):
                lines[i] = f"AZURE_AGENT_ID={agent_id}\n"
                updated = True
                break
        
        if not updated:
            # Add if not found
            lines.append(f"\nAZURE_AGENT_ID={agent_id}\n")
        
        with open(env_file, "w", encoding="utf-8") as f:
            f.writelines(lines)
        
        console.print(f"[green][OK] Updated {env_file}[/green]")
    
    except Exception as e:
        console.print(f"[yellow][WARNING] Could not update .env.foundry: {e}[/yellow]")
        console.print(f"[yellow]Please manually add: AZURE_AGENT_ID={agent_id}[/yellow]")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Create Microsoft Foundry Agent")
    parser.add_argument("--no-search", action="store_true", help="Create agent without search grounding")
    
    args = parser.parse_args()
    
    if args.no_search:
        # Temporarily clear search config
        os.environ["AZURE_SEARCH_ENDPOINT"] = ""
        os.environ["AZURE_SEARCH_KEY"] = ""
    
    agent_id = create_agent_rest_api()
    
    if not agent_id:
        console.print("\n[red]Failed to create agent. Please check your configuration.[/red]")
        exit(1)
