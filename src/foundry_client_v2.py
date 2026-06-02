"""
New Foundry Agent Client using Azure AI Projects SDK
Uses agent name and version instead of agent ID
"""
import os
from typing import Optional, Dict, List
from dotenv import load_dotenv
from loguru import logger
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.core.credentials import AzureKeyCredential

load_dotenv(".env.azure")


class FoundryAgentClientV2:
    """Client for interacting with Microsoft Foundry hosted agent using Azure AI Projects SDK"""
    
    def __init__(self):
        """Initialize Foundry client with Azure credentials"""
        self.project_endpoint = os.getenv("AZURE_PROJECT_ENDPOINT")
        self.agent_name = os.getenv("AZURE_AGENT_NAME", "mfunds-advisor-agent")
        self.agent_version = os.getenv("AZURE_AGENT_VERSION", "1")
        self.api_key = os.getenv("AZURE_OPENAI_KEY")
        self.subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
        
        if not self.project_endpoint:
            raise ValueError(
                "Missing Azure Foundry credentials. "
                "Set AZURE_PROJECT_ENDPOINT in .env.azure"
            )
        
        # Try API key authentication first, fallback to DefaultAzureCredential
        try:
            if self.api_key:
                # Use API key authentication
                self.credential = AzureKeyCredential(self.api_key)
                logger.info("Using API key authentication")
            else:
                # Use DefaultAzureCredential (requires Azure CLI login)
                self.credential = DefaultAzureCredential()
                logger.info("Using DefaultAzureCredential (Azure CLI)")
            
            # Initialize Azure AI Projects client
            logger.info(f"Connecting to Foundry endpoint: {self.project_endpoint}")
            
            self.project_client = AIProjectClient(
                endpoint=self.project_endpoint,
                credential=self.credential,
                subscription_id=self.subscription_id
            )
            
            # Get OpenAI client for agent interactions
            self.openai_client = self.project_client.get_openai_client()
            
            logger.info(f"✅ Foundry client initialized successfully")
            logger.info(f"   Endpoint: {self.project_endpoint}")
            logger.info(f"   Agent: {self.agent_name}:{self.agent_version}")
            logger.info(f"   Subscription: {self.subscription_id}")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize Foundry client: {str(e)}")
            logger.error(f"   Endpoint: {self.project_endpoint}")
            logger.error(f"   Agent: {self.agent_name}:{self.agent_version}")
            raise Exception(f"Foundry initialization failed: {str(e)}")
    
    def send_message(self, message: str, agent_name: Optional[str] = None, agent_version: Optional[str] = None) -> str:
        """
        Send a message to the agent and get response
        
        Args:
            message: User message
            agent_name: Optional specific agent name (uses default if not provided)
            agent_version: Optional specific agent version (uses default if not provided)
        
        Returns:
            Agent's response text
        """
        try:
            target_agent = agent_name or self.agent_name
            target_version = agent_version or self.agent_version
            
            logger.info(f"📤 Sending message to {target_agent}:{target_version}")
            
            # Reference the agent to get a response
            response = self.openai_client.responses.create(
                input=[{"role": "user", "content": message}],
                extra_body={
                    "agent_reference": {
                        "name": target_agent,
                        "version": target_version,
                        "type": "agent_reference"
                    }
                },
            )
            
            response_text = response.output_text
            logger.info("✅ Received response")
            return response_text
        
        except Exception as e:
            logger.error(f"❌ Error sending message: {e}")
            return f"Error communicating with agent: {str(e)}"
    
    def chat(self, messages: List[Dict[str, str]], agent_name: Optional[str] = None, agent_version: Optional[str] = None) -> str:
        """
        Send multiple messages (conversation history) to the agent
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            agent_name: Optional specific agent name
            agent_version: Optional specific agent version
        
        Returns:
            Agent's response text
        """
        try:
            target_agent = agent_name or self.agent_name
            target_version = agent_version or self.agent_version
            
            logger.info(f"💬 Starting chat with {target_agent}:{target_version}")
            
            # Reference the agent with conversation history
            response = self.openai_client.responses.create(
                input=messages,
                extra_body={
                    "agent_reference": {
                        "name": target_agent,
                        "version": target_version,
                        "type": "agent_reference"
                    }
                },
            )
            
            response_text = response.output_text
            logger.info("✅ Received response")
            return response_text
        
        except Exception as e:
            logger.error(f"❌ Error in chat: {e}")
            return f"Error communicating with agent: {str(e)}"


# Simple test
if __name__ == "__main__":
    from rich.console import Console
    console = Console()
    
    try:
        console.print("\n[cyan]Testing Foundry Agent Connection...[/cyan]\n")
        
        client = FoundryAgentClientV2()
        
        console.print("[yellow]Sending test message...[/yellow]")
        response = client.send_message("Tell me what you can help with.")
        
        console.print(f"\n[green]Response:[/green]\n{response}\n")
        
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]\n")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
