"""
MFunds AI - Portfolio Health Check
Comprehensive portfolio analysis combining overlap, sector, and exposure analytics
"""
import streamlit as st
from loguru import logger
from src.search_client import get_search_client
from src.analytics.azure_overlap_engine import AzureOverlapEngine
from src.analytics.azure_sector_analyzer import AzureSectorAnalyzer
from src.analytics.azure_exposure_tracker import AzureExposureTracker
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Portfolio Health Check",
    page_icon="🏥",
    layout="wide"
)

# Initialize analytics engines
@st.cache_resource
def get_analytics_engines():
    return {
        'overlap': AzureOverlapEngine(),
        'sector': AzureSectorAnalyzer(),
        'exposure': AzureExposureTracker()
    }

engines = get_analytics_engines()

# Helper function to calculate health score
def calculate_health_score(overlap_score, concentration_score, diversification_score):
    """Calculate overall portfolio health score (0-100)"""
    # Weighted average: 40% overlap, 30% concentration, 30% diversification
    health = (overlap_score * 0.4) + (concentration_score * 0.3) + (diversification_score * 0.3)
    return round(health, 1)

def get_health_grade(score):
    """Convert health score to letter grade"""
    if score >= 90:
        return "A+", "🟢", "Excellent"
    elif score >= 80:
        return "A", "🟢", "Very Good"
    elif score >= 70:
        return "B", "🟡", "Good"
    elif score >= 60:
        return "C", "🟡", "Fair"
    elif score >= 50:
        return "D", "🟠", "Poor"
    else:
        return "F", "🔴", "Critical"

def categorize_fund(category):
    """Categorize fund into asset allocation buckets"""
    category = category.lower()
    
    if 'large cap' in category and 'mid cap' in category:
        return 'Large & Mid Cap'
    elif 'large cap' in category:
        return 'Large Cap'
    elif 'mid cap' in category:
        return 'Mid Cap'
    elif 'small cap' in category:
        return 'Small Cap'
    elif 'flexi cap' in category or 'multi cap' in category:
        return 'Flexi/Multi Cap'
    elif 'sectoral' in category or 'thematic' in category:
        return 'Sectoral/Thematic'
    elif 'debt' in category or 'bond' in category:
        return 'Debt'
    elif 'hybrid' in category:
        return 'Hybrid'
    else:
        return 'Other'

# Title
st.title("🏥 Portfolio Health Check")
st.markdown("**Comprehensive analysis to detect overlap, concentration risk, and diversification gaps**")

# Key problem statement
with st.expander("❓ Why Portfolio Health Matters", expanded=False):
    st.markdown("""
    ### The Hidden Problem:
    
    Many investors have **15-20 mutual funds** thinking they're diversified, but in reality:
    
    - 🔴 **Same stocks across funds** - 70-80% overlap
    - 🔴 **Same sectors** - IT/Financial dominating 50%+ of portfolio
    - 🔴 **Same market caps** - All Large Cap, no Small/Mid diversity
    - 🔴 **Same themes** - All momentum/growth bets
    
    ### The Result:
    When markets correct, **everything falls together** - no cushion, no stability.
    
    ### The Solution:
    This tool analyzes your portfolio structure and provides **actionable recommendations** to:
    - ✅ Remove redundant funds with high overlap
    - ✅ Balance sector allocation (avoid concentration)
    - ✅ Diversify across market caps (Large/Mid/Small)
    - ✅ Build stability through uncorrelated assets
    
    **A well-constructed portfolio feels boring in good times and surprisingly strong in bad ones.**
    """)

st.markdown("---")

# Sidebar - Fund Selection
st.sidebar.title("🎯 Select Your Portfolio")
st.sidebar.markdown("Add 5-20 funds to analyze your portfolio health")

# Get available funds from Azure Search
search_client = get_search_client()

# Quick category filter for easier fund selection
category_filter = st.sidebar.radio(
    "Quick Filter:",
    ["All Funds", "Large Cap", "Mid Cap", "Large & Mid Cap", "Flexi Cap", "Small Cap"],
    key="category_filter"
)

# Fetch funds based on filter
@st.cache_data(ttl=3600)
def get_filtered_funds(category):
    """Get funds based on category filter"""
    try:
        if category == "All Funds":
            funds = search_client.get_all_funds(top=10000)
        elif category == "Large Cap":
            funds = search_client.search_funds(query="*", filters="search.ismatch('Large Cap', 'category')", top=2000)
        elif category == "Mid Cap":
            funds = search_client.search_funds(query="*", filters="search.ismatch('Mid Cap', 'category') and not search.ismatch('Large', 'category')", top=2000)
        elif category == "Large & Mid Cap":
            funds = search_client.search_funds(query="*", filters="search.ismatch('Large.*Mid Cap', 'category')", top=2000)
        elif category == "Flexi Cap":
            funds = search_client.search_funds(query="*", filters="search.ismatch('Flexi Cap', 'category')", top=2000)
        elif category == "Small Cap":
            funds = search_client.search_funds(query="*", filters="search.ismatch('Small Cap', 'category')", top=2000)
        else:
            funds = search_client.get_all_funds(top=10000)
        
        # Create list of (name, code, category) tuples
        fund_list = [(f.get('scheme_name', ''), f.get('scheme_code', ''), f.get('category', 'Unknown'))
                     for f in funds if f.get('scheme_name') and f.get('scheme_code')]
        
        return sorted(fund_list, key=lambda x: x[0])
    except Exception as e:
        logger.error(f"Error fetching funds: {e}")
        st.sidebar.error(f"Error loading funds: {e}")
        return []

available_funds = get_filtered_funds(category_filter)
fund_options = [name for name, code, cat in available_funds]
fund_lookup = {name: (code, cat) for name, code, cat in available_funds}

st.sidebar.caption(f"📊 {len(available_funds)} funds available")

# Text search for easier fund discovery
search_query = st.sidebar.text_input(
    "🔎 Search Funds",
    placeholder="Type to search...",
    key="fund_search",
    help="Type to filter the fund list"
)

# Filter fund options based on search query
if search_query:
    filtered_options = [name for name in fund_options if search_query.lower() in name.lower()]
    st.sidebar.caption(f"🔍 {len(filtered_options)} funds match your search")
else:
    filtered_options = fund_options

# Fund selection
selected_fund_names = st.sidebar.multiselect(
    "Select Funds (5-20 recommended):",
    options=filtered_options,
    default=[],
    help="Select the mutual funds in your current portfolio",
    key="portfolio_funds"
)

num_selected = len(selected_fund_names)
st.sidebar.markdown(f"**Selected: {num_selected} funds**")

if num_selected > 0:
    if num_selected < 5:
        st.sidebar.warning("⚠️ Add at least 5 funds for meaningful analysis")
    elif num_selected > 20:
        st.sidebar.warning("⚠️ 20+ funds might indicate over-diversification")
    else:
        st.sidebar.success(f"✅ {num_selected} funds selected")

# Analyze button
analyze_btn = st.sidebar.button(
    "🔍 Analyze Portfolio Health",
    type="primary",
    disabled=(num_selected < 5),
    use_container_width=True
)

st.sidebar.markdown("---")
st.sidebar.caption("💡 **How to use:**")
st.sidebar.caption("1️⃣ Choose a category filter")
st.sidebar.caption("2️⃣ Search or scroll to find funds")
st.sidebar.caption("3️⃣ Select 5-20 funds from your portfolio")
st.sidebar.caption("4️⃣ Click Analyze button above")

# Main content
if not analyze_btn:
    st.info("👈 Select at least 5 funds from the sidebar and click **Analyze Portfolio Health**")
    
    # Show example
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("### 📊 What You'll Get")
        st.markdown("""
        - **Health Score** (A-F grade)
        - **Overlap Matrix** (fund redundancy)
        - **Sector Concentration** analysis
        - **Asset Allocation** breakdown
        - **Risk Indicators** (warnings)
        - **Actionable Recommendations**
        """)
    
    with col2:
        st.markdown("### ⚠️ Red Flags We Detect")
        st.markdown("""
        - High overlap (>70%) between funds
        - Sector concentration (>30% in one)
        - Market cap imbalance
        - Stock over-exposure
        - Too many funds (complexity)
        - Too few unique stocks
        """)
    
    with col3:
        st.markdown("### ✅ Ideal Portfolio")
        st.markdown("""
        - **5-12 funds** (manageable)
        - **<40% overlap** between funds
        - **Balanced sectors** (<25% each)
        - **Mixed market caps** (L/M/S)
        - **50+ unique stocks**
        - **Clear asset allocation**
        """)
    
    st.stop()

# Analysis Section
if num_selected < 5:
    st.warning("⚠️ Please select at least 5 funds to analyze")
    st.stop()

# Get scheme codes
selected_schemes = [fund_lookup[name][0] for name in selected_fund_names]
selected_categories = [fund_lookup[name][1] for name in selected_fund_names]

with st.spinner(f"🔍 Analyzing portfolio of {num_selected} funds..."):
    try:
        # 1. OVERLAP ANALYSIS
        st.markdown("## 📊 Analysis Results")
        
        with st.spinner("Calculating fund overlap..."):
            overlap_matrix_df = engines['overlap'].calculate_multi_fund_overlap(selected_schemes)
        
        # Calculate overlap metrics
        avg_overlap = overlap_matrix_df.values[np.triu_indices_from(overlap_matrix_df.values, k=1)].mean()
        max_overlap = overlap_matrix_df.values[np.triu_indices_from(overlap_matrix_df.values, k=1)].max()
        
        # Overlap score (inverse - lower overlap is better)
        if avg_overlap < 30:
            overlap_score = 100
        elif avg_overlap < 50:
            overlap_score = 80 - (avg_overlap - 30)
        else:
            overlap_score = max(0, 50 - (avg_overlap - 50))
        
        # 2. SECTOR CONCENTRATION ANALYSIS
        with st.spinner("Analyzing sector concentration..."):
            sector_exposure = engines['sector'].get_portfolio_sector_exposure(selected_schemes)
            concentration_risk = engines['sector'].identify_concentration_risk(selected_schemes, threshold=25.0)
        
        # Concentration score
        max_sector_allocation = sector_exposure['exposure_percentage'].max()
        if max_sector_allocation < 20:
            concentration_score = 100
        elif max_sector_allocation < 30:
            concentration_score = 80 - (max_sector_allocation - 20) * 2
        else:
            concentration_score = max(0, 60 - (max_sector_allocation - 30))
        
        # 3. STOCK EXPOSURE ANALYSIS
        with st.spinner("Analyzing stock-level exposure..."):
            stock_exposure = engines['exposure'].get_total_stock_exposure(selected_schemes, min_exposure=0.5)
            concentration_metrics = engines['exposure'].calculate_concentration_metrics(selected_schemes)
        
        # Diversification score (based on effective stocks)
        effective_stocks = concentration_metrics['effective_stocks']
        if effective_stocks >= 50:
            diversification_score = 100
        elif effective_stocks >= 30:
            diversification_score = 70 + (effective_stocks - 30) * 1.5
        else:
            diversification_score = max(0, 40 + effective_stocks)
        
        # 4. ASSET ALLOCATION ANALYSIS
        allocation_breakdown = {}
        for cat in selected_categories:
            bucket = categorize_fund(cat)
            allocation_breakdown[bucket] = allocation_breakdown.get(bucket, 0) + 1
        
        allocation_df = pd.DataFrame([
            {'category': k, 'count': v, 'percentage': round(v / num_selected * 100, 1)}
            for k, v in allocation_breakdown.items()
        ]).sort_values('count', ascending=False)
        
        # Calculate overall health score
        health_score = calculate_health_score(overlap_score, concentration_score, diversification_score)
        grade, grade_color, grade_text = get_health_grade(health_score)
        
        # DISPLAY RESULTS
        st.markdown("---")
        
        # Health Score Card
        col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
        
        with col1:
            st.markdown(f"### {grade_color} Portfolio Health Score")
            st.markdown(f"# **{health_score}/100** ({grade})")
            st.markdown(f"**Status: {grade_text}**")
        
        with col2:
            st.metric("Overlap Risk", f"{avg_overlap:.1f}%", 
                     delta=f"{'Low' if avg_overlap < 40 else 'High'}", 
                     delta_color="inverse")
        
        with col3:
            st.metric("Max Sector", f"{max_sector_allocation:.1f}%",
                     delta=f"{'Safe' if max_sector_allocation < 25 else 'Risk'}",
                     delta_color="inverse")
        
        with col4:
            st.metric("Unique Stocks", int(effective_stocks),
                     delta=f"{'Good' if effective_stocks >= 40 else 'Low'}",
                     delta_color="normal")
        
        st.markdown("---")
        
        # Detailed Analysis Tabs
        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📊 Overlap Matrix",
            "🎯 Sector Allocation",
            "📈 Stock Exposure",
            "💼 Asset Mix",
            "💡 Recommendations"
        ])
        
        # TAB 1: OVERLAP MATRIX
        with tab1:
            st.markdown("### 🔍 Fund Overlap Analysis")
            st.caption("Shows how much common holdings exist between funds (lower is better)")
            
            # Create heatmap
            fig = go.Figure(data=go.Heatmap(
                z=overlap_matrix_df.values,
                x=[selected_fund_names[i] for i in range(len(selected_fund_names))],
                y=[selected_fund_names[i] for i in range(len(selected_fund_names))],
                colorscale='RdYlGn_r',
                text=overlap_matrix_df.values,
                texttemplate='%{text:.1f}%',
                textfont={"size": 10},
                colorbar=dict(title="Overlap %")
            ))
            
            fig.update_layout(
                title="Fund Overlap Heatmap",
                xaxis={'tickangle': -45, 'side': 'bottom'},
                yaxis={'tickangle': 0},
                height=600,
                width=900
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Identify high overlap pairs
            st.markdown("#### ⚠️ High Overlap Pairs (>70%)")
            
            high_overlap_pairs = []
            for i in range(len(selected_schemes)):
                for j in range(i+1, len(selected_schemes)):
                    overlap_pct = overlap_matrix_df.iloc[i, j]
                    if overlap_pct > 70:
                        high_overlap_pairs.append({
                            'Fund 1': selected_fund_names[i],
                            'Fund 2': selected_fund_names[j],
                            'Overlap': f"{overlap_pct:.1f}%",
                            'Action': '🔴 Consider removing one'
                        })
            
            if high_overlap_pairs:
                st.dataframe(pd.DataFrame(high_overlap_pairs), use_container_width=True, hide_index=True)
                st.error(f"⚠️ Found {len(high_overlap_pairs)} fund pairs with >70% overlap. These are essentially duplicates!")
            else:
                st.success("✅ No high overlap pairs found. Good diversification!")
            
            # Metrics
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Average Overlap", f"{avg_overlap:.1f}%")
            with col2:
                st.metric("Maximum Overlap", f"{max_overlap:.1f}%")
            with col3:
                status = "✅ Good" if avg_overlap < 40 else "⚠️ High"
                st.metric("Status", status)
        
        # TAB 2: SECTOR CONCENTRATION
        with tab2:
            st.markdown("### 🎯 Sector Concentration Analysis")
            st.caption("Shows sector-wise allocation across your portfolio")
            
            # Horizontal bar chart
            fig = go.Figure(data=[
                go.Bar(
                    y=sector_exposure['sector'],
                    x=sector_exposure['exposure_percentage'],
                    orientation='h',
                    text=[f"{x:.1f}%" for x in sector_exposure['exposure_percentage']],
                    textposition='auto',
                    marker_color=['red' if x > 25 else 'lightgreen' if x < 15 else 'orange' 
                                  for x in sector_exposure['exposure_percentage']]
                )
            ])
            
            fig.update_layout(
                title="Sector Allocation",
                xaxis_title="Allocation (%)",
                yaxis_title="Sector",
                height=500,
                showlegend=False
            )
            
            # Add reference line at 25%
            fig.add_vline(x=25, line_dash="dash", line_color="red", 
                         annotation_text="Risk Threshold (25%)")
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Risk assessment
            st.markdown("#### ⚠️ Concentration Risk")
            
            col1, col2 = st.columns([2, 1])
            
            with col1:
                risk_level = concentration_risk['risk_level']
                concentrated = concentration_risk['concentrated_sectors']
                
                if risk_level == "High":
                    st.error(f"🔴 **High concentration risk** detected in {len(concentrated)} sectors")
                elif risk_level == "Medium":
                    st.warning(f"🟡 **Medium concentration risk** detected in {len(concentrated)} sectors")
                else:
                    st.success("🟢 **Low concentration risk** - Well diversified!")
                
                if concentrated:
                    st.markdown("**Over-allocated sectors:**")
                    for sector in concentrated:
                        pct = sector_exposure[sector_exposure['sector'] == sector]['exposure_percentage'].values[0]
                        st.markdown(f"- **{sector}**: {pct:.1f}% (Reduce to <25%)")
            
            with col2:
                st.metric("Risk Level", risk_level,
                         delta={"High": "🔴", "Medium": "🟡", "Low": "🟢"}[risk_level])
                st.metric("Sectors >25%", len(concentrated))
        
        # TAB 3: STOCK EXPOSURE
        with tab3:
            st.markdown("### 📈 Stock-Level Exposure Analysis")
            st.caption("Shows individual stock concentration across your portfolio")
            
            # Top 20 stocks bar chart
            top_stocks = stock_exposure.head(20)
            
            fig = go.Figure(data=[
                go.Bar(
                    x=top_stocks['stock'],
                    y=top_stocks['total_exposure'],
                    text=[f"{x:.1f}%" for x in top_stocks['total_exposure']],
                    textposition='auto',
                    marker_color=['red' if x > 5 else 'lightgreen' for x in top_stocks['total_exposure']]
                )
            ])
            
            fig.update_layout(
                title="Top 20 Stock Holdings",
                xaxis_title="Stock",
                yaxis_title="Total Exposure (%)",
                height=500,
                xaxis={'tickangle': -45}
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Concentration metrics
            st.markdown("#### 📊 Concentration Metrics")
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                top10 = concentration_metrics['top_10_exposure']
                st.metric("Top 10 Stocks", f"{top10:.1f}%",
                         delta="High" if top10 > 40 else "Safe",
                         delta_color="inverse")
            
            with col2:
                hhi = concentration_metrics['herfindahl_index']
                st.metric("HHI Index", f"{hhi:.0f}",
                         help="Herfindahl-Hirschman Index: <1500=competitive, >2500=concentrated")
            
            with col3:
                st.metric("Effective Stocks", int(effective_stocks),
                         delta="Good" if effective_stocks >= 40 else "Low",
                         delta_color="normal")
            
            with col4:
                unique_stocks = len(stock_exposure)
                st.metric("Total Stocks", unique_stocks)
            
            # Table
            st.markdown("#### 📋 Detailed Stock Exposure")
            display_df = top_stocks[['stock', 'total_exposure', 'num_funds']].copy()
            display_df.columns = ['Stock', 'Exposure (%)', 'Held by Funds']
            display_df['Exposure (%)'] = display_df['Exposure (%)'].round(2)
            st.dataframe(display_df, use_container_width=True, hide_index=True)
        
        # TAB 4: ASSET ALLOCATION
        with tab4:
            st.markdown("### 💼 Asset Allocation Breakdown")
            st.caption("Shows how your funds are distributed across market caps and categories")
            
            col1, col2 = st.columns([1, 1])
            
            with col1:
                # Pie chart
                fig = go.Figure(data=[
                    go.Pie(
                        labels=allocation_df['category'],
                        values=allocation_df['count'],
                        text=[f"{row['count']} funds<br>({row['percentage']}%)" 
                              for _, row in allocation_df.iterrows()],
                        textposition='inside',
                        hole=0.3
                    )
                ])
                
                fig.update_layout(
                    title="Fund Category Distribution",
                    height=400
                )
                
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                # Bar chart
                fig = go.Figure(data=[
                    go.Bar(
                        x=allocation_df['category'],
                        y=allocation_df['percentage'],
                        text=[f"{p}%" for p in allocation_df['percentage']],
                        textposition='auto',
                        marker_color='lightblue'
                    )
                ])
                
                fig.update_layout(
                    title="Allocation Percentage",
                    xaxis_title="Category",
                    yaxis_title="Percentage (%)",
                    height=400,
                    xaxis={'tickangle': -45}
                )
                
                st.plotly_chart(fig, use_container_width=True)
            
            # Table
            st.markdown("#### 📊 Allocation Details")
            display_alloc = allocation_df.copy()
            display_alloc.columns = ['Category', 'Number of Funds', 'Percentage (%)']
            st.dataframe(display_alloc, use_container_width=True, hide_index=True)
            
            # Analysis
            st.markdown("#### 💡 Allocation Analysis")
            
            large_cap_funds = allocation_breakdown.get('Large Cap', 0) + allocation_breakdown.get('Large & Mid Cap', 0)
            mid_cap_funds = allocation_breakdown.get('Mid Cap', 0) + allocation_breakdown.get('Large & Mid Cap', 0)
            small_cap_funds = allocation_breakdown.get('Small Cap', 0)
            
            large_pct = round(large_cap_funds / num_selected * 100, 1)
            mid_pct = round(mid_cap_funds / num_selected * 100, 1)
            small_pct = round(small_cap_funds / num_selected * 100, 1)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Large Cap Exposure", f"{large_pct}%")
                if large_pct > 70:
                    st.warning("⚠️ Too concentrated in Large Cap")
                elif large_pct < 30:
                    st.info("ℹ️ Low Large Cap exposure")
                else:
                    st.success("✅ Balanced")
            
            with col2:
                st.metric("Mid Cap Exposure", f"{mid_pct}%")
                if mid_pct < 10:
                    st.warning("⚠️ Low Mid Cap exposure")
                else:
                    st.success("✅ Good Mid Cap presence")
            
            with col3:
                st.metric("Small Cap Exposure", f"{small_pct}%")
                if small_pct < 5:
                    st.info("ℹ️ Consider adding Small Cap")
                elif small_pct > 30:
                    st.warning("⚠️ High Small Cap risk")
                else:
                    st.success("✅ Balanced Small Cap")
        
        # TAB 5: RECOMMENDATIONS
        with tab5:
            st.markdown("### 💡 Actionable Recommendations")
            st.caption("Based on your portfolio analysis")
            
            recommendations = []
            warnings = []
            strengths = []
            
            # Overlap recommendations
            if avg_overlap > 60:
                warnings.append("🔴 **Critical**: Average overlap is very high (>60%)")
                recommendations.append("**Remove duplicate funds**: Identify 2-3 funds with highest overlap and keep only one from each pair")
            elif avg_overlap > 40:
                warnings.append("🟡 **Warning**: Average overlap is moderate (40-60%)")
                recommendations.append("**Reduce overlap**: Consider replacing 1-2 funds with different holdings")
            else:
                strengths.append("✅ **Good**: Low overlap between funds (<40%)")
            
            # Sector concentration
            if max_sector_allocation > 30:
                warnings.append(f"🔴 **Critical**: High sector concentration ({max_sector_allocation:.1f}% in one sector)")
                recommendations.append(f"**Rebalance sectors**: Reduce allocation to over-concentrated sectors, target <25% per sector")
            elif max_sector_allocation > 25:
                warnings.append(f"🟡 **Warning**: Moderate sector concentration ({max_sector_allocation:.1f}%)")
                recommendations.append("**Watch sector allocation**: Monitor and rebalance if concentration increases")
            else:
                strengths.append("✅ **Good**: Well-balanced sector allocation")
            
            # Stock concentration
            if concentration_metrics['top_10_exposure'] > 50:
                warnings.append(f"🔴 **Critical**: Top 10 stocks represent {concentration_metrics['top_10_exposure']:.1f}% of portfolio")
                recommendations.append("**Diversify holdings**: Your portfolio is too concentrated in few stocks, add more diversified funds")
            elif concentration_metrics['top_10_exposure'] > 40:
                warnings.append(f"🟡 **Warning**: Top 10 stocks represent {concentration_metrics['top_10_exposure']:.1f}% of portfolio")
            else:
                strengths.append("✅ **Good**: Stock exposure well-distributed")
            
            # Diversification
            if effective_stocks < 30:
                warnings.append(f"🔴 **Critical**: Only {int(effective_stocks)} effective stocks in portfolio")
                recommendations.append("**Increase diversification**: Target at least 40-50 unique stocks across funds")
            elif effective_stocks < 40:
                warnings.append(f"🟡 **Warning**: Limited diversity ({int(effective_stocks)} effective stocks)")
            else:
                strengths.append(f"✅ **Good**: Well-diversified with {int(effective_stocks)} effective stocks")
            
            # Number of funds
            if num_selected > 15:
                warnings.append(f"🟡 **Warning**: Too many funds ({num_selected}) may indicate over-diversification")
                recommendations.append("**Simplify portfolio**: Consolidate to 8-12 well-chosen funds for easier management")
            elif num_selected < 8:
                strengths.append(f"✅ **Good**: Manageable number of funds ({num_selected})")
            
            # Asset allocation
            if large_pct > 70:
                warnings.append(f"🟡 **Warning**: Heavy Large Cap allocation ({large_pct}%)")
                recommendations.append("**Add Mid/Small Cap**: Balance with 10-20% Mid Cap and 5-10% Small Cap for growth potential")
            
            if small_pct < 5:
                recommendations.append("**Consider Small Cap**: Add 1-2 Small Cap funds (5-10% allocation) for long-term growth")
            
            # Display
            if warnings:
                st.markdown("#### ⚠️ Warnings & Issues")
                for warning in warnings:
                    st.markdown(warning)
                st.markdown("")
            
            if recommendations:
                st.markdown("#### 🎯 Recommended Actions")
                for i, rec in enumerate(recommendations, 1):
                    st.markdown(f"{i}. {rec}")
                st.markdown("")
            
            if strengths:
                st.markdown("#### ✅ Portfolio Strengths")
                for strength in strengths:
                    st.markdown(strength)
                st.markdown("")
            
            # Summary action plan
            st.markdown("---")
            st.markdown("### 📋 Summary Action Plan")
            
            if health_score >= 80:
                st.success("🎉 **Excellent portfolio!** Minor optimizations suggested above.")
            elif health_score >= 60:
                st.info("📊 **Good foundation.** Follow recommendations to improve to A grade.")
            else:
                st.error("⚠️ **Needs attention.** Please review and implement recommendations to reduce risk.")
            
            # Priority matrix
            st.markdown("#### Priority Matrix")
            
            priority_actions = []
            
            if avg_overlap > 60:
                priority_actions.append({"Priority": "🔴 High", "Action": "Remove duplicate funds", "Impact": "Reduce 20-30% portfolio risk"})
            
            if max_sector_allocation > 30:
                priority_actions.append({"Priority": "🔴 High", "Action": "Rebalance sector allocation", "Impact": "Reduce concentration risk"})
            
            if concentration_metrics['top_10_exposure'] > 50:
                priority_actions.append({"Priority": "🔴 High", "Action": "Diversify stock holdings", "Impact": "Reduce single-stock risk"})
            
            if num_selected > 15:
                priority_actions.append({"Priority": "🟡 Medium", "Action": "Consolidate to 8-12 funds", "Impact": "Easier management"})
            
            if large_pct > 70:
                priority_actions.append({"Priority": "🟡 Medium", "Action": "Add Mid/Small Cap funds", "Impact": "Balance risk-return"})
            
            if small_pct < 5:
                priority_actions.append({"Priority": "🟢 Low", "Action": "Add Small Cap allocation", "Impact": "Long-term growth potential"})
            
            if priority_actions:
                st.dataframe(pd.DataFrame(priority_actions), use_container_width=True, hide_index=True)
            else:
                st.success("✅ No critical actions needed. Maintain current strategy and review quarterly.")
        
        st.markdown("---")
        
        # Download report
        st.markdown("### 📥 Download Portfolio Report")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Overlap matrix CSV
            csv_overlap = overlap_matrix_df.to_csv()
            st.download_button(
                label="📊 Download Overlap Matrix",
                data=csv_overlap,
                file_name=f"portfolio_overlap_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        
        with col2:
            # Sector allocation CSV
            csv_sector = sector_exposure.to_csv(index=False)
            st.download_button(
                label="🎯 Download Sector Report",
                data=csv_sector,
                file_name=f"portfolio_sectors_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        
        with col3:
            # Stock exposure CSV
            csv_stocks = stock_exposure.to_csv(index=False)
            st.download_button(
                label="📈 Download Stock Report",
                data=csv_stocks,
                file_name=f"portfolio_stocks_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        
    except Exception as e:
        st.error(f"❌ Error analyzing portfolio: {e}")
        logger.error(f"Portfolio analysis error: {e}", exc_info=True)

# Footer
st.markdown("---")
st.caption("© 2026 MFunds AI | Portfolio Health Check | Not financial advice - consult a professional advisor")
