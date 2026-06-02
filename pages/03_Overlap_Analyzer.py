"""
MFunds AI - Overlap Analyzer Page
Analyzes portfolio overlap between mutual funds
"""
import streamlit as st
from loguru import logger
from src.search_client import get_search_client
from src.analytics.azure_overlap_engine import AzureOverlapEngine
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from pathlib import Path

# Page config
st.set_page_config(
    page_title="MFunds AI - Overlap Analyzer",
    page_icon="🔄",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Search and Overlap Engine
@st.cache_resource
def get_search():
    return get_search_client()

@st.cache_resource
def get_overlap_engine():
    return AzureOverlapEngine()

search = get_search()
overlap_engine = get_overlap_engine()

# Title
st.markdown('<h1>Portfolio Overlap Analyzer</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Identify common holdings between mutual funds</p>', unsafe_allow_html=True)

# Sidebar - ALL FILTERS HERE
with st.sidebar:
    st.markdown('<div class="card-header">Find Funds</div>', unsafe_allow_html=True)
    
    # Quick category filter
    quick_filter = st.radio(
        "Quick Category",
        options=["All Funds", "Large Cap", "Mid Cap", "Large & Mid Cap", "Flexi Cap", "Multi Cap", "Small Cap"],
        index=0,
        key="overlap_quick_filter",
        help="Select a popular fund category"
    )
    
    st.markdown("---")
    
    # Text search (separate from quick filter)
    search_query = st.text_input(
        "Search by Name",
        placeholder="e.g., HDFC Balanced, Axis Bluechip",
        key="overlap_search",
        help="Search for specific fund or AMC"
    )
    
    # Advanced filters (collapsible)
    with st.expander("Advanced Filters", expanded=False):
        # Category filter
        categories = ["All"] + search.get_categories()
        selected_category = st.selectbox(
            "Detailed Category", 
            categories, 
            key="overlap_category",
            help="Filter by specific fund category"
        )
        
        # AMC filter
        amcs = ["All"] + search.get_amcs()
        selected_amc = st.selectbox(
            "Asset Management Company",
            amcs, 
            key="overlap_amc",
            help="Filter by fund house"
        )
        
        # Sort option
        sort_by = st.selectbox(
            "Sort By",
            ["Name", "AUM (Highest)", "1Y Return", "Expense Ratio (Lowest)"],
            key="overlap_sort",
            help="Sort funds by different metrics"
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
    st.warning("No funds found. Try adjusting your filters in the sidebar.")
    st.stop()

# Main area - FUND SELECTION ONLY
st.markdown("<hr>", unsafe_allow_html=True)

# Show fund count
st.metric("Available Funds", len(funds))

st.markdown("<hr>", unsafe_allow_html=True)
st.markdown("## Select Two Funds to Compare")

# Create fund options for dropdown
fund_options = {
    f"{f['scheme_name']} ({f['amc']}) - ₹{f.get('aum', 0):.0f} Cr": f['scheme_code']
    for f in funds
}
fund_names = list(fund_options.keys())

col1, col2 = st.columns(2)

with col1:
    fund1_name = st.selectbox(
        "First Fund",
        options=fund_names,
        index=0,
        key="fund1",
        help="Select the first fund for comparison"
    )

with col2:
    fund2_name = st.selectbox(
        "Second Fund",
        options=fund_names,
        index=min(1, len(fund_names)-1),
        key="fund2",
        help="Select the second fund for comparison"
    )

# Analyze button
analyze_btn = st.button(
    "Analyze Overlap", 
    type="primary", 
    use_container_width=True,
    help="Calculate overlap between the two selected funds"
)

st.markdown("<hr>", unsafe_allow_html=True)

# Analysis section
if analyze_btn:
    fund1_code = fund_options[fund1_name]
    fund2_code = fund_options[fund2_name]
    
    if fund1_code == fund2_code:
        st.error("Please select two different funds")
        st.stop()
    
    with st.spinner("Analyzing overlap from Azure Search holdings data..."):
        try:
            # Get fund details from search
            fund1_info = search.get_fund_by_code(fund1_code)
            fund2_info = search.get_fund_by_code(fund2_code)
            
            # Calculate overlap using Azure holdings data
            result = overlap_engine.calculate_overlap(fund1_code, fund2_code)
            
            # Check for errors
            if 'error' in result:
                st.error(f"Error calculating overlap: {result['error']}")
                st.info("Make sure holdings data has been ingested into Azure Search")
                st.stop()
            
            if result.get('common_count', 0) == 0:
                st.warning("No common holdings found between these funds")
                st.info(f"Fund 1 has {result.get('fund1_holdings_count', 0)} holdings")
                st.info(f"Fund 2 has {result.get('fund2_holdings_count', 0)} holdings")
                st.stop()
            
            # Display key metrics
            st.markdown("## Overlap Analysis Results")
            
            col1, col2, col3 = st.columns(3)
            
            overlap_pct = result.get('overlap_percentage', 0)
            common_count = result.get('common_count', 0)
            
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
            st.markdown("### Interpretation")
            
            if overlap_pct > 60:
                st.markdown("""
                <div class="alert alert-error">
                    <strong>High Overlap Detected</strong><br><br>
                    These funds have significant overlap (>60%). Holding both funds may result in:
                    <ul style="margin: 0.5rem 0;">
                        <li>Reduced diversification</li>
                        <li>Duplicate exposure to same stocks</li>
                        <li>Higher risk concentration</li>
                    </ul>
                    <strong>Recommendation:</strong> Consider replacing one fund with a different category or AMC.
                </div>
                """, unsafe_allow_html=True)
            elif overlap_pct > 40:
                st.markdown("""
                <div class="alert alert-warning">
                    <strong>Moderate Overlap</strong><br><br>
                    These funds have moderate overlap (40-60%). This is acceptable but be aware:
                    <ul style="margin: 0.5rem 0;">
                        <li>Some diversification benefit is reduced</li>
                        <li>Monitor for concentration risk</li>
                    </ul>
                    <strong>Recommendation:</strong> This combination is okay, but consider lower overlap options for better diversification.
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class="alert alert-success">
                    <strong>Good Diversification</strong><br><br>
                    These funds have low overlap (<40%). This is ideal for:
                    <ul style="margin: 0.5rem 0;">
                        <li>Better portfolio diversification</li>
                        <li>Reduced concentration risk</li>
                        <li>Broader market exposure</li>
                    </ul>
                    <strong>Recommendation:</strong> This is a good fund combination!
                </div>
                """, unsafe_allow_html=True)
            
            st.markdown("<hr>", unsafe_allow_html=True)
            
            # Common holdings list
            if result.get('common_holdings'):
                st.markdown("### Common Holdings")
                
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
                
                # Display common holdings table
                common_holdings = result.get('common_holdings', [])
                
                if common_holdings:
                    import pandas as pd
                    
                    # Create DataFrame for display
                    df_holdings = pd.DataFrame(common_holdings)
                    df_holdings = df_holdings[['security_name', 'sector', 'weight_fund1', 'weight_fund2', 'combined_weight']]
                    df_holdings.columns = ['Security', 'Sector', 'Weight Fund 1 (%)', 'Weight Fund 2 (%)', 'Avg Weight (%)']
                    
                    # Display top 20
                    display_count = min(20, len(df_holdings))
                    st.dataframe(
                        df_holdings.head(display_count).style.format({
                            'Weight Fund 1 (%)': '{:.2f}',
                            'Weight Fund 2 (%)': '{:.2f}',
                            'Avg Weight (%)': '{:.2f}'
                        }),
                        use_container_width=True,
                        height=400
                    )
                    
                    if len(common_holdings) > 20:
                        st.info(f"Showing top {display_count} of {len(common_holdings)} common holdings")
                    
                    st.markdown("<hr>", unsafe_allow_html=True)
                    
                    # Visualizations showing WHERE the overlap is
                    st.markdown("### Visual Breakdown of Overlap")
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        # Bar chart: Top 10 common holdings by weight
                        st.markdown("**Top 10 Common Holdings**")
                        top_10 = df_holdings.head(10)
                        
                        fig_bar = go.Figure()
                        fig_bar.add_trace(go.Bar(
                            name='Fund 1',
                            x=top_10['Weight Fund 1 (%)'],
                            y=top_10['Security'],
                            orientation='h',
                            marker_color='#1f77b4'
                        ))
                        fig_bar.add_trace(go.Bar(
                            name='Fund 2',
                            x=top_10['Weight Fund 2 (%)'],
                            y=top_10['Security'],
                            orientation='h',
                            marker_color='#ff7f0e'
                        ))
                        fig_bar.update_layout(
                            barmode='group',
                            height=400,
                            xaxis_title="Portfolio Weight (%)",
                            yaxis_title="",
                            legend=dict(x=0.7, y=0.99),
                            margin=dict(l=10, r=10, t=30, b=10)
                        )
                        st.plotly_chart(fig_bar, use_container_width=True)
                    
                    with col2:
                        # Pie chart: Sector breakdown of overlap
                        st.markdown("**Overlap by Sector**")
                        sector_data = {}
                        for holding in common_holdings:
                            sector = holding.get('sector', 'Unknown')
                            weight = holding.get('combined_weight', 0)
                            sector_data[sector] = sector_data.get(sector, 0) + weight
                        
                        fig_pie = go.Figure(data=[go.Pie(
                            labels=list(sector_data.keys()),
                            values=list(sector_data.values()),
                            hole=0.4,
                            marker=dict(colors=px.colors.qualitative.Set3)
                        )])
                        fig_pie.update_layout(
                            height=400,
                            margin=dict(l=10, r=10, t=30, b=10),
                            showlegend=True
                        )
                        st.plotly_chart(fig_pie, use_container_width=True)
                    
                    # Summary stats
                    st.markdown("### Key Insights")
                    col1, col2, col3 = st.columns(3)
                    
                    # Find largest common holding
                    largest = df_holdings.iloc[0]
                    with col1:
                        st.info(f"**Largest Common Holding**\n\n{largest['Security']}\n\n{largest['Avg Weight (%)']:.2f}% average weight")
                    
                    # Most represented sector
                    max_sector = max(sector_data.items(), key=lambda x: x[1])
                    with col2:
                        st.info(f"**Most Overlapped Sector**\n\n{max_sector[0]}\n\n{max_sector[1]:.1f}% total weight")
                    
                    # Overlap concentration
                    top_5_weight = df_holdings.head(5)['Avg Weight (%)'].sum()
                    with col3:
                        st.info(f"**Top 5 Holdings Weight**\n\n{top_5_weight:.1f}% of overlap\n\nConcentration in few stocks")
                
                else:
                    st.info("No common holdings found between these funds")
            
            st.markdown("---")
            
            # Holdings summary
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown(f"### Fund 1")
                st.metric("Total Holdings", result.get('fund1_holdings_count', 'N/A'))
                st.metric("Common Holdings Weight", f"{result.get('fund1_overlap_weight', 0):.1f}%")
            
            with col2:
                st.markdown(f"### Fund 2")
                st.metric("Total Holdings", result.get('fund2_holdings_count', 'N/A'))
                st.metric("Common Holdings Weight", f"{result.get('fund2_overlap_weight', 0):.1f}%")
            
            with col3:
                st.markdown(f"### Unique Holdings")
                st.metric("Unique to Fund 1", result.get('unique_to_fund1', 'N/A'))
                st.metric("Unique to Fund 2", result.get('unique_to_fund2', 'N/A'))
        
        except Exception as e:
            st.error(f"Error analyzing overlap: {e}")
            logger.error(f"Overlap analysis error: {e}", exc_info=True)

# Information section
if not analyze_btn or 'result' not in locals():
    st.markdown("<hr>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        <div class="card">
            <div class="card-header">Why Check Overlap?</div>
            <div class="card-body">
                <p><strong>Portfolio overlap analysis helps you:</strong></p>
                <ul style="margin: 0.5rem 0 0 1.25rem; font-size: 0.875rem;">
                    <li style="margin-bottom: 0.5rem;"><strong>Avoid Duplication:</strong> Ensure you're not buying the same stocks through different funds</li>
                    <li style="margin-bottom: 0.5rem;"><strong>True Diversification:</strong> Build a genuinely diversified portfolio</li>
                    <li style="margin-bottom: 0.5rem;"><strong>Reduce Risk:</strong> Avoid concentration in specific stocks or sectors</li>
                    <li style="margin-bottom: 0.5rem;"><strong>Optimize Returns:</strong> Get broader market exposure</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="card">
            <div class="card-header">Understanding the Metrics</div>
            <div class="card-body">
                <p><strong>Overlap Percentage:</strong></p>
                <ul style="margin: 0.25rem 0 0.75rem 1.25rem; font-size: 0.875rem;">
                    <li style="margin-bottom: 0.25rem;">0-40%: Good diversification <span class="badge badge-success">Good</span></li>
                    <li style="margin-bottom: 0.25rem;">40-60%: Moderate overlap <span class="badge badge-warning">Moderate</span></li>
                    <li style="margin-bottom: 0.25rem;">60-100%: High overlap <span class="badge badge-error">Avoid</span></li>
                </ul>
                <p><strong>Common Holdings:</strong> Number of stocks held by both funds</p>
                <p><strong>Diversification Score:</strong> Higher is better (100 - overlap %)</p>
            </div>
        </div>
        """, unsafe_allow_html=True)

# Footer
st.markdown("<hr>", unsafe_allow_html=True)
st.caption(f"© 2026 MFunds AI | Overlap data updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
