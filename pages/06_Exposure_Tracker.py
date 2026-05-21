"""
MFunds AI - Exposure Tracker Page
Find hidden stock exposure across your portfolio
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from src.analytics.exposure_tracker import ExposureTracker
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Exposure Tracker",
    page_icon="👁️",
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
st.title("👁️ Portfolio Exposure Tracker")
st.markdown("### Find Hidden Stock Exposures - Powered by Azure AI Search")
st.markdown("---")

# Initialize session state for selected funds
if 'exposure_selected_funds' not in st.session_state:
    st.session_state.exposure_selected_funds = []

# Sidebar for search and filters
with st.sidebar:
    st.markdown("### 🔍 Search & Filter")
    
    search_query = st.text_input("Search funds", placeholder="e.g., HDFC, Axis", key="exposure_search")
    
    categories = ["All"] + search.get_categories()
    selected_category = st.selectbox("Category", categories, key="exposure_category")
    
    amcs = ["All"] + search.get_amcs()
    selected_amc = st.selectbox("AMC", amcs, key="exposure_amc")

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
st.markdown("## 📝 Select Your Portfolio")

# Callback to update session state
def update_exposure_funds():
    st.session_state.exposure_selected_funds = st.session_state.exposure_multiselect

# Validate and filter session state to only include funds in current options
valid_defaults = [f for f in st.session_state.exposure_selected_funds if f in fund_names]
if len(valid_defaults) != len(st.session_state.exposure_selected_funds):
    # Some selections are no longer valid, update session state
    st.session_state.exposure_selected_funds = valid_defaults

selected_fund_names = st.multiselect(
    "Select up to 10 funds in your portfolio",
    options=fund_names,
    max_selections=10,
    help="Choose all the funds you hold to see combined stock exposure",
    key="exposure_multiselect",
    default=valid_defaults,
    on_change=update_exposure_funds
)

col1, col2 = st.columns([3, 1])
with col1:
    if selected_fund_names:
        st.info(f"✅ {len(selected_fund_names)} fund(s) selected")
with col2:
    if st.button("🗑️ Clear Selection", use_container_width=True, key="clear_exposure"):
        st.session_state.exposure_selected_funds = []
        st.rerun()

analyze_btn = st.button("🔍 Analyze Exposure", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if analyze_btn and selected_fund_names:
    selected_fund_codes = [fund_options[name] for name in selected_fund_names]
    
    with st.spinner("Analyzing stock exposure..."):
        try:
            # Get scheme IDs from database
            from src.database.models import MutualFundScheme
            selected_schemes = []
            for code in selected_fund_codes:
                scheme = db.session.query(MutualFundScheme).filter_by(scheme_code=code).first()
                if scheme:
                    selected_schemes.append(scheme.id)
            
            if not selected_schemes:
                st.warning("⚠️ No holdings data available in database for selected funds")
                st.info("Showing available holdings from Azure AI Search:")
                for name in selected_fund_names:
                    code = fund_options[name]
                    fund_info = search.get_fund_by_code(code)
                    st.markdown(f"**{fund_info['scheme_name']}**")
                    st.text(fund_info.get('holdings_text', 'No holdings data'))
                st.stop()
            
            # Get total stock exposure using ExposureTracker
            from src.analytics.exposure_tracker import ExposureTracker
            exposure_tracker = ExposureTracker(db.session)
            
            # Get exposure dataframe
            exposure_df = exposure_tracker.get_total_stock_exposure(selected_schemes, min_exposure=0.5)
            
            if exposure_df.empty:
                st.warning("⚠️ No stock exposure data available for selected funds")
                st.stop()
            
            # Convert to dictionary for compatibility
            stock_exposure = dict(zip(exposure_df['stock'], exposure_df['total_exposure']))
            
            if not stock_exposure:
                st.warning("⚠️ No stock exposure data available for selected funds")
                st.stop()
            
            # Calculate metrics
            sorted_stocks = sorted(stock_exposure.items(), key=lambda x: x[1], reverse=True)
            top_10_exposure = sum([s[1] for s in sorted_stocks[:10]])
            top_20_exposure = sum([s[1] for s in sorted_stocks[:20]])
            unique_stocks = len(sorted_stocks)
            
            # Concentration level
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
            st.markdown("## 📊 Exposure Analysis Results")
            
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
                st.metric("Unique Stocks", unique_stocks,
                         help="Total unique stocks across all selected funds")
            
            with col3:
                # Effective number of stocks (concentration metric)
                herfindahl_index = sum([v**2 for v in stock_exposure.values()]) / 100
                effective_stocks = int(100 / herfindahl_index) if herfindahl_index > 0 else unique_stocks
                st.metric("Effective Stocks", effective_stocks,
                         help="Effective number considering concentration")
            
            # Concentration level indicator
            if concentration_level == "High":
                st.error("🔴 **High Concentration Risk** - Your portfolio is concentrated in few stocks")
            elif concentration_level == "Medium":
                st.warning("🟡 **Medium Concentration** - Some concentration in top stocks")
            else:
                st.success("🟢 **Good Diversification** - Well spread across many stocks")
            
            st.markdown("---")
            
            # Visualizations
            col1, col2 = st.columns([2, 1])
            
            with col1:
                # Bar chart - Top 20 stocks
                st.markdown("### 📊 Top 20 Stock Exposures")
                
                top_20 = sorted_stocks[:20]
                stocks = [s[0] for s in top_20]
                exposures = [s[1] for s in top_20]
                
                # Color based on concentration
                colors = ['red' if e > 8 else 'orange' if e > 5 else 'lightblue' for e in exposures]
                
                fig = go.Figure(data=[
                    go.Bar(
                        x=stocks,
                        y=exposures,
                        text=[f"{e:.1f}%" for e in exposures],
                        textposition='auto',
                        marker_color=colors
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
                st.metric("Top 20 Exposure", f"{top_20_exposure:.1f}%")
                st.metric("Concentration", concentration_level)
            
            st.markdown("---")
            
            # Detailed stock table
            st.markdown("### 📋 Detailed Stock Exposure")
            
            # Get fund breakdown for top stocks
            top_50 = sorted_stocks[:50]
            
            table_data = []
            for stock, exposure in top_50:
                # Count how many funds hold this stock (simplified, would need additional query)
                table_data.append({
                    "Stock Name": stock,
                    "Total Exposure (%)": f"{exposure:.2f}%",
                    "Exposure Level": "🔴 High" if exposure > 5 else "🟡 Medium" if exposure > 3 else "🟢 Normal"
                })
            
            df_table = pd.DataFrame(table_data)
            st.dataframe(df_table, use_container_width=True, hide_index=True)
            
            # Download button
            csv = df_table.to_csv(index=False)
            st.download_button(
                label="📥 Download Exposure Data as CSV",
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
