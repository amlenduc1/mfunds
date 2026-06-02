"""
Foundry Agent Client — connects to Azure AI Foundry agent when possible,
falls back to direct Azure OpenAI chat completions.
"""
import os
from typing import Optional, Dict, List
from dotenv import load_dotenv
from loguru import logger

load_dotenv(".env.azure")

SYSTEM_PROMPT = """You are a mutual fund investment advisor specializing in Indian markets.
Help users discover funds, analyze portfolios, and make informed investment decisions.
Use specific fund names and scheme codes when making recommendations.

When analyzing funds consider:
- Historical returns (1Y, 3Y, 5Y)
- Expense ratio (lower is better; equity funds typically under 2%)
- AUM — higher indicates stability
- Holdings and sector allocation — diversification reduces risk
- Category and risk profile alignment with investor goals

Risk profiles:
- Conservative: Large Cap / Debt funds (8-12% CAGR target)
- Moderate: Flexi Cap / Balanced Advantage (12-16% CAGR)
- Aggressive: Mid Cap / Small Cap (16-20% CAGR, higher risk)

Always remind users that mutual fund investments are subject to market risk."""


class FoundryAgentClientV2:
    """Chat client — tries Azure AI Foundry agent, falls back to Azure OpenAI directly."""

    def __init__(self):
        self.project_endpoint = os.getenv("AZURE_PROJECT_ENDPOINT")
        self.agent_name = os.getenv("AZURE_AGENT_NAME", "mfunds-advisor-agent")
        self.agent_version = os.getenv("AZURE_AGENT_VERSION", "1")
        self.api_key = os.getenv("AZURE_OPENAI_KEY")
        self.chat_deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o-mini")
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview")

        raw_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
        # Strip trailing /openai/v1 or /openai — AzureOpenAI wants the base URL
        self.openai_base = raw_endpoint.split("/openai")[0].rstrip("/") if raw_endpoint else ""

        if not self.project_endpoint:
            raise ValueError("Set AZURE_PROJECT_ENDPOINT in .env.azure")

        self.use_agent_reference = False
        self._init_client()

    def _init_client(self):
        """Try DefaultAzureCredential + AIProjectClient; fall back to AzureOpenAI direct."""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.ai.projects import AIProjectClient

            credential = DefaultAzureCredential()
            self.project_client = AIProjectClient(
                endpoint=self.project_endpoint,
                credential=credential
            )
            self.openai_client = self.project_client.get_openai_client()
            self.use_agent_reference = True
            logger.info("✅ Using Azure AI Foundry agent reference (DefaultAzureCredential)")
        except Exception as e:
            logger.warning(f"Agent reference unavailable ({e}), falling back to direct AzureOpenAI")
            self._init_direct_openai()

    def _init_direct_openai(self):
        from openai import AzureOpenAI

        endpoint = self.openai_base or self.project_endpoint
        if not endpoint or not self.api_key:
            raise ValueError(
                "Direct Azure OpenAI fallback requires AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_KEY in .env.azure"
            )

        self.openai_client = AzureOpenAI(
            azure_endpoint=endpoint,
            api_key=self.api_key,
            api_version=self.api_version
        )
        self.use_agent_reference = False
        logger.info(f"✅ Using direct Azure OpenAI ({self.chat_deployment}) at {endpoint}")

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def send_message(self, message: str, agent_name: Optional[str] = None, agent_version: Optional[str] = None) -> str:
        if self.use_agent_reference:
            return self._agent_reference_call([{"role": "user", "content": message}], agent_name, agent_version)
        return self._direct_openai_call([{"role": "user", "content": message}])

    def chat(self, messages: List[Dict[str, str]], agent_name: Optional[str] = None, agent_version: Optional[str] = None) -> str:
        if self.use_agent_reference:
            return self._agent_reference_call(messages, agent_name, agent_version)
        return self._direct_openai_call(messages)

    # ------------------------------------------------------------------ #
    #  Internal call paths                                                 #
    # ------------------------------------------------------------------ #

    def _agent_reference_call(self, messages, agent_name=None, agent_version=None) -> str:
        target_agent = agent_name or self.agent_name
        target_version = agent_version or self.agent_version
        logger.info(f"📤 Sending to agent {target_agent}:{target_version}")
        try:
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
            logger.info("✅ Received agent response")
            return response.output_text
        except Exception as e:
            logger.error(f"Agent reference call failed: {e}")
            return f"Error communicating with agent: {e}"

    def _direct_openai_call(self, messages: List[Dict[str, str]]) -> str:
        logger.info(f"📤 Sending to {self.chat_deployment} via direct OpenAI")
        try:
            full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
            response = self.openai_client.chat.completions.create(
                model=self.chat_deployment,
                messages=full_messages,
                max_tokens=1500,
                temperature=0.7,
            )
            text = response.choices[0].message.content
            logger.info("✅ Received OpenAI response")
            return text
        except Exception as e:
            logger.error(f"Direct OpenAI call failed: {e}")
            return f"Error communicating with AI: {e}"


if __name__ == "__main__":
    from rich.console import Console
    console = Console()
    try:
        console.print("\n[cyan]Testing Foundry Agent Connection...[/cyan]\n")
        client = FoundryAgentClientV2()
        mode = "agent reference" if client.use_agent_reference else "direct Azure OpenAI"
        console.print(f"[yellow]Mode: {mode}[/yellow]")
        response = client.send_message("What mutual fund categories are best for a first-time investor?")
        console.print(f"\n[green]Response:[/green]\n{response}\n")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]\n")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
