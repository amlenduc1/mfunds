"""
MFunds AI - Main Application
Intelligent Mutual Fund Analysis Platform powered by Microsoft Azure AI Foundry
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Intelligent Mutual Fund Advisor",
    page_icon="🚀",
    layout="wide"
)

# Initialize Database and Search
@st.cache_resource
def get_db():
    return DatabaseQueries()

@st.cache_resource
def get_search():
    return get_search_client()

db = get_db()
search = get_search()

# Title and header
st.title("🚀 MFunds AI - Intelligent Mutual Fund Advisor")
st.markdown("### Your AI-Powered Mutual Fund Analysis Platform")
st.markdown("---")

# Featured Call-to-Action
st.markdown("## 🏥 Do You Have a Diversification Problem?")

col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    st.markdown("""
    ### 15-20 funds but everything falls together in corrections?
    
    You don't have a portfolio problem. You have a **behaviour problem disguised as diversification**.
    
    **Common Issues:**
    - 🔴 70-80% overlap across "different" funds
    - 🔴 50%+ concentrated in one sector
    - 🔴 All Large Cap, no Mid/Small balance
    - 🔴 Same momentum bets, no real stability
    
    **Get your Portfolio Health Score in 2 minutes** →
    """)

with col2:
    st.markdown("### Sample Score")
    st.markdown("# **72/100**")
    st.markdown("### Grade: **B** 🟡")
    st.caption("Fair - Needs improvement")

with col3:
    st.markdown("### Quick Actions")
    st.markdown("""
    ✅ Remove 3 duplicate funds
    
    ✅ Reduce IT from 38% to 20%
    
    ✅ Add 1 Mid Cap fund
    
    ✅ Simplify to 10 funds
    """)

# CTA Button
if st.button("🔍 Check Your Portfolio Health Now", type="primary", use_container_width=True):
    st.switch_page("pages/09_Portfolio_Health_Check.py")

st.markdown("---")

# Platform Overview
col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    ## Welcome to MFunds AI
    
    **MFunds AI** is an intelligent mutual fund advisory platform powered by **Microsoft Azure AI Foundry**.
    
    ### 🏥 Featured: Portfolio Health Check
    
    **Do you have 15-20 mutual funds but everything falls together when markets correct?**
    
    You don't have a portfolio problem. You have a **behaviour problem disguised as diversification**.
    
    Our **Portfolio Health Check** analyzes:
    - ✅ Fund overlap (detect 70-80% duplicate holdings)
    - ✅ Sector concentration (avoid 50%+ in one sector)
    - ✅ Market cap balance (Large/Mid/Small mix)
    - ✅ Stock exposure (reduce single-stock risk)
    
    Get an **A-F health score** with actionable recommendations to build a portfolio that's:
    *"Boring in good times, surprisingly strong in bad ones."*
    
    ---
    
    ### Other Key Features:
    
    🤖 **AI Assistant** - Chat with your personal mutual fund advisor
    
    🔄 **Overlap Analyzer** - Identify common holdings between funds
    
    💰 **SIP Planner** - Get AI-powered SIP allocations based on risk profile
    
    📊 **Sector Heatmap** - Visualize sector exposure across portfolio
    
    👁️ **Exposure Tracker** - Find hidden stock exposures
    
    📈 **Stock Popularity** - Track which stocks funds are holding
    
    📂 **Data Management** - View status and manage database
    """)

with col2:
    st.markdown("### 🎯 Quick Stats")
    
    # Get Azure AI Search statistics
    try:
        search_funds = search.get_all_funds(top=5000)
        search_stats = {
            'total_funds': len(search_funds),
            'categories': len(set(f.get('category', 'Unknown') for f in search_funds)),
            'amcs': len(set(f.get('amc', 'Unknown') for f in search_funds)),
            'avg_aum': sum(f.get('aum', 0) or 0 for f in search_funds) / len(search_funds) if search_funds else 0
        }
    except Exception as e:
        logger.error(f"Search error: {e}")
        search_stats = {'total_funds': 0, 'categories': 0, 'amcs': 0, 'avg_aum': 0}
    
    # Display metrics in cards
    st.metric(
        label="📁 Funds in Search Index",
        value=f"{search_stats['total_funds']:,}",
        help="Funds available in Azure AI Search"
    )
    
    st.metric(
        label="📂 Categories",
        value=f"{search_stats['categories']:,}",
        help="Fund categories available"
    )
    
    st.metric(
        label="🏢 Fund Houses (AMCs)",
        value=f"{search_stats['amcs']:,}",
        help="Number of Asset Management Companies"
    )
    
    st.metric(
        label="💰 Avg AUM",
        value=f"₹{search_stats['avg_aum']:.0f} Cr",
        help="Average Assets Under Management"
    )

st.markdown("---")

# Feature Showcase
st.markdown("## 🌟 Feature Highlights")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    ### 🏥 Portfolio Health Check
    **NEW!** Comprehensive portfolio analysis
    - A-F health score grading
    - Multi-fund overlap matrix
    - Sector concentration risk
    - Stock exposure analysis
    - Asset allocation breakdown
    - Actionable recommendations
    
    *Perfect for 5-20 fund portfolios*
    """)

with col2:
    st.markdown("""
    ### 🔍 Advanced Analytics
    - Portfolio overlap analysis
    - Sector concentration tracking
    - Stock exposure monitoring
    - Stock popularity trends
    - Heatmaps & visualizations
    """)

with col3:
    st.markdown("""
    ### 🤖 AI-Powered Insights
    - Natural language queries
    - Intelligent fund recommendations
    - Risk-based SIP allocation
    - Personalized advice
    - GPT-4o-mini powered chat
    """)

st.markdown("---")

# Featured Funds from Azure AI Search
st.markdown("## 🏆 Featured Funds")

try:
    # Get top performers
    tab1, tab2, tab3 = st.tabs(["💰 Top by AUM", "📈 Top 1Y Returns", "💎 Low Expense Ratio"])
    
    with tab1:
        st.markdown("### Top 10 Funds by Assets Under Management")
        top_aum = search.get_top_funds_by_aum(top=10)
        if top_aum:
            for i, fund in enumerate(top_aum, 1):
                with st.expander(f"{i}. {fund['scheme_name']} - ₹{fund.get('aum', 0):.0f} Cr"):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("AMC", fund['amc'])
                        st.metric("Category", fund['category'])
                    with col2:
                        st.metric("AUM", f"₹{fund.get('aum', 0):.0f} Cr")
                        st.metric("Expense Ratio", f"{fund.get('expense_ratio', 0):.2f}%")
                    with col3:
                        st.metric("1Y Return", f"{fund.get('return_1y', 0):.2f}%")
                        st.metric("3Y Return", f"{fund.get('return_3y', 0):.2f}%")
    
    with tab2:
        st.markdown("### Top 10 Performers (1 Year Returns)")
        top_returns = search.get_top_performers(metric="return_1y", top=10)
        if top_returns:
            for i, fund in enumerate(top_returns, 1):
                with st.expander(f"{i}. {fund['scheme_name']} - {fund.get('return_1y', 0):.2f}%"):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("AMC", fund['amc'])
                        st.metric("Category", fund['category'])
                    with col2:
                        st.metric("1Y Return", f"{fund.get('return_1y', 0):.2f}%")
                        st.metric("3Y Return", f"{fund.get('return_3y', 0):.2f}%")
                    with col3:
                        st.metric("AUM", f"₹{fund.get('aum', 0):.0f} Cr")
                        st.metric("Expense Ratio", f"{fund.get('expense_ratio', 0):.2f}%")
    
    with tab3:
        st.markdown("### Top 10 Low-Cost Funds")
        # Get funds sorted by expense ratio
        all_funds = search.get_all_funds(top=500)
        low_cost = sorted([f for f in all_funds if f.get('expense_ratio', 0) > 0], 
                         key=lambda x: x.get('expense_ratio', 100))[:10]
        if low_cost:
            for i, fund in enumerate(low_cost, 1):
                with st.expander(f"{i}. {fund['scheme_name']} - {fund.get('expense_ratio', 0):.2f}%"):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("AMC", fund['amc'])
                        st.metric("Category", fund['category'])
                    with col2:
                        st.metric("Expense Ratio", f"{fund.get('expense_ratio', 0):.2f}%")
                        st.metric("AUM", f"₹{fund.get('aum', 0):.0f} Cr")
                    with col3:
                        st.metric("1Y Return", f"{fund.get('return_1y', 0):.2f}%")
                        st.metric("3Y Return", f"{fund.get('return_3y', 0):.2f}%")
except Exception as e:
    st.warning(f"Could not load featured funds: {e}")

st.markdown("---")

# Technology Stack
with st.expander("⚙️ Technology Stack", expanded=False):
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **AI & Cloud:**
        - Microsoft Azure AI Foundry
        - GPT-4o-mini (Chat Model)
        - text-embedding-3-small (Embeddings)
        - Azure AI Search (Vector Database)
        """)
    
    with col2:
        st.markdown("""
        **Data & Analytics:**
        - Python + SQLite
        - Yahoo Finance API
        - Streamlit (Frontend)
        - Plotly (Visualizations)
        """)

# Footer
st.markdown("---")
col1, col2, col3 = st.columns(3)

with col1:
    st.caption(f"© 2026 MFunds AI")

with col2:
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

with col3:
    st.caption("Powered by Azure AI Foundry")
