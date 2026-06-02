"""
MFunds AI - Sector Heatmap Page
Visualize sector exposure across multiple funds
"""
import streamlit as st
from loguru import logger
from src.search_client import get_search_client
from src.analytics.azure_sector_analyzer import AzureSectorAnalyzer
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime
from pathlib import Path

# Page config
st.set_page_config(
    page_title="MFunds AI - Sector Heatmap",
    page_icon="📊",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Search and Sector Analyzer
@st.cache_resource
def get_search():
    return get_search_client()

@st.cache_resource
def get_sector_analyzer():
    return AzureSectorAnalyzer()

search = get_search()
sector_analyzer = get_sector_analyzer()

# Title
st.markdown('<h1>Sector Exposure Heatmap</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Visualize sector concentration across your portfolio</p>', unsafe_allow_html=True)

# Sidebar - ALL FILTERS HERE
with st.sidebar:
    st.markdown('<div class="card-header">Find Funds</div>', unsafe_allow_html=True)
    
    # Quick category filter
    quick_filter = st.radio(
        "Quick Category",
        options=["All Funds", "Large Cap", "Mid Cap", "Large & Mid Cap", "Flexi Cap", "Multi Cap", "Small Cap"],
        index=0,
        key="sector_quick_filter",
        help="Select a popular fund category"
    )
    
    st.markdown("---")
    
    # Text search (separate from quick filter)
    search_query = st.text_input(
        "Search by Name",
        placeholder="e.g., HDFC Balanced, Axis Bluechip",
        key="sector_search",
        help="Search for specific fund or AMC"
    )
    
# Advanced filters (collapsible)
    with st.expander("Advanced Filters", expanded=False):
        # Category filter
        categories = ["All"] + search.get_categories()
        selected_category = st.selectbox(
            "Detailed Category", 
            categories, 
            key="sector_category",
            help="Filter by specific fund category"
        )
        
        # AMC filter
        amcs = ["All"] + search.get_amcs()
        selected_amc = st.selectbox(
            "Asset Management Company",
            amcs, 
            key="sector_amc",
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
st.subheader("📝 Select Funds to Analyze")

# Create fund options for dropdown
fund_options = {
    f"{f['scheme_name']} ({f['amc']}) - ₹{f.get('aum', 0):.0f} Cr": f['scheme_code']
    for f in funds
}
fund_names = list(fund_options.keys())

# Multiselect for fund selection (simplified - no complex state management)
selected_fund_names = st.multiselect(
    "Choose 1 to 5 funds from the list below:",
    options=fund_names,
    max_selections=5,
    help="Select multiple funds to see their combined sector exposure",
    placeholder="Start typing or select from dropdown..."
)

# Analyze button
if selected_fund_names:
    analyze_btn = st.button(
        "🔍 Analyze Sector Exposure", 
        type="primary", 
        use_container_width=True,
        help=f"Analyze sector exposure for {len(selected_fund_names)} selected fund(s)"
    )
else:
    st.info("👆 Select at least 1 fund from the dropdown above to begin analysis")
    analyze_btn = False

st.markdown("---")

# Analysis section
if analyze_btn and selected_fund_names:
    selected_fund_codes = [fund_options[name] for name in selected_fund_names]
    
    with st.spinner("Analyzing sector exposure from Azure Search holdings data..."):
        try:
            # Get portfolio sector exposure using Azure Search
            exposure_df = sector_analyzer.get_portfolio_sector_exposure(selected_fund_codes)
            
            if exposure_df.empty:
                st.warning("⚠️ No sector data available for selected funds")
                st.info("💡 Make sure holdings data has been ingested into Azure Search")
                st.stop()
            
            # Convert to dictionary
            sector_data = dict(zip(exposure_df['sector'], exposure_df['exposure_percentage']))
            
            # Identify concentration risk
            risk_analysis = sector_analyzer.identify_concentration_risk(selected_fund_codes)
            risk_level = risk_analysis.get('risk_level', 'Unknown')
            recommendation = risk_analysis.get('recommendation', 'No specific recommendations')
            
            if not sector_data:
                st.warning("⚠️ No sector data available for selected funds")
                st.stop()
            
            # Display key metrics
            st.markdown("## 📊 Sector Exposure Analysis")
            
            # Risk level indicator
            if risk_level == 'Low':
                st.success("🟢 **Low Concentration Risk** - Well diversified across sectors")
            elif risk_level == 'Medium':
                st.warning("🟡 **Medium Concentration Risk** - Some sector concentration detected")
            else:
                st.error("🔴 **High Concentration Risk** - Over-concentrated in specific sectors")
            
            st.markdown("---")
            
            # Visualizations
            col1, col2 = st.columns([3, 2])
            
            with col1:
                # Horizontal bar chart
                st.markdown("### 📊 Sector Allocation")
                
                # Sort by exposure
                sorted_sectors = sorted(sector_data.items(), key=lambda x: x[1], reverse=True)
                sectors = [s[0] for s in sorted_sectors]
                exposures = [s[1] for s in sorted_sectors]
                
                # Color based on concentration
                colors = ['red' if e > 25 else 'orange' if e > 15 else 'lightblue' for e in exposures]
                
                fig = go.Figure(data=[
                    go.Bar(
                        x=exposures,
                        y=sectors,
                        orientation='h',
                        text=[f"{e:.1f}%" for e in exposures],
                        textposition='auto',
                        marker_color=colors
                    )
                ])
                fig.update_layout(
                    xaxis_title="Exposure (%)",
                    yaxis_title="Sector",
                    height=max(400, len(sectors) * 40),
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                # Pie chart
                st.markdown("### 🥧 Sector Distribution")
                
                # Take top 10 sectors for pie chart
                top_sectors = dict(sorted_sectors[:10])
                if len(sorted_sectors) > 10:
                    others_sum = sum([s[1] for s in sorted_sectors[10:]])
                    top_sectors['Others'] = others_sum
                
                fig = px.pie(
                    values=list(top_sectors.values()),
                    names=list(top_sectors.keys()),
                    hole=0.4
                )
                fig.update_traces(textposition='inside', textinfo='percent+label')
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
                
                # Concentration metrics
                st.markdown("### 📈 Key Metrics")
                
                top_3_exposure = sum(sorted(exposures, reverse=True)[:3])
                st.metric("Top 3 Sectors", f"{top_3_exposure:.1f}%", 
                         help="Combined exposure of top 3 sectors")
                
                num_significant_sectors = len([e for e in exposures if e > 5])
                st.metric("Significant Sectors", num_significant_sectors,
                         help="Sectors with >5% exposure")
                
                max_exposure = max(exposures)
                st.metric("Max Sector Exposure", f"{max_exposure:.1f}%",
                         help="Highest single sector exposure")
            
            st.markdown("---")
            
            # Data table
            st.markdown("### 📋 Detailed Sector Breakdown")
            
            table_data = []
            for sector, exposure in sorted_sectors:
                # Determine risk level
                if exposure > 25:
                    risk = "🔴 High"
                elif exposure > 15:
                    risk = "🟡 Medium"
                else:
                    risk = "🟢 Low"
                
                table_data.append({
                    "Sector": sector,
                    "Exposure (%)": f"{exposure:.2f}%",
                    "Risk Level": risk
                })
            
            df_table = pd.DataFrame(table_data)
            st.dataframe(df_table, use_container_width=True, hide_index=True)
            
            # Download button
            csv = df_table.to_csv(index=False)
            st.download_button(
                label="📥 Download Sector Data as CSV",
                data=csv,
                file_name=f"sector_exposure_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
            
            st.markdown("---")
            
            # Recommendations
            st.markdown("### 💡 Recommendations")
            
            if risk_level == 'Low':
                st.success(f"""
                ✅ Your portfolio has good sector diversification!
                
                {recommendation}
                
                - No single sector is over-concentrated
                - Continue monitoring as holdings change
                - Consider rebalancing if sector exposure changes significantly
                """)
            elif risk_level == 'Medium':
                st.warning(f"""
                ⚠️ Some sector concentration detected:
                
                {recommendation}
                
                - Monitor top sectors for over-exposure
                - Consider adding funds from under-represented sectors
                - Review if concentration aligns with your investment thesis
                """)
            elif risk_level == 'High':
                st.error(f"""
                🔴 High sector concentration risk:
                
                {recommendation}
                
                - One or more sectors are over-represented
                - Consider reducing exposure to concentrated sectors
                - Diversify into funds with different sector allocations
                - This concentration may increase portfolio volatility
                """)
            else:
                st.info(recommendation)
        
        except Exception as e:
            st.error(f"❌ Error analyzing sectors: {e}")
            logger.error(f"Sector analysis error: {e}", exc_info=True)

elif analyze_btn and not selected_fund_names:
    st.warning("⚠️ Please select at least one fund to analyze")

# Information section
if not analyze_btn or not selected_fund_names:
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 Why Track Sector Exposure?
        
        **Understanding sector concentration helps you:**
        
        - **Identify Risks**: Over-exposure to a single sector increases risk
        - **Better Diversification**: Spread investments across sectors
        - **Market Cycles**: Different sectors perform at different times
        - **Informed Decisions**: Know where your money is invested
        """)
        
        st.markdown("""
        ### 📊 Common Sectors
        
        - **Financial Services**: Banks, NBFCs, Insurance
        - **Technology**: IT services, Software
        - **Healthcare**: Pharma, Hospitals
        - **Consumer Goods**: FMCG, Retail
        - **Energy**: Oil & Gas, Power
        - **Industrial**: Manufacturing, Infrastructure
        """)
    
    with col2:
        st.markdown("""
        ### ⚠️ Risk Levels Explained
        
        **🟢 Low Risk (<15% per sector):**
        - Well diversified
        - Lower volatility
        - Better risk management
        
        **🟡 Medium Risk (15-25%):**
        - Some concentration
        - Moderate sector risk
        - Monitor regularly
        
        **🔴 High Risk (>25%):**
        - Over-concentrated
        - High sector risk
        - Consider rebalancing
        """)
        
        st.markdown("""
        ### 💡 Pro Tips
        
        - **Don't over-diversify**: 10-12 sectors is optimal
        - **Align with goals**: Tech-heavy okay for long-term growth
        - **Review quarterly**: Sector allocations change over time
        - **Market cycles matter**: Some sectors outperform in specific phases
        """)

# Footer
st.markdown("---")
st.caption(f"© 2026 MFunds AI | Sector data as of latest holdings update")
