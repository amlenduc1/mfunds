"""
MFunds AI - AI Assistant Page
Chat interface powered by Microsoft Azure AI Foundry
"""
import streamlit as st
from loguru import logger
from src.search_client import AzureSearchClient
from datetime import datetime
from pathlib import Path

try:
    from src.foundry_client_v2 import FoundryAgentClientV2
    FOUNDRY_AVAILABLE = True
except Exception as e:
    logger.warning(f"Foundry client not available: {e}")
    FOUNDRY_AVAILABLE = False

# Page config
st.set_page_config(
    page_title="MFunds AI - AI Assistant",
    page_icon="💬",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Azure Search
@st.cache_resource
def get_search():
    return AzureSearchClient()

# Initialize Foundry agent
@st.cache_resource
def get_agent():
    if not FOUNDRY_AVAILABLE:
        return None
    try:
        client = FoundryAgentClientV2()
        logger.info("Foundry agent initialized successfully")
        return client
    except Exception as e:
        logger.error(f"Failed to initialize Foundry agent: {e}")
        return None

search_client = get_search()
agent_client = get_agent()

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# Title
st.markdown('<h1>AI Mutual Fund Advisor</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Powered by Microsoft Foundry with GPT-4o-mini</p>', unsafe_allow_html=True)

# Check agent connection
if agent_client is None:
    st.warning("⚠️ Azure AI Foundry Agent is currently unavailable. Please check your .env.azure configuration.")
    with st.expander("🔧 Troubleshooting Steps"):
        st.markdown("""
        1. Verify `.env.azure` file exists with correct credentials
        2. Check the following environment variables:
           - `AZURE_AI_PROJECT_CONNECTION_STRING`
           - `AZURE_OPENAI_ENDPOINT`
           - `AZURE_OPENAI_API_KEY`
           - `AZURE_OPENAI_DEPLOYMENT_NAME`
        3. Ensure the Foundry agent is deployed and accessible
        4. Restart the Streamlit application
        """)
    st.info("💡 You can still use other features like Fund Search, Portfolio Analyzer, and Advanced Financial Planner")
else:
    st.success("✅ Connected to Azure AI Foundry")

st.markdown("<hr>", unsafe_allow_html=True)

# Sidebar with example queries and actions
with st.sidebar:
    st.markdown('<div class="card-header">Chat Controls</div>', unsafe_allow_html=True)
    
    if st.button("New Conversation", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()
    
    st.divider()
    
    # Azure Search stats
    st.markdown('<div class="card-header">Fund Database Statistics</div>', unsafe_allow_html=True)
    all_funds = search_client.get_all_funds(top=5000)
    amcs = set(f.get('amc') for f in all_funds if f.get('amc'))
    st.metric("Total Funds", f"{len(all_funds):,}")
    st.metric("Unique AMCs", f"{len(amcs):,}")
    st.metric("Data Source", "Azure AI Search")
    
    st.divider()
    
    # Example queries
    with st.expander("Example Questions", expanded=True):
        example_queries = [
            "What is a mutual fund?",
            "Recommend a SIP for ₹10,000 with moderate risk",
            "Find HDFC equity funds",
            "What's the difference between large cap and mid cap funds?",
            "Which funds have highest tech sector exposure?",
            "Suggest funds for conservative investors",
            "Best performing large cap funds",
            "How to calculate SIP returns?"
        ]
        
        for query in example_queries:
            if st.button(query, key=f"example_{query[:20]}", use_container_width=True):
                st.session_state.chat_history.append({"role": "user", "content": query})
                st.rerun()
    
    st.divider()
    
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

# Main chat interface
st.markdown("## Chat with Your Advisor")

# Display chat history
for i, message in enumerate(st.session_state.chat_history):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask me anything about mutual funds..."):
    if agent_client is None:
        st.error("❌ AI Agent is not connected. Please check your Azure AI Foundry configuration.")
    else:
        # Add user message to history
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        
        # Display user message
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get response from agent
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    # Build conversation history for context
                    conversation = []
                    for msg in st.session_state.chat_history:
                        conversation.append({
                            "role": msg["role"],
                            "content": msg["content"]
                        })
                    
                    # Send to agent
                    response = agent_client.chat(conversation)
                    
                    # Display response
                    st.markdown(response)
                    
                    # Add to history
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": response
                    })
                    
                except Exception as e:
                    st.error(f"Error: {e}")
                    logger.error(f"Agent error: {e}", exc_info=True)

# Information panels at bottom
if len(st.session_state.chat_history) == 0:
    st.markdown("<hr>", unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        <div class="card">
            <div class="card-header">What Can I Help With?</div>
            <div class="card-body">
                <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                    <li style="margin-bottom: 0.5rem;"><strong>Fund Discovery:</strong> Find funds matching your criteria</li>
                    <li style="margin-bottom: 0.5rem;"><strong>Comparisons:</strong> Compare multiple funds</li>
                    <li style="margin-bottom: 0.5rem;"><strong>Recommendations:</strong> Get personalized suggestions</li>
                    <li style="margin-bottom: 0.5rem;"><strong>Education:</strong> Learn about mutual funds</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="card">
            <div class="card-header">Ask About</div>
            <div class="card-body">
                <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                    <li style="margin-bottom: 0.5rem;">Fund performance and ratings</li>
                    <li style="margin-bottom: 0.5rem;">Risk profiles and categories</li>
                    <li style="margin-bottom: 0.5rem;">Expense ratios and fees</li>
                    <li style="margin-bottom: 0.5rem;">Sector allocations</li>
                    <li style="margin-bottom: 0.5rem;">SIP planning and allocation</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="card">
            <div class="card-header">Pro Tips</div>
            <div class="card-body">
                <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                    <li style="margin-bottom: 0.5rem;">Be specific about your requirements</li>
                    <li style="margin-bottom: 0.5rem;">Mention risk tolerance if seeking advice</li>
                    <li style="margin-bottom: 0.5rem;">Ask follow-up questions for clarity</li>
                    <li style="margin-bottom: 0.5rem;">Use the example queries to get started</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)

# Footer
st.markdown("<hr>", unsafe_allow_html=True)
st.markdown('<p class="caption">© 2026 MFunds AI | Powered by Microsoft Azure AI Foundry</p>', unsafe_allow_html=True)
