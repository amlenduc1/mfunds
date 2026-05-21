"""
MFunds AI - Sector Heatmap Page
Visualize sector exposure across multiple funds
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from src.analytics.sector_analyzer import SectorAnalyzer
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Sector Heatmap",
    page_icon="📊",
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
st.title("📊 Sector Exposure Heatmap")
st.markdown("### Visualize Sector Concentration - Powered by Azure AI Search")
st.markdown("---")

# Initialize session state for selected funds
if 'sector_selected_funds' not in st.session_state:
    st.session_state.sector_selected_funds = []

# Sidebar for search and filters
with st.sidebar:
    st.markdown("### 🔍 Search & Filter")
    
    search_query = st.text_input("Search funds", placeholder="e.g., Technology, Banking", key="sector_search")
    
    categories = ["All"] + search.get_categories()
    selected_category = st.selectbox("Category", categories, key="sector_category")
    
    amcs = ["All"] + search.get_amcs()
    selected_amc = st.selectbox("AMC", amcs, key="sector_amc")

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
st.markdown("## 📝 Select Funds for Analysis")

# Callback to update session state
def update_selected_funds():
    st.session_state.sector_selected_funds = st.session_state.sector_multiselect

# Validate and filter session state to only include funds in current options
valid_defaults = [f for f in st.session_state.sector_selected_funds if f in fund_names]
if len(valid_defaults) != len(st.session_state.sector_selected_funds):
    # Some selections are no longer valid, update session state
    st.session_state.sector_selected_funds = valid_defaults

selected_fund_names = st.multiselect(
    "Select up to 5 funds to analyze",
    options=fund_names,
    max_selections=5,
    help="Choose multiple funds to see combined sector exposure",
    key="sector_multiselect",
    default=valid_defaults,
    on_change=update_selected_funds
)

col1, col2 = st.columns([3, 1])
with col1:
    if selected_fund_names:
        st.info(f"✅ {len(selected_fund_names)} fund(s) selected")
with col2:
    if st.button("🗑️ Clear Selection", use_container_width=True):
        st.session_state.sector_selected_funds = []
        st.rerun()

analyze_btn = st.button("🔍 Analyze Sectors", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if analyze_btn and selected_fund_names:
    selected_fund_codes = [fund_options[name] for name in selected_fund_names]
    
    with st.spinner("Analyzing sector exposure..."):
        try:
            # Get scheme IDs from database
            from src.database.models import MutualFundScheme
            selected_schemes = []
            for code in selected_fund_codes:
                scheme = db.session.query(MutualFundScheme).filter_by(scheme_code=code).first()
                if scheme:
                    selected_schemes.append(scheme.id)
            
            if not selected_schemes:
                st.warning("⚠️ No sector data available in database for selected funds")
                st.info("Showing available sector data from Azure AI Search:")
                for name in selected_fund_names:
                    code = fund_options[name]
                    fund_info = search.get_fund_by_code(code)
                    st.markdown(f"**{fund_info['scheme_name']}**")
                    st.text(fund_info.get('sectors_text', 'No sector data'))
                st.stop()
            
            # Analyze sector exposure using SectorAnalyzer
            sector_analyzer = SectorAnalyzer(db.session)
            
            # Get portfolio sector exposure
            exposure_df = sector_analyzer.get_portfolio_sector_exposure(selected_schemes)
            
            if exposure_df.empty:
                st.warning("⚠️ No sector data available for selected funds")
                st.stop()
            
            # Convert to dictionary
            sector_data = dict(zip(exposure_df['sector'], exposure_df['exposure_percentage']))
            
            # Identify concentration risk
            risk_analysis = sector_analyzer.identify_concentration_risk(selected_schemes)
            risk_level = risk_analysis.get('risk_level', 'Unknown')
            recommendations = [risk_analysis.get('recommendation', 'No specific recommendations')]
            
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
            if recommendations:
                st.markdown("### 💡 Recommendations")
                for rec in recommendations:
                    st.info(f"• {rec}")
            else:
                st.markdown("### 💡 Recommendations")
                
                if risk_level == 'Low':
                    st.success("""
                    ✅ Your portfolio has good sector diversification!
                    
                    - No single sector is over-concentrated
                    - Continue monitoring as holdings change
                    - Consider rebalancing if sector exposure changes significantly
                    """)
                elif risk_level == 'Medium':
                    st.warning("""
                    ⚠️ Some sector concentration detected:
                    
                    - Monitor top sectors for over-exposure
                    - Consider adding funds from under-represented sectors
                    - Review if concentration aligns with your investment thesis
                    """)
                else:
                    st.error("""
                    🔴 High sector concentration risk:
                    
                    - One or more sectors are over-represented
                    - Consider reducing exposure to concentrated sectors
                    - Diversify into funds with different sector allocations
                    - This concentration may increase portfolio volatility
                    """)
        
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
