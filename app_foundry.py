"""
Streamlit client application for MFunds AI powered by Microsoft Foundry Agent
Budget-friendly stack: Azure AI Search Basic + GPT-4o-mini + text-embedding-3-small
"""
import os
import sys
import streamlit as st
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv
from loguru import logger

# Add src to path
sys.path.append(str(Path(__file__).parent))

# Load environment variables
load_dotenv(".env.foundry")

# Import local modules
from src.database.queries import DatabaseQueries
from src.foundry_client_v2 import FoundryAgentClientV2

# Page configuration
st.set_page_config(
    page_title=os.getenv("APP_TITLE", "MFunds AI - Powered by Microsoft Foundry"),
    page_icon=os.getenv("APP_ICON", "💰"),
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'agent_client' not in st.session_state:
    st.session_state.agent_client = None
if 'db' not in st.session_state:
    st.session_state.db = DatabaseQueries()


def initialize_agent():
    """Initialize Foundry agent client"""
    if st.session_state.agent_client is None:
        try:
            with st.spinner("Connecting to Microsoft Foundry Agent..."):
                st.session_state.agent_client = FoundryAgentClientV2()
                st.success("Connected to Foundry Agent!")
        except Exception as e:
            st.error(f"Failed to connect to Foundry Agent: {e}")
            st.info("Make sure your Azure credentials are configured in .env.foundry")
            st.stop()


def display_chat_message(role: str, content: str):
    """Display a chat message with appropriate styling"""
    if role == "user":
        with st.chat_message("user", avatar="👤"):
            st.markdown(content)
    else:
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(content)


def get_fund_details(scheme_code: str) -> Optional[Dict]:
    """Get fund details from database"""
    try:
        return st.session_state.db.get_fund_by_code(scheme_code)
    except Exception as e:
        logger.error(f"Error fetching fund details: {e}")
        return None


def render_fund_card(fund: Dict):
    """Render a fund information card"""
    with st.container():
        col1, col2, col3 = st.columns([2, 1, 1])
        
        with col1:
            st.markdown(f"**{fund.get('scheme_name', 'N/A')}**")
            st.caption(f"AMC: {fund.get('amc', 'N/A')} | Category: {fund.get('category', 'N/A')}")
        
        with col2:
            aum = fund.get('aum', 0) or 0
            st.metric("AUM", f"₹{aum:,.0f} Cr")
        
        with col3:
            expense = fund.get('expense_ratio', 0) or 0
            st.metric("Expense Ratio", f"{expense:.2f}%")
        
        # Returns
        col1, col2, col3 = st.columns(3)
        with col1:
            ret_1y = fund.get('return_1y', 0) or 0
            st.metric("1Y Return", f"{ret_1y:.2f}%", delta=None)
        with col2:
            ret_3y = fund.get('return_3y', 0) or 0
            st.metric("3Y Return", f"{ret_3y:.2f}%", delta=None)
        with col3:
            ret_5y = fund.get('return_5y', 0) or 0
            st.metric("5Y Return", f"{ret_5y:.2f}%", delta=None)
        
        st.divider()


def render_sidebar():
    """Render sidebar with app info and statistics"""
    with st.sidebar:
        st.title("💰 MFunds AI")
        st.caption("Powered by Microsoft Foundry")
        
        st.divider()
        
        # Show connection status
        if st.session_state.agent_client:
            st.success("🟢 Connected to Azure")
            
            # Show model info
            with st.expander("📊 Stack Information", expanded=False):
                st.markdown("""
                **Budget-Friendly Stack**
                - 🔍 Azure AI Search (Basic)
                - 🤖 GPT-4o-mini
                - 📊 text-embedding-3-small
                - 💰 ~$82-88/month
                """)
        else:
            st.warning("🔴 Not connected")
        
        st.divider()
        
        # Database statistics
        try:
            stats = st.session_state.db.get_database_stats()
            st.subheader("📈 Database Stats")
            st.metric("Total Funds", stats.get('total_funds', 0))
            st.metric("Funds with Holdings", stats.get('funds_with_holdings', 0))
            st.metric("Total Holdings", stats.get('total_holdings', 0))
        except Exception as e:
            st.error(f"Error loading stats: {e}")
        
        st.divider()
        
        # Quick actions
        st.subheader("⚡ Quick Actions")
        
        if st.button("New Conversation", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()
        
        if st.button("📊 View All Funds", use_container_width=True):
            st.session_state.show_all_funds = True
            st.rerun()
        
        st.divider()
        
        # Example queries
        with st.expander("💡 Example Queries", expanded=False):
            st.markdown("""
            - "What are the best mid cap funds with low expense ratio?"
            - "Compare HDFC Mid-Cap vs Axis Midcap"
            - "Which funds have highest tech sector exposure?"
            - "Suggest funds for conservative investors"
            - "Best performing large cap funds in 2024"
            """)
        
        st.divider()
        
        # Footer
        st.caption(f"© 2026 MFunds AI")
        st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")


def main():
    """Main application"""
    
    # Initialize agent connection
    initialize_agent()
    
    # Render sidebar
    render_sidebar()
    
    # Main content area
    st.title("💬 Ask Your Mutual Fund Advisor")
    st.caption("Powered by Microsoft Foundry with Azure AI Search & GPT-4o-mini")
    
    # Display chat history
    for message in st.session_state.chat_history:
        display_chat_message(message["role"], message["content"])
    
    # Chat input
    if prompt := st.chat_input("Ask me anything about mutual funds..."):
        # Add user message to history
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        display_chat_message("user", prompt)
        
        # Get response from agent
        with st.chat_message("assistant", avatar="robot"):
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
                    response = st.session_state.agent_client.chat(conversation)
                    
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
    
    # Show all funds view if requested
    if st.session_state.get('show_all_funds', False):
        st.divider()
        st.subheader("📊 All Mutual Funds")
        
        try:
            funds = st.session_state.db.get_all_funds()
            
            if funds:
                # Filters
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    amcs = ["All"] + sorted(set(f['amc'] for f in funds if f.get('amc')))
                    selected_amc = st.selectbox("Filter by AMC", amcs)
                
                with col2:
                    categories = ["All"] + sorted(set(f['category'] for f in funds if f.get('category')))
                    selected_category = st.selectbox("Filter by Category", categories)
                
                with col3:
                    sort_by = st.selectbox("Sort by", ["Name", "AUM", "1Y Return", "Expense Ratio"])
                
                # Apply filters
                filtered_funds = funds
                if selected_amc != "All":
                    filtered_funds = [f for f in filtered_funds if f.get('amc') == selected_amc]
                if selected_category != "All":
                    filtered_funds = [f for f in filtered_funds if f.get('category') == selected_category]
                
                # Sort
                if sort_by == "AUM":
                    filtered_funds = sorted(filtered_funds, key=lambda x: x.get('aum', 0) or 0, reverse=True)
                elif sort_by == "1Y Return":
                    filtered_funds = sorted(filtered_funds, key=lambda x: x.get('return_1y', 0) or 0, reverse=True)
                elif sort_by == "Expense Ratio":
                    filtered_funds = sorted(filtered_funds, key=lambda x: x.get('expense_ratio', 0) or 0)
                else:
                    filtered_funds = sorted(filtered_funds, key=lambda x: x.get('scheme_name', ''))
                
                st.info(f"Showing {len(filtered_funds)} of {len(funds)} funds")
                
                # Display funds
                for fund in filtered_funds[:50]:  # Limit to 50 for performance
                    render_fund_card(fund)
            else:
                st.warning("No funds found in database. Run data ingestion scripts first.")
        
        except Exception as e:
            st.error(f"Error loading funds: {e}")
        
        # Reset flag
        if st.button("Hide Fund List"):
            st.session_state.show_all_funds = False
            st.rerun()


if __name__ == "__main__":
    main()
