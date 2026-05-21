"""
List all agents in your Foundry project
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

# Add parent to path
sys.path.append(str(Path(__file__).parent.parent))

# Load environment
load_dotenv(".env.foundry")

from src.foundry_client import FoundryAgentClient

console = Console()

def list_agents():
    """List all agents in the project"""
    try:
        console.print("\n[cyan]Fetching agents from Foundry...[/cyan]\n")
        
        client = FoundryAgentClient()
        agents = client.list_agents()
        
        if not agents:
            console.print("[yellow]No agents found in project.[/yellow]")
            console.print("[yellow]Create one at: https://ai.azure.com[/yellow]\n")
            return
        
        # Create table
        table = Table(title="Available Agents", show_header=True, header_style="bold cyan")
        table.add_column("Agent ID", style="green", width=30)
        table.add_column("Name", style="yellow", width=25)
        table.add_column("Model", style="blue", width=20)
        table.add_column("Created", style="dim", width=20)
        
        for agent in agents:
            agent_id = agent.get("id", "N/A")
            name = agent.get("name", "N/A")
            model = agent.get("model", "N/A")
            created_at = agent.get("created_at", "N/A")
            
            # Format timestamp
            if isinstance(created_at, int):
                from datetime import datetime
                created_at = datetime.fromtimestamp(created_at).strftime("%Y-%m-%d %H:%M")
            
            table.add_row(agent_id, name, model, str(created_at))
        
        console.print(table)
        
        # Show mfunds-advisor-agent if found
        mfunds_agent = next((a for a in agents if "mfunds-advisor" in a.get("name", "").lower()), None)
        
        if mfunds_agent:
            agent_id = mfunds_agent.get("id")
            console.print(f"\n[bold green]Found your agent: {mfunds_agent.get('name')}[/bold green]")
            console.print(f"[cyan]Agent ID:[/cyan] [bold]{agent_id}[/bold]\n")
            
            console.print("[yellow]To use this agent, update .env.foundry:[/yellow]")
            console.print(f"[dim]AZURE_AGENT_ID={agent_id}[/dim]\n")
            
            # Offer to update automatically
            try:
                update = input("Update .env.foundry automatically? (y/n): ").lower().strip()
                if update == 'y':
                    update_env_file(agent_id)
                    console.print("[green][OK] Updated .env.foundry![/green]")
                    console.print("\n[cyan]Next step: Run the app[/cyan]")
                    console.print("[bold].\\run_foundry.ps1[/bold]\n")
            except:
                pass
        
    except Exception as e:
        console.print(f"[red][ERROR] Failed to list agents: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")


def update_env_file(agent_id: str):
    """Update .env.foundry with agent ID"""
    env_file = ".env.foundry"
    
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


if __name__ == "__main__":
    list_agents()
