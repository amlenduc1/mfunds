"""
Sample Foundry Agent implementation with Azure AI Search grounding
Demonstrates how to create and interact with an agent programmatically
"""
import os
from typing import List, Dict
from dotenv import load_dotenv
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    Agent,
    AgentThread,
    ThreadMessage,
    MessageRole,
    AgentToolAzureAISearch
)
from azure.identity import DefaultAzureCredential
from loguru import logger
from rich.console import Console
from rich.markdown import Markdown

# Load environment
load_dotenv("c:\\source\\mfunds\\.env.azure")

console = Console()

# Configuration
PROJECT_CONNECTION_STRING = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "mfunds-holdings")
MODEL_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o-mini")


class MFundsAgent:
    """Foundry Agent wrapper for mutual fund queries"""
    
    SYSTEM_PROMPT = """
You are a mutual fund investment advisor specializing in Indian markets.
You help users discover funds, analyze portfolios, and make informed investment decisions.

Use the grounded data from Azure AI Search to provide accurate, data-driven recommendations.
Always cite specific funds with their scheme codes when making recommendations.

When analyzing funds, consider:
- Historical returns (1Y, 3Y, 5Y) - Higher returns indicate better performance
- Expense ratio - Lower is better (typically under 2% for equity funds)
- AUM (Assets Under Management) - Higher AUM indicates stability and investor trust
- Holdings and sector allocation - Diversification reduces risk
- Category and investment style - Must align with investor goals and risk profile

Risk Profiles:
- Large Cap Funds: Lower risk, stable returns (8-12% CAGR)
- Mid Cap Funds: Moderate risk, growth potential (12-18% CAGR)
- Small Cap Funds: Higher risk, high growth (15-25% CAGR)
- Multi Cap/Flexicap: Balanced exposure across market caps

Investment Horizons:
- Short term (1-3 years): Large cap, liquid funds
- Medium term (3-5 years): Large/Mid cap blend
- Long term (5+ years): Small/Mid cap for growth

Always provide:
1. Specific fund recommendations with scheme codes
2. Key metrics (returns, expense ratio, AUM)
3. Risk assessment
4. Reasoning for recommendations
5. Diversification suggestions

Format responses clearly with bullet points and tables when appropriate.
"""
    
    def __init__(self):
        """Initialize Foundry agent client"""
        if not PROJECT_CONNECTION_STRING:
            raise ValueError(
                "AZURE_AI_PROJECT_CONNECTION_STRING not found. "
                "Get this from Azure AI Foundry portal."
            )
        
        self.credential = DefaultAzureCredential()
        self.client = AIProjectClient.from_connection_string(
            credential=self.credential,
            conn_str=PROJECT_CONNECTION_STRING
        )
        
        self.agent = None
        self.thread = None
    
    def create_agent(self, name: str = "MFunds-Advisor") -> Agent:
        """Create a new agent with Azure AI Search grounding"""
        logger.info(f"Creating agent: {name}")
        
        # Configure Azure AI Search tool for grounding
        search_tool = AgentToolAzureAISearch(
            endpoint=AZURE_SEARCH_ENDPOINT,
            credential=AZURE_SEARCH_KEY,
            index_name=AZURE_SEARCH_INDEX_NAME,
            # Fields to search
            searchable_fields=["content", "holdings_text", "sectors_text"],
            # Fields to return in results
            select_fields=[
                "scheme_code", "scheme_name", "amc", "category",
                "aum", "expense_ratio", 
                "return_1y", "return_3y", "return_5y",
                "holdings_text", "sectors_text"
            ],
            # Number of results to retrieve
            top_k=5
        )
        
        # Create agent
        self.agent = self.client.agents.create_agent(
            model=MODEL_DEPLOYMENT,
            name=name,
            instructions=self.SYSTEM_PROMPT,
            tools=[search_tool],
            # Enable code interpreter for calculations
            enable_code_interpreter=True
        )
        
        logger.info(f"✅ Agent created: {self.agent.id}")
        return self.agent
    
    def get_agent(self, agent_id: str) -> Agent:
        """Load existing agent by ID"""
        self.agent = self.client.agents.get_agent(agent_id)
        logger.info(f"✅ Loaded agent: {self.agent.id}")
        return self.agent
    
    def create_thread(self) -> AgentThread:
        """Create a new conversation thread"""
        self.thread = self.client.agents.create_thread()
        logger.info(f"✅ Thread created: {self.thread.id}")
        return self.thread
    
    def send_message(self, message: str) -> str:
        """Send a message to the agent and get response"""
        if not self.agent or not self.thread:
            raise ValueError("Agent and thread must be initialized first")
        
        logger.info(f"📤 Sending message: {message[:100]}...")
        
        # Add user message to thread
        self.client.agents.create_message(
            thread_id=self.thread.id,
            role=MessageRole.USER,
            content=message
        )
        
        # Run the agent
        run = self.client.agents.create_run(
            thread_id=self.thread.id,
            agent_id=self.agent.id
        )
        
        # Wait for completion
        while run.status in ["queued", "in_progress", "requires_action"]:
            run = self.client.agents.get_run(
                thread_id=self.thread.id,
                run_id=run.id
            )
        
        if run.status == "completed":
            # Get agent's response
            messages = self.client.agents.list_messages(thread_id=self.thread.id)
            
            # Find the latest assistant message
            for msg in messages:
                if msg.role == MessageRole.ASSISTANT:
                    response = msg.content[0].text.value
                    logger.info("✅ Response received")
                    return response
        
        elif run.status == "failed":
            error = run.last_error or "Unknown error"
            logger.error(f"❌ Run failed: {error}")
            return f"Error: {error}"
        
        return "No response received"
    
    def chat(self, query: str):
        """Interactive chat with rich formatting"""
        console.print(f"\n[bold cyan]You:[/bold cyan] {query}\n")
        
        response = self.send_message(query)
        
        console.print("[bold green]Agent:[/bold green]")
        console.print(Markdown(response))
        console.print("\n" + "="*80 + "\n")
    
    def cleanup(self):
        """Delete thread and agent"""
        if self.thread:
            self.client.agents.delete_thread(thread_id=self.thread.id)
            logger.info(f"🗑️  Thread deleted: {self.thread.id}")
        
        if self.agent:
            self.client.agents.delete_agent(agent_id=self.agent.id)
            logger.info(f"🗑️  Agent deleted: {self.agent.id}")


def main():
    """Demo usage"""
    import argparse
    
    parser = argparse.ArgumentParser(description="MFunds Foundry Agent Demo")
    parser.add_argument("--create", action="store_true", help="Create new agent")
    parser.add_argument("--agent-id", type=str, help="Use existing agent ID")
    parser.add_argument("--query", type=str, help="Send a query")
    parser.add_argument("--interactive", action="store_true", help="Interactive mode")
    
    args = parser.parse_args()
    
    agent_wrapper = MFundsAgent()
    
    # Create or load agent
    if args.create:
        agent_wrapper.create_agent()
        console.print(f"[green]✅ Agent created: {agent_wrapper.agent.id}[/green]")
        console.print(f"[yellow]Save this ID to reuse: --agent-id {agent_wrapper.agent.id}[/yellow]")
    elif args.agent_id:
        agent_wrapper.get_agent(args.agent_id)
    else:
        console.print("[yellow]Creating new agent...[/yellow]")
        agent_wrapper.create_agent()
    
    # Create thread
    agent_wrapper.create_thread()
    
    # Handle query
    if args.query:
        agent_wrapper.chat(args.query)
    
    # Interactive mode
    elif args.interactive:
        console.print("[bold cyan]MFunds Agent - Interactive Mode[/bold cyan]")
        console.print("Type 'exit' or 'quit' to end session\n")
        
        while True:
            try:
                query = input("You: ")
                if query.lower() in ['exit', 'quit']:
                    break
                
                if query.strip():
                    agent_wrapper.chat(query)
            
            except KeyboardInterrupt:
                break
    
    # Demo queries
    else:
        demo_queries = [
            "What are the top 3 mid cap funds with expense ratio under 2%?",
            "Compare large cap vs mid cap funds for a 5-year investment",
            "Which funds have the highest returns in the technology sector?"
        ]
        
        console.print("[bold cyan]Running demo queries...[/bold cyan]\n")
        for query in demo_queries:
            agent_wrapper.chat(query)
    
    # Cleanup
    console.print("[yellow]Cleaning up...[/yellow]")
    agent_wrapper.cleanup()


if __name__ == "__main__":
    main()
