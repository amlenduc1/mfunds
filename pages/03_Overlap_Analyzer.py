"""
MFunds AI - Overlap Analyzer Page
Analyzes portfolio overlap between mutual funds
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from src.analytics.overlap_engine import OverlapEngine
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Overlap Analyzer",
    page_icon="🔄",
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

# Title
st.title("🔄 Portfolio Overlap Analyzer")
st.markdown("### Identify Common Holdings Between Funds - Powered by Azure AI Search")
st.markdown("---")

# Sidebar for search and filters
with st.sidebar:
    st.markdown("### 🔍 Search & Filter")
    
    search_query = st.text_input("Search funds", placeholder="e.g., HDFC, Axis", key="overlap_search")
    
    categories = ["All"] + search.get_categories()
    selected_category = st.selectbox("Category", categories, key="overlap_category")
    
    amcs = ["All"] + search.get_amcs()
    selected_amc = st.selectbox("AMC", amcs, key="overlap_amc")
    
    sort_by = st.selectbox(
        "Sort by",
        ["Name", "AUM (Highest)", "1Y Return", "Expense Ratio (Lowest)"],
        key="overlap_sort"
    )

# Get funds from Azure AI Search
with st.spinner("Loading funds from Azure AI Search..."):
    try:
        if search_query:
            funds = search.search_by_name(search_query, top=200)
        elif selected_category != "All":
            funds = search.search_by_category(selected_category, top=200)
        elif selected_amc != "All":
            funds = search.search_by_amc(selected_amc, top=200)
        else:
            funds = search.get_all_funds(top=1000)
        
        # Apply sorting
        if sort_by == "AUM (Highest)":
            funds = sorted(funds, key=lambda x: x.get('aum', 0) or 0, reverse=True)
        elif sort_by == "1Y Return":
            funds = sorted(funds, key=lambda x: x.get('return_1y', 0) or 0, reverse=True)
        elif sort_by == "Expense Ratio (Lowest)":
            funds = sorted(funds, key=lambda x: x.get('expense_ratio', 100) or 100)
        else:
            funds = sorted(funds, key=lambda x: x.get('scheme_name', ''))
    except Exception as e:
        st.error(f"Error loading funds: {e}")
        st.stop()

if not funds:
    st.warning("⚠️ No funds found matching your criteria.")
    st.stop()

st.success(f"✅ Found {len(funds)} funds from Azure AI Search")

# Create fund options for dropdown
fund_options = {
    f"{f['scheme_name']} ({f['amc']}) - ₹{f.get('aum', 0):.0f} Cr": f['scheme_code']
    for f in funds
}
fund_names = list(fund_options.keys())

# Input section
st.markdown("## 📝 Select Funds to Compare")

col1, col2 = st.columns(2)

with col1:
    fund1_name = st.selectbox(
        "Select First Fund",
        options=fund_names,
        index=0,
        key="fund1"
    )

with col2:
    fund2_name = st.selectbox(
        "Select Second Fund",
        options=fund_names,
        index=min(1, len(fund_names)-1),
        key="fund2"
    )

analyze_btn = st.button("🔍 Analyze Overlap", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if analyze_btn:
    fund1_code = fund_options[fund1_name]
    fund2_code = fund_options[fund2_name]
    
    if fund1_code == fund2_code:
        st.error("⚠️ Please select two different funds")
        st.stop()
    
    with st.spinner("Analyzing overlap..."):
        try:
            # Get fund details from search
            fund1_info = search.get_fund_by_code(fund1_code)
            fund2_info = search.get_fund_by_code(fund2_code)
            
            # Get scheme IDs from database for overlap calculation
            from src.database.models import MutualFundScheme
            scheme1 = db.session.query(MutualFundScheme).filter_by(scheme_code=fund1_code).first()
            scheme2 = db.session.query(MutualFundScheme).filter_by(scheme_code=fund2_code).first()
            
            if not scheme1 or not scheme2:
                st.warning("⚠️ Holdings data not available in database for detailed analysis")
                st.info("Showing available data from Azure AI Search:")
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**{fund1_info['scheme_name']}**")
                    st.text(fund1_info.get('holdings_text', 'No holdings data'))
                with col2:
                    st.markdown(f"**{fund2_info['scheme_name']}**")
                    st.text(fund2_info.get('holdings_text', 'No holdings data'))
                st.stop()
            
            # Calculate overlap using analytics engine
            overlap_engine = OverlapEngine(db.session)
            result = overlap_engine.calculate_overlap(scheme1.id, scheme2.id)
            
            # Check for errors
            if 'error' in result:
                st.error(f"❌ Error calculating overlap: {result['error']}")
                st.stop()
            
            # Display key metrics
            st.markdown("## 📊 Overlap Analysis Results")
            
            col1, col2, col3 = st.columns(3)
            
            overlap_pct = result.get('overlap_percentage', 0)
            common_count = result.get('common_holdings_count', 0)
            
            # Calculate diversification score (inverse of overlap)
            diversification_score = 100 - overlap_pct
            
            with col1:
                # Color code based on overlap level
                if overlap_pct > 60:
                    delta_color = "inverse"
                    st.metric(
                        label="Overlap Percentage",
                        value=f"{overlap_pct:.1f}%",
                        delta="Too High",
                        delta_color=delta_color,
                        help="Percentage of common holdings"
                    )
                elif overlap_pct > 40:
                    st.metric(
                        label="Overlap Percentage",
                        value=f"{overlap_pct:.1f}%",
                        delta="Moderate",
                        help="Percentage of common holdings"
                    )
                else:
                    st.metric(
                        label="Overlap Percentage",
                        value=f"{overlap_pct:.1f}%",
                        delta="Good",
                        delta_color="normal",
                        help="Percentage of common holdings"
                    )
            
            with col2:
                st.metric(
                    label="Common Holdings",
                    value=common_count,
                    help="Number of common stocks"
                )
            
            with col3:
                st.metric(
                    label="Diversification Score",
                    value=f"{diversification_score:.1f}%",
                    help="How diversified these two funds are"
                )
            
            # Interpretation
            st.markdown("### 🎯 Interpretation")
            
            if overlap_pct > 60:
                st.error("""
                **🔴 High Overlap Detected**
                
                These funds have significant overlap (>60%). Holding both funds may result in:
                - Reduced diversification
                - Duplicate exposure to same stocks
                - Higher risk concentration
                
                **Recommendation**: Consider replacing one fund with a different category or AMC.
                """)
            elif overlap_pct > 40:
                st.warning("""
                **🟡 Moderate Overlap**
                
                These funds have moderate overlap (40-60%). This is acceptable but be aware:
                - Some diversification benefit is reduced
                - Monitor for concentration risk
                
                **Recommendation**: This combination is okay, but consider lower overlap options for better diversification.
                """)
            else:
                st.success("""
                **🟢 Good Diversification**
                
                These funds have low overlap (<40%). This is ideal for:
                - Better portfolio diversification
                - Reduced concentration risk
                - Broader market exposure
                
                **Recommendation**: This is a good fund combination!
                """)
            
            st.markdown("---")
            
            # Common holdings list
            if result.get('common_holdings'):
                st.markdown("### 📋 Common Holdings")
                
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.markdown(f"**{common_count} stocks are common between these funds:**")
                
                with col2:
                    # Create gauge chart for overlap
                    fig = go.Figure(go.Indicator(
                        mode="gauge+number",
                        value=overlap_pct,
                        title={'text': "Overlap %"},
                        gauge={
                            'axis': {'range': [0, 100]},
                            'bar': {'color': "darkblue"},
                            'steps': [
                                {'range': [0, 40], 'color': "lightgreen"},
                                {'range': [40, 60], 'color': "yellow"},
                                {'range': [60, 100], 'color': "red"}
                            ],
                            'threshold': {
                                'line': {'color': "red", 'width': 4},
                                'thickness': 0.75,
                                'value': 60
                            }
                        }
                    ))
                    fig.update_layout(height=250, margin=dict(l=20, r=20, t=50, b=20))
                    st.plotly_chart(fig, use_container_width=True)
                
                # Display common holdings
                common_stocks = result.get('common_holdings', [])
                
                # Show first 20, truncate if more
                display_count = min(20, len(common_stocks))
                
                cols = st.columns(3)
                for i, stock in enumerate(common_stocks[:display_count]):
                    with cols[i % 3]:
                        st.markdown(f"- {stock}")
                
                if len(common_stocks) > 20:
                    st.info(f"ℹ️ Showing {display_count} of {len(common_stocks)} common holdings")
            else:
                st.info("ℹ️ No common holdings found between these funds")
            
            st.markdown("---")
            
            # Holdings summary
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown(f"### {fund1_name.split('(')[0]}")
                st.metric("Total Holdings", result.get('fund1_holdings_count', 'N/A'))
            
            with col2:
                st.markdown(f"### {fund2_name.split('(')[0]}")
                st.metric("Total Holdings", result.get('fund2_holdings_count', 'N/A'))
        
        except Exception as e:
            st.error(f"❌ Error analyzing overlap: {e}")
            logger.error(f"Overlap analysis error: {e}", exc_info=True)

# Information section
if not analyze_btn or 'result' not in locals():
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 Why Check Overlap?
        
        **Portfolio overlap analysis helps you:**
        
        - **Avoid Duplication**: Ensure you're not buying the same stocks through different funds
        - **True Diversification**: Build a genuinely diversified portfolio
        - **Reduce Risk**: Avoid concentration in specific stocks or sectors
        - **Optimize Returns**: Get broader market exposure
        """)
    
    with col2:
        st.markdown("""
        ### 📊 Understanding the Metrics
        
        **Overlap Percentage:**
        - 0-40%: Good diversification ✅
        - 40-60%: Moderate overlap ⚠️
        - 60-100%: High overlap, avoid ❌
        
        **Common Holdings:**
        - Number of stocks held by both funds
        
        **Diversification Score:**
        - Higher is better (100 - overlap %)
        """)

# Footer
st.markdown("---")
st.caption(f"© 2026 MFunds AI | Overlap data updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
