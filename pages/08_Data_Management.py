"""
MFunds AI - Data Management Page
View status, update data, and manage the Azure AI Search index
"""
import streamlit as st
from loguru import logger
from src.search_client import AzureSearchClient
from datetime import datetime
import subprocess
import sys

# Page config
st.set_page_config(
    page_title="MFunds AI - Data Management",
    page_icon="📂",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

@st.cache_resource
def get_search():
    return AzureSearchClient()

search = get_search()

# Title
st.markdown('<h1>Data Management</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Manage Your Mutual Fund Database</p>', unsafe_allow_html=True)
st.markdown("<hr>", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["Status", "Update Data", "Settings"])

# Tab 1: Status
with tab1:
    st.markdown("## Azure AI Search Index Status")

    try:
        all_funds = search.get_all_funds(top=5000)
        total = len(all_funds)
        categories = sorted(set(f.get("category", "Unknown") for f in all_funds if f.get("category")))
        amcs = sorted(set(f.get("amc", "Unknown") for f in all_funds if f.get("amc")))
        funds_with_holdings = sum(1 for f in all_funds if f.get("holdings_text"))

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Funds in Index", f"{total:,}", help="Total fund documents in Azure AI Search")
        with col2:
            st.metric("Fund Categories", f"{len(categories):,}")
        with col3:
            st.metric("Fund Houses (AMCs)", f"{len(amcs):,}")
        with col4:
            st.metric("Funds with Holdings", f"{funds_with_holdings:,}")

        st.markdown("---")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### Data Completeness")
            holdings_pct = (funds_with_holdings / total * 100) if total > 0 else 0
            st.progress(holdings_pct / 100)
            st.caption(f"{holdings_pct:.1f}% of funds have holdings data")

            st.markdown("### Top Categories")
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
            st.markdown("### Top AMCs")
            if amcs:
                st.write(f"**{len(amcs)}** AMCs in index")
                with st.expander("View all AMCs"):
                    for i, amc in enumerate(amcs[:20], 1):
                        st.caption(f"{i}. {amc}")
                    if len(amcs) > 20:
                        st.caption(f"... and {len(amcs) - 20} more")
            else:
                st.info("No AMC data available")

            st.markdown("### Data Store")
            st.info("""
            **Type:** Azure AI Search

            **Index:** mfunds-holdings

            **Last Updated:** Use the Update Data tab to refresh
            """)

    except Exception as e:
        st.error(f"Could not load index stats: {e}")
        logger.error(f"Data Management stats error: {e}")

# Tab 2: Update Data
with tab2:
    st.markdown("## Update Fund Data")

    st.info("""
    **Data Refresh Pipeline:**
    - Fetches latest NAV data from AMFI India
    - Updates AUM and holdings in Azure AI Search
    - Ensure `.env.azure` is configured with valid credentials
    """)

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### NAV Update")
        if st.button("Update NAV Data", type="primary", use_container_width=True):
            with st.spinner("Fetching latest NAV data from AMFI..."):
                try:
                    result = subprocess.run(
                        [sys.executable, "scripts/update_nav_in_azure.py"],
                        capture_output=True, text=True
                    )
                    if result.returncode == 0:
                        st.success("NAV data updated successfully")
                        st.text_area("Output:", result.stdout, height=150)
                        st.rerun()
                    else:
                        st.error("NAV update failed")
                        st.text_area("Error:", result.stderr, height=150)
                except Exception as e:
                    st.error(f"Error: {e}")

    with col2:
        st.markdown("### AUM Update")
        if st.button("Update AUM Data", type="primary", use_container_width=True):
            with st.spinner("Fetching AUM data from AMFI..."):
                try:
                    result = subprocess.run(
                        [sys.executable, "scripts/update_aum_data.py"],
                        capture_output=True, text=True
                    )
                    if result.returncode == 0:
                        st.success("AUM data updated successfully")
                        st.text_area("Output:", result.stdout, height=150)
                        st.rerun()
                    else:
                        st.error("AUM update failed")
                        st.text_area("Error:", result.stderr, height=150)
                except Exception as e:
                    st.error(f"Error: {e}")

# Tab 3: Settings
with tab3:
    st.markdown("## Settings & About")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Azure AI Configuration")
        st.info("""
        **Platform:** Microsoft Azure AI Foundry

        **Chat Model:** GPT-4o-mini

        **Embeddings:** text-embedding-3-small

        **Vector DB:** Azure AI Search

        Configuration file: `.env.azure`
        """)

    with col2:
        st.markdown("### About MFunds AI")
        st.info("""
        **MFunds AI** — Intelligent Mutual Fund Advisor

        **Version:** 2.0

        **Technology Stack:**
        - Azure AI Foundry & GPT-4o-mini
        - Azure AI Search (Vector DB)
        - Python + Streamlit + Plotly
        - AMFI & Yahoo Finance data sources
        """)

        st.markdown("### Disclaimer")
        st.warning("""
        This application is for informational and educational purposes only.
        Not financial advice. Always conduct your own analysis and consult
        a certified financial advisor. Investments are subject to market risks.
        """)

    st.markdown("---")
    st.markdown("### System Information")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.caption(f"**Python:** {sys.version.split()[0]}")
    with col2:
        st.caption(f"**Streamlit:** {st.__version__}")
    with col3:
        st.caption(f"**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

st.markdown("---")
st.caption("© 2026 MFunds AI | Data Management")
