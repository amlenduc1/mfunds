"""
MFunds AI - Exposure Tracker Page
Find hidden stock exposure across your portfolio
"""
import streamlit as st
from loguru import logger
from src.search_client import get_search_client
from src.analytics.azure_exposure_tracker import AzureExposureTracker
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime
from pathlib import Path

# Page config
st.set_page_config(
    page_title="MFunds AI - Exposure Tracker",
    page_icon="👁️",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Search and Exposure Tracker
@st.cache_resource
def get_search():
    return get_search_client()

@st.cache_resource
def get_exposure_tracker():
    return AzureExposureTracker()

search = get_search()
exposure_tracker = get_exposure_tracker()

# Title
st.markdown('<h1>Portfolio Exposure Tracker</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Find hidden stock-level concentration across your portfolio</p>', unsafe_allow_html=True)
st.info("**Difference from Sector Heatmap**: This shows *individual stock* exposure (e.g., 8% Infosys), while Sector Heatmap shows *sector-level* allocation (e.g., 25% IT sector).")

# Sidebar - ALL FILTERS HERE
with st.sidebar:
    st.markdown('<div class="card-header">Find Funds</div>', unsafe_allow_html=True)
    
    # Quick category filter
    quick_filter = st.radio(
        "Quick Category",
        options=["All Funds", "Large Cap", "Mid Cap", "Large & Mid Cap", "Flexi Cap", "Multi Cap", "Small Cap"],
        index=0,
        key="exposure_quick_filter",
        help="Select a popular fund category"
    )
    
    st.markdown("---")
    
    # Text search (separate from quick filter)
    search_query = st.text_input(
        "Search by Name",
        placeholder="e.g., HDFC Balanced, Axis Bluechip",
        key="exposure_search",
        help="Search for specific fund or AMC"
    )
    
    # Advanced filters (collapsible)
    with st.expander("Advanced Filters", expanded=False):
        # Category filter
        categories = ["All"] + search.get_categories()
        selected_category = st.selectbox(
            "Detailed Category", 
            categories, 
            key="exposure_category",
            help="Filter by specific fund category"
        )
        
        # AMC filter
        amcs = ["All"] + search.get_amcs()
        selected_amc = st.selectbox(
            "Asset Management Company",
            amcs, 
            key="exposure_amc",
            help="Filter by fund house"
        )
    
    st.markdown("---")
    
    # Show what's currently filtering
    st.caption("**Currently Showing:**")
    if quick_filter != "All Funds":
        st.caption(f"✓ {quick_filter}")
    if search_query:
        st.caption(f"✓ Search: '{search_query}'")
    if selected_category != "All":
        st.caption(f"✓ Category: {selected_category}")
    if selected_amc != "All":
        st.caption(f"✓ AMC: {selected_amc}")
    if quick_filter == "All Funds" and not search_query and selected_category == "All" and selected_amc == "All":
        st.caption("All funds (no filters)")

# Get funds from Azure AI Search (hidden spinner)
try:
    # Priority order: Search > Category/AMC > Quick Filter > All
    if search_query:
        funds = search.search_by_name(search_query, top=2000)
    elif selected_category != "All":
        funds = search.search_by_category(selected_category, top=2000)
    elif selected_amc != "All":
        funds = search.search_by_amc(selected_amc, top=2000)
    elif quick_filter != "All Funds":
        # Map quick filter to proper search
        # Use category search for better accuracy
        if quick_filter == "Large Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Large Cap', 'category')", top=2000)
        elif quick_filter == "Mid Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Mid Cap', 'category') and not search.ismatch('Large', 'category')", top=2000)
        elif quick_filter == "Large & Mid Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Large.*Mid Cap', 'category')", top=2000)
        elif quick_filter == "Flexi Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Flexi Cap', 'category')", top=2000)
        elif quick_filter == "Multi Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Multi Cap', 'category')", top=2000)
        elif quick_filter == "Small Cap":
            funds = search.search_funds(query="*", filters="search.ismatch('Small Cap', 'category')", top=2000)
        else:
            funds = search.search_by_name(quick_filter, top=2000)
    else:
        # Get all funds (no limit for "All Funds")
        funds = search.get_all_funds(top=10000)
    
    funds = sorted(funds, key=lambda x: x.get('scheme_name', ''))
except Exception as e:
    st.error(f"❌ Error loading funds: {e}")
    st.stop()

if not funds:
    st.warning("⚠️ No funds found. Try adjusting your filters in the sidebar.")
    st.stop()

# Main area - FUND SELECTION ONLY
st.markdown("---")

# Show fund count
col1, col2 = st.columns([3, 1])
with col1:
    st.metric("📦 Available Funds", len(funds))
with col2:
    if st.button("🔄 Refresh", use_container_width=True, help="Refresh fund list"):
        st.rerun()

st.markdown("---")
st.subheader("📝 Select Your Portfolio")

# Create fund options for dropdown
fund_options = {
    f"{f['scheme_name']} ({f['amc']}) - ₹{f.get('aum', 0):.0f} Cr": f['scheme_code']
    for f in funds
}
fund_names = list(fund_options.keys())

# Multiselect for fund selection (simplified)
selected_fund_names = st.multiselect(
    "Choose up to 10 funds you hold in your portfolio:",
    options=fund_names,
    max_selections=10,
    help="Select all funds you hold to see combined stock exposure",
    placeholder="Start typing or select from dropdown..."
)

# Analyze button
if selected_fund_names:
    analyze_btn = st.button(
        "🔍 Analyze Stock Exposure", 
        type="primary", 
        use_container_width=True,
        help="Calculate stock-level concentration across selected funds"
    )
else:
    st.info("👆 Select at least one fund to analyze stock exposure")
    st.stop()

st.markdown("---")

# Analysis section
if analyze_btn and selected_fund_names:
    selected_fund_codes = [fund_options[name] for name in selected_fund_names]
    
    with st.spinner("Analyzing stock exposure across your portfolio..."):
        try:
            # Get concentration metrics
            metrics = exposure_tracker.calculate_concentration_metrics(selected_fund_codes)
            
            # Get stock exposure
            exposure_df = exposure_tracker.get_total_stock_exposure(
                selected_fund_codes, 
                min_exposure=0.5
            )
            
            if exposure_df.empty:
                st.warning("⚠️ No stock holdings data available for selected funds")
                st.info("This could mean holdings data hasn't been indexed yet. The sample data includes 500 funds with holdings.")
                st.stop()
            
            # Calculate concentration level
            top_10_exposure = metrics['top_10_exposure']
            
            if top_10_exposure > 50:
                concentration_level = "High"
                concentration_color = "error"
            elif top_10_exposure > 35:
                concentration_level = "Medium"
                concentration_color = "warning"
            else:
                concentration_level = "Low"
                concentration_color = "success"
            
            # Calculate concentration level
            top_10_exposure = metrics['top_10_exposure']
            
            if top_10_exposure > 50:
                concentration_level = "High"
                concentration_color = "error"
            elif top_10_exposure > 35:
                concentration_level = "Medium"
                concentration_color = "warning"
            else:
                concentration_level = "Low"
                concentration_color = "success"
            
            # Display key metrics
            st.markdown("## 📊 Stock Exposure Analysis")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if concentration_color == "error":
                    st.metric("Top 10 Exposure", f"{top_10_exposure:.1f}%", 
                             delta="High Concentration", delta_color="inverse")
                elif concentration_color == "warning":
                    st.metric("Top 10 Exposure", f"{top_10_exposure:.1f}%", 
                             delta="Medium", delta_color="off")
                else:
                    st.metric("Top 10 Exposure", f"{top_10_exposure:.1f}%", 
                             delta="Well Diversified", delta_color="normal")
            
            with col2:
                st.metric("Unique Stocks", metrics['unique_stocks'],
                         help="Total unique stocks across all selected funds")
            
            with col3:
                st.metric("Effective Stocks", metrics['effective_stocks'],
                         help="Effective number considering concentration")
            
            # Concentration level indicator
            if concentration_level == "High":
                st.error("🔴 **High Concentration Risk** - Your portfolio is concentrated in few stocks")
            elif concentration_level == "Medium":
                st.warning("🟡 **Medium Concentration** - Some concentration in top stocks")
            else:
                st.success("🟢 **Good Diversification** - Well spread across many stocks")
            
            st.markdown("---")
            
            st.markdown("---")
            
            # Visualizations
            col1, col2 = st.columns([2, 1])
            
            with col1:
                # Bar chart - Top 20 stocks
                st.markdown("### 📊 Top 20 Stock Exposures")
                
                top_20_df = exposure_df.head(20)
                stocks = top_20_df['stock'].tolist()
                exposures = top_20_df['total_exposure'].tolist()
                
                # Color based on concentration
                colors = ['red' if e > 8 else 'orange' if e > 5 else 'lightblue' for e in exposures]
                
                fig = go.Figure(data=[
                    go.Bar(
                        x=stocks,
                        y=exposures,
                        text=[f"{e:.1f}%" for e in exposures],
                        textposition='auto',
                        marker_color=colors,
                        hovertemplate='<b>%{x}</b><br>Exposure: %{y:.2f}%<extra></extra>'
                    )
                ])
                fig.update_layout(
                    xaxis_title="Stock",
                    yaxis_title="Exposure (%)",
                    height=400,
                    xaxis={'tickangle': -45}
                )
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                # Concentration gauge
                st.markdown("### 🎯 Concentration Level")
                
                fig = go.Figure(go.Indicator(
                    mode="gauge+number",
                    value=top_10_exposure,
                    title={'text': "Top 10 Exposure %"},
                    gauge={
                        'axis': {'range': [0, 100]},
                        'bar': {'color': "darkblue"},
                        'steps': [
                            {'range': [0, 35], 'color': "lightgreen"},
                            {'range': [35, 50], 'color': "yellow"},
                            {'range': [50, 100], 'color': "red"}
                        ],
                        'threshold': {
                            'line': {'color': "red", 'width': 4},
                            'thickness': 0.75,
                            'value': 50
                        }
                    }
                ))
                fig.update_layout(height=300)
                st.plotly_chart(fig, use_container_width=True)
                
                # Additional metrics
                st.metric("Top 20 Exposure", f"{metrics['top_20_exposure']:.1f}%")
                st.metric("Concentration", concentration_level)
            
            st.markdown("---")
            
            # Detailed stock table
            st.markdown("### 📋 Detailed Stock Exposure")
            
            # Create table with enhanced data
            top_50_df = exposure_df.head(50).copy()
            top_50_df['Exposure Level'] = top_50_df['total_exposure'].apply(
                lambda x: "🔴 High" if x > 5 else "🟡 Medium" if x > 3 else "🟢 Normal"
            )
            top_50_df['Sector'] = top_50_df['sector']
            top_50_df['Funds Holding'] = top_50_df['num_funds']
            
            display_df = top_50_df[[
                'stock', 'total_exposure', 'num_funds', 'Sector', 'Exposure Level'
            ]].copy()
            display_df.columns = ['Stock Name', 'Total Exposure (%)', 'Funds Holding', 'Sector', 'Risk Level']
            display_df['Total Exposure (%)'] = display_df['Total Exposure (%)'].apply(lambda x: f"{x:.2f}%")
            
            st.dataframe(display_df, use_container_width=True, hide_index=True)
            
            # Download button
            csv = display_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Exposure Data",
                data=csv,
                file_name=f"stock_exposure_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
            
            st.markdown("---")
            
            # Recommendations
            st.markdown("### 💡 Recommendations")
            
            if concentration_level == "High":
                st.error("""
                ⚠️ **High Concentration Detected**
                
                Your portfolio has high concentration in a few stocks (Top 10 > 50%):
                
                **Risks:**
                - High volatility if top stocks decline
                - Limited true diversification
                - Company-specific risks magnified
                
                **Actions to Consider:**
                - Add funds with different stock holdings
                - Reduce allocation to funds with similar top holdings
                - Consider index funds for broader market exposure
                """)
            elif concentration_level == "Medium":
                st.warning("""
                ℹ️ **Moderate Concentration**
                
                Your portfolio has some concentration in top stocks (Top 10: 35-50%):
                
                **Recommendations:**
                - Monitor top holdings regularly
                - Ensure concentration aligns with investment strategy
                - Consider adding funds with complementary holdings
                - Review if specific sectors are over-represented
                """)
            else:
                st.success("""
                ✅ **Good Diversification**
                
                Your portfolio is well diversified (Top 10 < 35%):
                
                **Strengths:**
                - Low concentration risk
                - Broad market exposure
                - Better risk management
                
                **Maintenance:**
                - Review quarterly as holdings change
                - Rebalance if concentration increases
                - Continue monitoring for hidden overlaps
                """)
        
        except Exception as e:
            st.error(f"❌ Error analyzing exposure: {e}")
            logger.error(f"Exposure analysis error: {e}", exc_info=True)

elif analyze_btn and not selected_fund_names:
    st.warning("⚠️ Please select at least one fund to analyze")

# Information section
if not analyze_btn or not selected_fund_names:
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 Why Track Stock Exposure?
        
        **Hidden exposure is a common portfolio problem:**
        
        - **Multiple funds** may hold the same stocks
        - **Looks diversified** but isn't really
        - **Concentration risk** in specific companies
        - **Amplified losses** if those stocks decline
        
        **Example:**
        If you hold 5 different mutual funds, they might all have significant exposure to the same top 10-15 stocks like Reliance, HDFC Bank, Infosys, etc. This creates hidden concentration risk.
        """)
        
        st.markdown("""
        ### 📊 Understanding Metrics
        
        **Top 10 Exposure:**
        - Combined % of your top 10 stocks
        - <35%: Good diversification ✅
        - 35-50%: Moderate concentration ⚠️
        - >50%: High concentration ❌
        
        **Effective Stocks:**
        - Accounts for concentration
        - Higher number = better diversification
        """)
    
    with col2:
        st.markdown("""
        ### ⚠️ Common Issues
        
        **1. Top Stock Overlap**
        - Many equity funds hold same large caps
        - Reliance, HDFC Bank, TCS appear frequently
        - Creates concentrated exposure
        
        **2. Sector Overlap**
        - Multiple funds in same sector
        - Magnifies sector-specific risks
        - Reduces diversification benefits
        
        **3. AMC Overlap**
        - Same AMC's funds often have similar holdings
        - Portfolio manager style bias
        - Consider funds from different AMCs
        """)
        
        st.markdown("""
        ### 💡 Best Practices
        
        - **Diversify across AMCs**: Different fund houses
        - **Mix fund types**: Large cap + Mid cap + Multi cap
        - **Check holdings**: Review top 10 holdings before investing
        - **Review quarterly**: Holdings change over time
        - **Use overlap tools**: Check our Overlap Analyzer page
        """)

# Footer
st.markdown("---")
st.caption(f"© 2026 MFunds AI | Exposure data based on latest holdings")
