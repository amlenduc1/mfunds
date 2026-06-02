"""
MFunds AI - Main Application
Intelligent Mutual Fund Analysis Platform powered by Microsoft Azure AI Foundry
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from src.ui_utils import load_css
from datetime import datetime
from pathlib import Path
import pandas as pd

# Page config
st.set_page_config(
    page_title="MFunds AI - Intelligent Mutual Fund Advisor",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_css()

# Initialize Database and Search
@st.cache_resource
def get_db():
    return DatabaseQueries()

@st.cache_resource
def get_search():
    return get_search_client()

db = get_db()
search = get_search()

# Header
st.markdown('<h1>MFunds AI</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Intelligent Mutual Fund Analysis Platform</p>', unsafe_allow_html=True)

# Featured Call-to-Action Section
st.markdown("""
<div class="cta-section">
    <h2 style="margin-top: 0;">Portfolio Health Check</h2>
    <p style="font-size: 1.125rem; margin-bottom: 1.5rem;">
        Do you have 15-20 mutual funds but everything falls together during market corrections?
    </p>
    <p>You don't have a portfolio problem. You have a <strong>behavior problem disguised as diversification</strong>.</p>
</div>
""", unsafe_allow_html=True)

col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    st.markdown("""
    <div class="card">
        <div class="card-header">Common Portfolio Problems</div>
        <div class="card-body">
            <ul style="margin: 0; padding-left: 1.25rem;">
                <li style="margin-bottom: 0.5rem;">70-80% overlap across "different" funds</li>
                <li style="margin-bottom: 0.5rem;">50%+ concentrated in one sector</li>
                <li style="margin-bottom: 0.5rem;">All Large Cap, no Mid/Small balance</li>
                <li style="margin-bottom: 0.5rem;">Same momentum bets, no real stability</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="card" style="text-align: center;">
        <div class="card-header">Sample Score</div>
        <div class="stat-value" style="margin: 1rem 0;">72/100</div>
        <div class="badge badge-warning">Grade: B</div>
        <p style="font-size: 0.875rem; color: #64748b; margin-top: 0.5rem;">Fair - Needs improvement</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="card">
        <div class="card-header">Quick Actions</div>
        <div class="card-body">
            <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                <li style="margin-bottom: 0.5rem;">Remove 3 duplicate funds</li>
                <li style="margin-bottom: 0.5rem;">Reduce IT from 38% to 20%</li>
                <li style="margin-bottom: 0.5rem;">Add 1 Mid Cap fund</li>
                <li style="margin-bottom: 0.5rem;">Simplify to 10 funds</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

# CTA Button
if st.button("Analyze Your Portfolio Health", type="primary", use_container_width=True):
    st.switch_page("pages/09_Portfolio_Health_Check.py")

st.markdown("<hr>", unsafe_allow_html=True)

# Platform Overview
col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    ## Platform Capabilities
    
    **MFunds AI** is an intelligent mutual fund advisory platform powered by **Microsoft Azure AI Foundry**.
    
    ### Key Features
    
    **AI Assistant** - Chat with your personal mutual fund advisor powered by GPT-4o-mini
    
    **Overlap Analyzer** - Identify common holdings between funds to avoid duplication
    
    **SIP Planner** - Get AI-powered SIP allocations based on your risk profile
    
    **Sector Heatmap** - Visualize sector exposure across your portfolio
    
    **Exposure Tracker** - Find hidden stock exposures across multiple funds
    
    **Stock Popularity** - Track which stocks mutual funds are holding
    
    **Data Management** - View status and manage your mutual fund database
    """)

with col2:
    st.markdown('<div class="card-header">Platform Statistics</div>', unsafe_allow_html=True)
    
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
        label="Funds in Index",
        value=f"{search_stats['total_funds']:,}",
        help="Funds available in Azure AI Search"
    )
    
    st.metric(
        label="Categories",
        value=f"{search_stats['categories']:,}",
        help="Fund categories available"
    )
    
    st.metric(
        label="Fund Houses (AMCs)",
        value=f"{search_stats['amcs']:,}",
        help="Number of Asset Management Companies"
    )
    
    st.metric(
        label="Avg AUM",
        value=f"₹{search_stats['avg_aum']:.0f} Cr",
        help="Average Assets Under Management"
    )

st.markdown("<hr>", unsafe_allow_html=True)

# Feature Showcase
st.markdown("## Feature Highlights")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    <div class="card">
        <div class="card-header">Portfolio Health Check</div>
        <div class="card-body">
            <span class="badge badge-success">NEW</span>
            <p style="margin-top: 0.75rem;">Comprehensive portfolio analysis</p>
            <ul style="margin: 0.5rem 0 0 1.25rem; font-size: 0.875rem;">
                <li>A-F health score grading</li>
                <li>Multi-fund overlap matrix</li>
                <li>Sector concentration risk</li>
                <li>Stock exposure analysis</li>
                <li>Asset allocation breakdown</li>
                <li>Actionable recommendations</li>
            </ul>
            <p style="margin-top: 0.75rem; font-size: 0.875rem; color: #64748b;">Perfect for 5-20 fund portfolios</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="card">
        <div class="card-header">Advanced Analytics</div>
        <div class="card-body">
            <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                <li style="margin-bottom: 0.5rem;">Portfolio overlap analysis</li>
                <li style="margin-bottom: 0.5rem;">Sector concentration tracking</li>
                <li style="margin-bottom: 0.5rem;">Stock exposure monitoring</li>
                <li style="margin-bottom: 0.5rem;">Stock popularity trends</li>
                <li style="margin-bottom: 0.5rem;">Heatmaps & visualizations</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="card">
        <div class="card-header">AI-Powered Insights</div>
        <div class="card-body">
            <ul style="margin: 0; padding-left: 1.25rem; font-size: 0.875rem;">
                <li style="margin-bottom: 0.5rem;">Natural language queries</li>
                <li style="margin-bottom: 0.5rem;">Intelligent fund recommendations</li>
                <li style="margin-bottom: 0.5rem;">Risk-based SIP allocation</li>
                <li style="margin-bottom: 0.5rem;">Personalized advice</li>
                <li style="margin-bottom: 0.5rem;">GPT-4o-mini powered chat</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<hr>", unsafe_allow_html=True)

# Featured Funds from Azure AI Search
st.markdown("## Featured Funds")

try:
    # Get top performers
    tab1, tab2, tab3 = st.tabs(["Top by AUM", "Top 1Y Returns", "Low Expense Ratio"])
    
    def _fund_row(fund, extra_cols):
        return {
            'Fund': fund.get('scheme_name', ''),
            'AMC': fund.get('amc', ''),
            'Category': fund.get('category', ''),
            'NAV (₹)': fund.get('nav', 0) or 0,
            'NAV Date': (fund.get('nav_date') or '')[:10],
            **extra_cols(fund),
        }

    _base_col_config = {
        'Fund': st.column_config.TextColumn('Fund', width='large'),
        'NAV (₹)': st.column_config.NumberColumn('NAV (₹)', format='₹%.2f'),
    }

    with tab1:
        st.markdown("#### Top 10 Funds by Assets Under Management")
        top_aum = search.get_top_funds_by_aum(top=10)
        if top_aum:
            df = pd.DataFrame([_fund_row(f, lambda f: {
                '1Y Return (%)': f.get('return_1y', 0) or 0,
                'Exp. Ratio (%)': f.get('expense_ratio', 0) or 0,
            }) for f in top_aum])
            st.dataframe(df, use_container_width=True, hide_index=True, column_config={
                **_base_col_config,
                '1Y Return (%)': st.column_config.NumberColumn('1Y Return', format='%.2f%%'),
                'Exp. Ratio (%)': st.column_config.NumberColumn('Exp. Ratio', format='%.2f%%'),
            })

    with tab2:
        st.markdown("#### Top 10 Performers (1 Year Returns)")
        top_returns = search.get_top_performers(metric="return_1y", top=10)
        if top_returns:
            df = pd.DataFrame([_fund_row(f, lambda f: {
                '1Y Return (%)': f.get('return_1y', 0) or 0,
                '3Y Return (%)': f.get('return_3y', 0) or 0,
            }) for f in top_returns])
            st.dataframe(df, use_container_width=True, hide_index=True, column_config={
                **_base_col_config,
                '1Y Return (%)': st.column_config.NumberColumn('1Y Return', format='%.2f%%'),
                '3Y Return (%)': st.column_config.NumberColumn('3Y Return', format='%.2f%%'),
            })

    with tab3:
        st.markdown("#### Top 10 Low-Cost Funds")
        all_funds = search.get_all_funds(top=500)
        low_cost = sorted(
            [f for f in all_funds if f.get('expense_ratio', 0) > 0],
            key=lambda x: x.get('expense_ratio', 100)
        )[:10]
        if low_cost:
            df = pd.DataFrame([_fund_row(f, lambda f: {
                'Exp. Ratio (%)': f.get('expense_ratio', 0) or 0,
                '1Y Return (%)': f.get('return_1y', 0) or 0,
            }) for f in low_cost])
            st.dataframe(df, use_container_width=True, hide_index=True, column_config={
                **_base_col_config,
                'Exp. Ratio (%)': st.column_config.NumberColumn('Exp. Ratio', format='%.2f%%'),
                '1Y Return (%)': st.column_config.NumberColumn('1Y Return', format='%.2f%%'),
            })
except Exception as e:
    st.warning(f"Could not load featured funds: {e}")

st.markdown("<hr>", unsafe_allow_html=True)

# Technology Stack
with st.expander("Technology Stack", expanded=False):
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **AI & Cloud Infrastructure**
        - Microsoft Azure AI Foundry
        - GPT-4o-mini (Chat Model)
        - text-embedding-3-small (Embeddings)
        - Azure AI Search (Vector Database)
        - Azure Blob Storage
        """)
    
    with col2:
        st.markdown("""
        **Data & Analytics Stack**
        - Python 3.12+ Backend
        - Streamlit Framework
        - Plotly Visualizations
        - Yahoo Finance API
        - Pandas & NumPy
        """)

# Footer
st.markdown("<hr>", unsafe_allow_html=True)

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown('<p class="caption">© 2026 MFunds AI. All rights reserved.</p>', unsafe_allow_html=True)

with col2:
    st.markdown(f'<p class="caption">Last updated: {datetime.now().strftime("%Y-%m-%d %H:%M")}</p>', unsafe_allow_html=True)

with col3:
    st.markdown('<p class="caption">Powered by Microsoft Azure AI Foundry</p>', unsafe_allow_html=True)
