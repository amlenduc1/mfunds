"""
MFunds AI - AI Assistant Page
Chat interface powered by Microsoft Azure AI Foundry
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from datetime import datetime

try:
    from src.foundry_client_v2 import FoundryAgentClientV2
    FOUNDRY_AVAILABLE = True
except Exception as e:
    logger.warning(f"Foundry client not available: {e}")
    FOUNDRY_AVAILABLE = False

# Page config
st.set_page_config(
    page_title="MFunds AI - AI Assistant",
    page_icon="🤖",
    layout="wide"
)

# Initialize Database
@st.cache_resource
def get_db():
    return DatabaseQueries()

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

db = get_db()
agent_client = get_agent()

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# Title
st.title("🤖 AI Mutual Fund Advisor")
st.caption("Powered by Microsoft Foundry with GPT-4o-mini")

# Check agent connection
if agent_client is None:
    st.error("⚠️ Failed to connect to Azure AI Foundry Agent")
    st.info("Please check your .env.foundry configuration")
    st.stop()
else:
    st.success("✅ Connected to Azure AI Foundry")

st.markdown("---")

# Sidebar with example queries and actions
with st.sidebar:
    st.markdown("### 💬 Chat Controls")
    
    if st.button("🔄 New Conversation", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()
    
    st.divider()
    
    # Database stats
    st.markdown("### 📊 Database Stats")
    stats = db.get_database_stats()
    st.metric("Total Schemes", f"{stats['total_funds']:,}")
    st.metric("Active Schemes", f"{stats['active_funds']:,}")
    st.metric("AMCs", f"{stats['total_amcs']:,}")
    
    st.divider()
    
    # Example queries
    with st.expander("💡 Example Questions", expanded=True):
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
            if st.button(f"📝 {query}", key=f"example_{query[:20]}", use_container_width=True):
                st.session_state.chat_history.append({"role": "user", "content": query})
                st.rerun()
    
    st.divider()
    
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

# Main chat interface
st.markdown("### 💬 Chat with Your Advisor")

# Display chat history
for i, message in enumerate(st.session_state.chat_history):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask me anything about mutual funds..."):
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
                st.error(f"❌ Error: {e}")
                logger.error(f"Agent error: {e}", exc_info=True)

# Information panels at bottom
if len(st.session_state.chat_history) == 0:
    st.markdown("---")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        ### 🎯 What Can I Help With?
        
        - **Fund Discovery**: Find funds matching your criteria
        - **Comparisons**: Compare multiple funds
        - **Recommendations**: Get personalized suggestions
        - **Education**: Learn about mutual funds
        """)
    
    with col2:
        st.markdown("""
        ### 🔍 Ask About:
        
        - Fund performance and ratings
        - Risk profiles and categories
        - Expense ratios and fees
        - Sector allocations
        - SIP planning and allocation
        """)
    
    with col3:
        st.markdown("""
        ### 💡 Pro Tips:
        
        - Be specific about your requirements
        - Mention risk tolerance if seeking advice
        - Ask follow-up questions for clarity
        - Use the example queries to get started
        """)

# Footer
st.markdown("---")
st.caption("© 2026 MFunds AI | Powered by Azure AI Foundry")
