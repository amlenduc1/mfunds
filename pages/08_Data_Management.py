"""
MFunds AI - Data Management Page
View status, update data, and manage database
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from datetime import datetime
import subprocess
import sys
from pathlib import Path

try:
    from src.api_client import BackendAPIClient
    BACKEND_API_AVAILABLE = True
except Exception as e:
    logger.warning(f"Backend API client not available: {e}")
    BACKEND_API_AVAILABLE = False

# Page config
st.set_page_config(
    page_title="MFunds AI - Data Management",
    page_icon="📂",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Azure Search
@st.cache_resource
def get_search():
    return AzureSearchClient()

search = get_search()

# Title
st.markdown('<h1>Data Management</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Manage Your Mutual Fund Database</p>', unsafe_allow_html=True)
st.markdown("<hr>", unsafe_allow_html=True)

# Tabs for different management sections
tab1, tab2, tab3 = st.tabs(["Status", "Update Data", "Settings"])

# Tab 1: Status
with tab1:
    st.markdown("## Database Status")
    
    # Get database statistics
    stats = db.get_database_stats()
    
    # Display metrics in columns
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="📁 Total Schemes",
            value=f"{stats['total_funds']:,}",
            help="Total mutual fund schemes in database"
        )
    
    with col2:
        st.metric(
            label="✅ Active Schemes",
            value=f"{stats['active_funds']:,}",
            help="Currently active mutual fund schemes"
        )
    
    with col3:
        st.metric(
            label="🏢 Fund Houses (AMCs)",
            value=f"{stats['total_amcs']:,}",
            help="Number of Asset Management Companies"
        )
    
    with col4:
        st.metric(
            label="📊 Schemes with Holdings",
            value=f"{stats['funds_with_holdings']:,}",
            help="Schemes with portfolio holdings data"
        )
    
    st.markdown("---")
    
    # Additional statistics
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 📈 Data Completeness")
        
        # Calculate completeness percentage
        if stats['total_funds'] > 0:
            holdings_pct = (stats['funds_with_holdings'] / stats['total_funds']) * 100
        else:
            holdings_pct = 0
        
        st.progress(holdings_pct / 100)
        st.caption(f"{holdings_pct:.1f}% of schemes have holdings data")
        
        # Categories breakdown
        st.markdown("### 📂 Top Categories")
        categories = db.get_all_categories()
        if categories:
            st.write(f"**{len(categories)}** fund categories available")
            with st.expander("View all categories"):
                for i, cat in enumerate(categories[:20], 1):
                    st.caption(f"{i}. {cat}")
                if len(categories) > 20:
                    st.caption(f"... and {len(categories) - 20} more")
        else:
            st.info("No category data available")
    
    with col2:
        st.markdown("### 🏢 Top AMCs")
        amcs = db.get_all_amc_names()
        if amcs:
            st.write(f"**{len(amcs)}** AMCs in database")
            with st.expander("View all AMCs"):
                for i, amc in enumerate(amcs[:20], 1):
                    st.caption(f"{i}. {amc}")
                if len(amcs) > 20:
                    st.caption(f"... and {len(amcs) - 20} more")
        else:
            st.info("No AMC data available")
        
        # Database file info
        st.markdown("### 💾 Database Info")
        st.info("""
        **Database Type:** SQLite
        
        **Location:** Azure AI Search (mfunds-holdings index)
        
        **Last Updated:** Use the Refresh Data tab to update
        """)
    
    st.markdown("---")
    
    # Data fetch log
    st.markdown("### 📜 Data Status")
    st.info("ℹ️ Data is fetched from Yahoo Finance and stored in Azure AI Search. Use the 'Update Data' tab to refresh.")

# Tab 2: Update Data
with tab2:
    st.markdown("## 🔄 Update Fund Data")
    
    st.info("""
    ℹ️ **Data Refresh:**
    - Fetches data from Yahoo Finance
    - Updates Azure AI Search automatically
    - Process may take several minutes
    - Ensure stable internet connection
    """)
    
    st.markdown("---")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        fetch_limit = st.slider(
            "Number of funds to fetch",
            min_value=10,
            max_value=200,
            value=50,
            step=10,
            help="More funds = longer processing time"
        )
    
    with col2:
        st.markdown("### ⏱️ Estimated Time")
        estimated_minutes = (fetch_limit * 2) / 60  # Roughly 2 seconds per fund
        st.metric("Duration", f"~{estimated_minutes:.1f} min")
    
    if st.button("🔄 Refresh Data", type="primary", use_container_width=True):
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        with st.spinner(f"Fetching data for {fetch_limit} funds..."):
            try:
                status_text.text("Running data fetch script...")
                
                # Run the fetch script
                import subprocess
                result = subprocess.run(
                    [sys.executable, "scripts/fetch_mf_data.py"],
                    capture_output=True,
                    text=True
                )
                
                progress_bar.progress(100)
                
                if result.returncode == 0:
                    st.success(f"✅ Successfully refreshed mutual fund data!")
                    st.text_area("Output:", result.stdout, height=200)
                    st.rerun()
                else:
                    st.error(f"❌ Update failed!")
                    st.text_area("Error:", result.stderr, height=200)
                    
            except Exception as e:
                st.error(f"❌ Error refreshing data: {e}")
                logger.error(f"Data refresh error: {e}")
    
    st.markdown("---")
    
    # Backend health check
    st.markdown("### 🔍 Backend API Status")
    if st.button("Check Backend Health"):
        if BACKEND_API_AVAILABLE:
            try:
                api = BackendAPIClient()
                health = api.health_check()
                if health and health.get('status') != 'unhealthy':
                    st.success("✅ Backend API is healthy")
                    st.json(health)
                else:
                    st.error("❌ Backend API is not responding")
            except Exception as e:
                st.error(f"❌ Backend API error: {e}")
        else:
            st.info("ℹ️ Backend API client not configured. Using direct database access.")

# Tab 3: Settings
with tab3:
    st.markdown("## ⚙️ Settings & About")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 🤖 Azure AI Configuration")
        
        st.info("""
        **Current Configuration:**
        
        - **Platform**: Microsoft Azure AI Foundry
        - **Model**: GPT-4o-mini
        - **Embeddings**: text-embedding-3-small
        - **Vector DB**: Azure AI Search
        
        Configuration file: `.env.foundry`
        """)
        
        st.markdown("### 💾 Database Configuration")
        
        st.info("""
        **Database Settings:**
        
        - **Type**: SQLite
        - **Location**: `data/mfunds.db`
        - **Auto-backup**: Enabled
        
        Configuration file: `config.py`
        """)
    
    with col2:
        st.markdown("### ℹ️ About MFunds AI")
        
        st.info("""
        **MFunds AI** - Intelligent Mutual Fund Advisor
        
        **Version**: 2.0
        
        **Features**:
        - AI-powered fund recommendations
        - Portfolio overlap analysis
        - Sector exposure tracking
        - Stock accumulation trends
        - SIP planning & allocation
        
        **Technology Stack**:
        - Azure AI Foundry
        - GPT-4o-mini
        - Python + Streamlit
        - SQLite Database
        - Yahoo Finance API
        """)
        
        st.markdown("### 📄 Disclaimer")
        
        st.warning("""
        ⚠️ **Important Notice:**
        
        This application is for informational and educational purposes only.
        
        - **Not Financial Advice**: Do not treat as investment advice
        - **Do Your Research**: Always conduct your own analysis
        - **Consult Professionals**: Seek advice from certified financial advisors
        - **Risk Disclosure**: Investments are subject to market risks
        - **No Guarantees**: Past performance doesn't guarantee future results
        
        The developers assume no liability for investment decisions made using this tool.
        """)
    
    st.markdown("---")
    
    # System info
    st.markdown("### 🖥️ System Information")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.caption(f"**Python Version**: {sys.version.split()[0]}")
    
    with col2:
        st.caption(f"**Streamlit Version**: {st.__version__}")
    
    with col3:
        st.caption(f"**Current Time**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# Footer
st.markdown("---")
st.caption("© 2026 MFunds AI | Data Management")
