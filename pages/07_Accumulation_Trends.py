"""
MFunds AI - Stock Popularity Trends Page
Track which stocks are most popular across mutual funds
"""
import streamlit as st
from loguru import logger
from src.search_client import get_search_client
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime
from collections import defaultdict
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv('.env.azure')

# Page config
st.set_page_config(
    page_title="MFunds AI - Stock Popularity",
    page_icon="📈",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Search Client
@st.cache_resource
def get_holdings_client():
    endpoint = os.getenv('AZURE_SEARCH_ENDPOINT')
    key = os.getenv('AZURE_SEARCH_KEY')
    return SearchClient(
        endpoint=endpoint,
        index_name="mfunds-holdings-detailed",
        credential=AzureKeyCredential(key)
    )

holdings_client = get_holdings_client()

# Title
st.markdown('<h1>Stock Popularity Analysis</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Track which stocks are most widely held across mutual funds</p>', unsafe_allow_html=True)

# Info box
st.info("**Note:** This shows current stock popularity across funds. Historical accumulation tracking requires time-series data which will be available once real holdings data is ingested.")

st.markdown("<hr>", unsafe_allow_html=True)

# Input section
st.markdown("## 📝 Analysis Parameters")

col1, col2 = st.columns([2, 1])

with col1:
    min_funds = st.slider(
        "Minimum Funds Holding",
        min_value=5,
        max_value=50,
        value=10,
        step=5,
        help="Show stocks held by at least this many funds"
    )

with col2:
    top_n = st.number_input(
        "Number of Stocks",
        min_value=10,
        max_value=50,
        value=20,
        help="Show top N stocks"
    )

analyze_btn = st.button("🔍 Analyze Stock Popularity", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if analyze_btn:
    with st.spinner("Analyzing stock popularity across funds..."):
        try:
            # Get all holdings from Azure Search
            results = holdings_client.search(
                search_text="",
                select="security_name,isin,sector,weight_pct,scheme_code,scheme_name",
                top=50000
            )
            
            # Aggregate stock data
            stock_data = defaultdict(lambda: {
                'fund_count': 0,
                'total_weight': 0.0,
                'max_weight': 0.0,
                'sector': 'Unknown',
                'isin': '',
                'funds': []
            })
            
            for doc in results:
                stock_name = doc.get('security_name', 'Unknown')
                weight = doc.get('weight_pct', 0.0)
                sector = doc.get('sector', 'Unknown')
                isin = doc.get('isin', '')
                scheme_code = doc.get('scheme_code', '')
                
                stock_data[stock_name]['fund_count'] += 1
                stock_data[stock_name]['total_weight'] += weight
                stock_data[stock_name]['max_weight'] = max(stock_data[stock_name]['max_weight'], weight)
                stock_data[stock_name]['sector'] = sector
                stock_data[stock_name]['isin'] = isin
                stock_data[stock_name]['funds'].append(scheme_code)
            
            # Convert to dataframe
            stocks_df = pd.DataFrame([
                {
                    'stock_name': stock,
                    'fund_count': data['fund_count'],
                    'avg_weight': round(data['total_weight'] / data['fund_count'], 2),
                    'max_weight': round(data['max_weight'], 2),
                    'sector': data['sector'],
                    'popularity_score': data['fund_count'] * data['total_weight'] / data['fund_count']
                }
                for stock, data in stock_data.items()
                if data['fund_count'] >= min_funds
            ])
            
            if stocks_df.empty:
                st.warning(f"⚠️ No stocks found held by at least {min_funds} funds. Try reducing the minimum funds threshold.")
                st.stop()
            
            # Sort by fund count (most popular)
            most_popular = stocks_df.nlargest(top_n, 'fund_count')
            
            # Sort by average weight (highest conviction)
            highest_conviction = stocks_df.nlargest(top_n, 'avg_weight')
            
            # Display results
            st.markdown("## 📊 Stock Popularity Analysis")
            
            col1, col2 = st.columns(2)
            
            # Most Popular Stocks
            with col1:
                st.markdown("### 🔥 Most Popular Stocks")
                st.caption(f"Stocks held by most funds (min {min_funds} funds)")
                
                # Bar chart
                fig = go.Figure(data=[
                    go.Bar(
                        x=most_popular['stock_name'],
                        y=most_popular['fund_count'],
                        text=most_popular['fund_count'],
                        textposition='auto',
                        marker_color='lightgreen',
                        hovertemplate='<b>%{x}</b><br>Held by %{y} funds<extra></extra>'
                    )
                ])
                fig.update_layout(
                    xaxis_title="Stock",
                    yaxis_title="Number of Funds",
                    height=400,
                    xaxis={'tickangle': -45},
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Data table
                st.markdown("#### 📋 Details")
                
                table_data = []
                for _, row in most_popular.head(10).iterrows():
                    table_data.append({
                        "Stock": row['stock_name'],
                        "Funds Holding": int(row['fund_count']),
                        "Avg Weight": f"{row['avg_weight']:.2f}%",
                        "Sector": row['sector']
                    })
                
                df_table = pd.DataFrame(table_data)
                st.dataframe(df_table, use_container_width=True, hide_index=True)
                
                st.success(f"✅ {len(most_popular)} popular stocks identified")
            
            # Highest Conviction Stocks
            with col2:
                st.markdown("### 💪 Highest Conviction Stocks")
                st.caption(f"Stocks with highest average allocation")
                
                # Bar chart
                fig = go.Figure(data=[
                    go.Bar(
                        x=highest_conviction['stock_name'],
                        y=highest_conviction['avg_weight'],
                        text=[f"{w:.2f}%" for w in highest_conviction['avg_weight']],
                        textposition='auto',
                        marker_color='lightblue',
                        hovertemplate='<b>%{x}</b><br>Avg Weight: %{y:.2f}%<extra></extra>'
                    )
                ])
                fig.update_layout(
                    xaxis_title="Stock",
                    yaxis_title="Average Weight (%)",
                    height=400,
                    xaxis={'tickangle': -45},
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Data table
                st.markdown("#### 📋 Details")
                
                table_data = []
                for _, row in highest_conviction.head(10).iterrows():
                    table_data.append({
                        "Stock": row['stock_name'],
                        "Avg Weight": f"{row['avg_weight']:.2f}%",
                        "Funds Holding": int(row['fund_count']),
                        "Sector": row['sector']
                    })
                
                df_table = pd.DataFrame(table_data)
                st.dataframe(df_table, use_container_width=True, hide_index=True)
                
                st.info(f"ℹ️ {len(highest_conviction)} high-conviction stocks identified")
            
            st.markdown("---")
            
            # Sector breakdown
            st.markdown("### 📊 Sector Distribution")
            
            sector_counts = stocks_df['sector'].value_counts().head(10)
            
            fig = go.Figure(data=[
                go.Pie(
                    labels=sector_counts.index,
                    values=sector_counts.values,
                    hole=0.3
                )
            ])
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)
            
            st.markdown("---")
            
            # Interpretation
            st.markdown("### 💡 Understanding Stock Popularity")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("""
                **🔥 Most Popular Stocks:**
                
                Stocks held by many funds indicate:
                - **Wide Acceptance**: Multiple fund managers trust this stock
                - **Liquid Holdings**: Easier to buy/sell
                - **Research Coverage**: Well-analyzed companies
                - **Blue Chip Status**: Often large, stable companies
                
                💡 **Use Case**: Good for understanding market consensus
                """)
            
            with col2:
                st.markdown("""
                **💪 High Conviction Stocks:**
                
                Stocks with high average weight show:
                - **Strong Belief**: Fund managers allocate more %
                - **Growth Potential**: High conviction in returns
                - **Portfolio Core**: Key holdings, not just fillers
                - **Risk/Reward**: Higher allocation = higher conviction
                
                💡 **Use Case**: Identify stocks fund managers are betting on
                """)
            
            st.markdown("---")
            
            # Download options
            csv_popular = most_popular.to_csv(index=False)
            csv_conviction = highest_conviction.to_csv(index=False)
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.download_button(
                    label="📥 Download Most Popular Stocks",
                    data=csv_popular,
                    file_name=f"popular_stocks_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            
            with col2:
                st.download_button(
                    label="📥 Download High Conviction Stocks",
                    data=csv_conviction,
                    file_name=f"conviction_stocks_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )
        
        except Exception as e:
            st.error(f"❌ Error analyzing stock popularity: {e}")
            logger.error(f"Stock popularity analysis error: {e}", exc_info=True)

# Information section
if not analyze_btn:
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 What is Stock Popularity Analysis?
        
        **Tracks which stocks are most widely held and highly weighted across mutual funds.**
        
        **Why It Matters:**
        - **Smart Money**: Fund managers have research teams
        - **Consensus View**: Shows market sentiment
        - **Portfolio Ideas**: Discover stocks professionals hold
        - **Conviction Levels**: See where managers place big bets
        
        **Two Key Metrics:**
        1. **Popularity**: How many funds hold the stock
        2. **Conviction**: Average % allocation across funds
        """)
        
        st.markdown("""
        ### 📈 How to Use This
        
        **For Investors:**
        - Research popular stocks for your portfolio
        - Understand what professionals are buying
        - Identify high-conviction opportunities
        - Diversify or concentrate based on trends
        
        **For Analysis:**
        - Compare with your holdings
        - Find undervalued stocks funds like
        - Track sector preferences
        - Spot emerging themes
        """)
    
    with col2:
        st.markdown("""
        ### ⚠️ Important Notes
        
        **This Analysis Shows:**
        - Current holdings across funds
        - Popularity and conviction metrics
        - Sector distribution
        - NOT historical buying/selling trends
        
        **Limitations:**
        - Based on available holdings data (~10% of funds)
        - Single point-in-time snapshot
        - Historical accumulation requires time-series data
        - Sample data for demonstration
        
        **Future Enhancements:**
        - Real holdings data from AMCs
        - Monthly trend tracking
        - Accumulation/reduction detection
        - Predictive analytics
        """)
        
        st.markdown("""
        ### 💡 Tips
        
        - **Higher minimum funds** = More reliable signals
        - **Popular ≠ Good**: Do your own research
        - **High conviction** can mean both opportunity and risk
        - **Sector concentration** matters for diversification
        - **Use with other analysis** tools in this app
        
        ⚠️ **Disclaimer**: Not financial advice. Consult a professional advisor.
        """)

# Footer
st.markdown("---")
st.caption(f"© 2026 MFunds AI | Stock data from holdings analysis")
