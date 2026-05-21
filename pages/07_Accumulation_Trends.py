"""
MFunds AI - Accumulation Trends Page
Track which stocks mutual funds are buying or selling
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.analytics.accumulation import AccumulationTracker
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime

# Page config
st.set_page_config(
    page_title="MFunds AI - Accumulation Trends",
    page_icon="📈",
    layout="wide"
)

# Initialize Database
@st.cache_resource
def get_db():
    return DatabaseQueries()

db = get_db()

# Title
st.title("📈 Stock Accumulation Trends")
st.markdown("### Track Which Stocks Mutual Funds Are Buying or Selling")
st.markdown("---")

# Input section
st.markdown("## 📝 Analysis Parameters")

col1, col2 = st.columns([2, 1])

with col1:
    lookback_period = st.slider(
        "Lookback Period (Months)",
        min_value=1,
        max_value=6,
        value=1,
        step=1,
        help="Compare holdings from X months ago to now"
    )

with col2:
    min_funds = st.number_input(
        "Minimum Fund Changes",
        min_value=1,
        max_value=20,
        value=3,
        help="Show stocks with at least this many fund changes"
    )

analyze_btn = st.button("🔍 Analyze Trends", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if analyze_btn:
    with st.spinner(f"Analyzing accumulation trends for last {lookback_period} month(s)..."):
        try:
            # Get accumulation data from analytics
            accumulation_tracker = AccumulationTracker(db.session)
            accumulated_df = accumulation_tracker.get_top_accumulated_stocks(months=lookback_period)
            reduced_df = accumulation_tracker.get_top_reduced_stocks(months=lookback_period)
            
            accumulated = accumulated_df.to_dict('records') if not accumulated_df.empty else []
            reduced = reduced_df.to_dict('records') if not reduced_df.empty else []
            
            # Display results
            st.markdown("## 📊 Accumulation Trends")
            
            col1, col2 = st.columns(2)
            
            # Most Accumulated Stocks
            with col1:
                st.markdown("### 🔥 Most Accumulated Stocks")
                st.caption(f"Stocks added by most funds in last {lookback_period} month(s)")
                
                if accumulated:
                    # Bar chart
                    df_acc = pd.DataFrame(accumulated)
                    
                    fig = go.Figure(data=[
                        go.Bar(
                            x=df_acc['stock_name'] if 'stock_name' in df_acc.columns else df_acc.index,
                            y=df_acc['fund_count_change'] if 'fund_count_change' in df_acc.columns else df_acc['funds_added'],
                            text=df_acc['fund_count_change'] if 'fund_count_change' in df_acc.columns else df_acc['funds_added'],
                            textposition='auto',
                            marker_color='lightgreen',
                            hovertemplate='<b>%{x}</b><br>Added by %{y} funds<extra></extra>'
                        )
                    ])
                    fig.update_layout(
                        xaxis_title="Stock",
                        yaxis_title="Number of Funds Added",
                        height=400,
                        xaxis={'tickangle': -45},
                        showlegend=False
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Data table
                    st.markdown("#### 📋 Details")
                    
                    table_data = []
                    for item in accumulated[:10]:
                        if isinstance(item, dict):
                            stock = item.get('stock_name', 'Unknown')
                            change = item.get('fund_count_change', item.get('funds_added', 0))
                            current = item.get('current_fund_count', 'N/A')
                            score = item.get('accumulation_score', 0)
                        else:
                            stock = item
                            change = 'N/A'
                            current = 'N/A'
                            score = 'N/A'
                        
                        table_data.append({
                            "Stock": stock,
                            "Funds Added": change,
                            "Current Holdings": current,
                            "Score": f"{score:.1f}" if isinstance(score, (int, float)) else score
                        })
                    
                    df_table = pd.DataFrame(table_data)
                    st.dataframe(df_table, use_container_width=True, hide_index=True)
                    
                    st.success(f"✅ {len(accumulated)} stocks are being accumulated by mutual funds")
                else:
                    st.info("ℹ️ No significant accumulation detected in this period")
            
            # Most Reduced Stocks
            with col2:
                st.markdown("### 📉 Most Reduced Stocks")
                st.caption(f"Stocks sold by most funds in last {lookback_period} month(s)")
                
                if reduced:
                    # Bar chart
                    df_red = pd.DataFrame(reduced)
                    
                    fig = go.Figure(data=[
                        go.Bar(
                            x=df_red['stock_name'] if 'stock_name' in df_red.columns else df_red.index,
                            y=df_red['fund_count_change'].abs() if 'fund_count_change' in df_red.columns else df_red['funds_reduced'],
                            text=df_red['fund_count_change'].abs() if 'fund_count_change' in df_red.columns else df_red['funds_reduced'],
                            textposition='auto',
                            marker_color='lightcoral',
                            hovertemplate='<b>%{x}</b><br>Reduced by %{y} funds<extra></extra>'
                        )
                    ])
                    fig.update_layout(
                        xaxis_title="Stock",
                        yaxis_title="Number of Funds Reduced",
                        height=400,
                        xaxis={'tickangle': -45},
                        showlegend=False
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Data table
                    st.markdown("#### 📋 Details")
                    
                    table_data = []
                    for item in reduced[:10]:
                        if isinstance(item, dict):
                            stock = item.get('stock_name', 'Unknown')
                            change = item.get('fund_count_change', item.get('funds_reduced', 0))
                            current = item.get('current_fund_count', 'N/A')
                            score = item.get('reduction_score', 0)
                        else:
                            stock = item
                            change = 'N/A'
                            current = 'N/A'
                            score = 'N/A'
                        
                        table_data.append({
                            "Stock": stock,
                            "Funds Reduced": abs(change) if isinstance(change, (int, float)) else change,
                            "Current Holdings": current,
                            "Score": f"{abs(score):.1f}" if isinstance(score, (int, float)) else score
                        })
                    
                    df_table = pd.DataFrame(table_data)
                    st.dataframe(df_table, use_container_width=True, hide_index=True)
                    
                    st.warning(f"⚠️ {len(reduced)} stocks are being reduced by mutual funds")
                else:
                    st.info("ℹ️ No significant reduction detected in this period")
            
            st.markdown("---")
            
            # Interpretation
            st.markdown("### 💡 What Does This Mean?")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("""
                **🔥 Accumulation (Buying):**
                
                When multiple funds are adding a stock:
                - **Bullish Signal**: Fund managers see potential
                - **Increased Conviction**: More funds taking positions
                - **Research Opportunity**: Worth investigating why
                
                ⚠️ **Note**: Not investment advice, do your own research
                """)
            
            with col2:
                st.markdown("""
                **📉 Reduction (Selling):**
                
                When multiple funds are reducing a stock:
                - **Cautionary Signal**: Fund managers reducing exposure
                - **Profit Booking**: Or cutting losses
                - **Risk Warning**: Worth understanding the reasons
                
                ⚠️ **Note**: Could also be rebalancing or valuation concerns
                """)
            
            st.markdown("---")
            
            # Download options
            col1, col2 = st.columns(2)
            
            with col1:
                if accumulated:
                    df_acc_download = pd.DataFrame(accumulated)
                    csv_acc = df_acc_download.to_csv(index=False)
                    st.download_button(
                        label="📥 Download Accumulated Stocks CSV",
                        data=csv_acc,
                        file_name=f"accumulated_stocks_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv"
                    )
            
            with col2:
                if reduced:
                    df_red_download = pd.DataFrame(reduced)
                    csv_red = df_red_download.to_csv(index=False)
                    st.download_button(
                        label="📥 Download Reduced Stocks CSV",
                        data=csv_red,
                        file_name=f"reduced_stocks_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv"
                    )
        
        except Exception as e:
            st.error(f"❌ Error analyzing accumulation: {e}")
            logger.error(f"Accumulation analysis error: {e}", exc_info=True)

# Information section
if not analyze_btn:
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 What is Accumulation Analysis?
        
        **Accumulation analysis tracks which stocks mutual funds are buying or selling over time.**
        
        **Why It Matters:**
        - **Smart Money**: Fund managers have research teams
        - **Early Signals**: Spot trends before they're obvious
        - **Consensus View**: Multiple funds agreeing is significant
        - **Risk Awareness**: Know which stocks are being avoided
        """)
        
        st.markdown("""
        ### 📊 How to Read the Data
        
        **Accumulation Score:**
        - Higher = More funds adding the stock
        - Positive = Buying pressure
        - Negative = Selling pressure
        
        **Fund Count Change:**
        - Number of funds that added or reduced
        - Higher number = Stronger signal
        """)
    
    with col2:
        st.markdown("""
        ### ⚠️ Important Disclaimers
        
        **This is NOT investment advice:**
        
        - **Past ≠ Future**: Past buying doesn't guarantee returns
        - **Many Reasons**: Funds may buy/sell for various reasons
        - **Rebalancing**: Could be portfolio rebalancing, not stock quality
        - **Valuation**: Funds may exit due to high valuations
        - **Research Required**: Always do your own analysis
        """)
        
        st.markdown("""
        ### 💡 Pro Tips
        
        - **Look for Patterns**: Consistent accumulation over months
        - **Check Why**: Research why funds are buying/selling
        - **Combine Signals**: Use with other analysis tools
        - **Sector Context**: Consider sector-wide movements
        - **Time Horizon**: Match analysis period to your goals
        """)

# Footer
st.markdown("---")
st.caption(f"© 2026 MFunds AI | Accumulation data based on holdings changes | Not financial advice")
