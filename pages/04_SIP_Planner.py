"""
MFunds AI - SIP Planner Page
Smart SIP allocation based on risk profile and investment horizon
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from src.search_client import get_search_client
from src.analytics.sip_allocator import SIPAllocator
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime
import json

try:
    from src.foundry_client_v2 import FoundryAgentClientV2
    FOUNDRY_AVAILABLE = True
except Exception as e:
    logger.warning(f"Foundry client not available: {e}")
    FOUNDRY_AVAILABLE = False

# Page config
st.set_page_config(
    page_title="MFunds AI - SIP Planner",
    page_icon="💰",
    layout="wide"
)

# Initialize Database and Search
@st.cache_resource
def get_db():
    return DatabaseQueries()

@st.cache_resource
def get_search():
    return get_search_client()

@st.cache_resource
def get_agent():
    if not FOUNDRY_AVAILABLE:
        return None
    try:
        return FoundryAgentClientV2()
    except Exception as e:
        logger.error(f"Failed to initialize Foundry agent: {e}")
        return None

db = get_db()
search = get_search()
agent = get_agent()

# Title
st.title("💰 Smart SIP Planner")
st.markdown("### AI-Powered SIP Allocation - Powered by Azure AI Search & Foundry")
st.markdown("---")

# Mode selection
col_mode1, col_mode2 = st.columns([1, 3])
with col_mode1:
    use_ai_agent = st.toggle("🤖 AI Agent Mode", value=True, help="Use AI agent for intelligent reasoning and recommendations")

with col_mode2:
    if use_ai_agent and agent:
        st.info("✨ **AI Agent Enabled**: The agent will reason through fund selection and provide detailed explanations")
    elif use_ai_agent and not agent:
        st.warning("⚠️ AI Agent not available. Using rule-based allocation instead.")
        use_ai_agent = False
    else:
        st.info("📊 **Rule-Based Mode**: Using algorithmic fund selection based on predefined criteria")

st.markdown("---")

# Input section
st.markdown("## 📝 Your Investment Details")

col1, col2, col3 = st.columns(3)

with col1:
    monthly_amount = st.slider(
        "Monthly SIP Amount (₹)",
        min_value=500,
        max_value=100000,
        value=10000,
        step=500,
        help="How much you want to invest monthly"
    )

with col2:
    risk_profile = st.selectbox(
        "Risk Profile",
        options=["Conservative", "Moderate", "Aggressive"],
        index=1,
        help="Your risk tolerance level"
    )

with col3:
    investment_horizon = st.slider(
        "Investment Horizon (Years)",
        min_value=1,
        max_value=30,
        value=10,
        step=1,
        help="How long you plan to invest"
    )

# Risk profile descriptions
risk_descriptions = {
    "Conservative": "Lower risk, stable returns, higher allocation to debt funds",
    "Moderate": "Balanced risk-return, mix of equity and debt funds",
    "Aggressive": "Higher risk, growth-focused, higher allocation to equity funds"
}

st.info(f"**{risk_profile}:** {risk_descriptions[risk_profile]}")

get_recommendations_btn = st.button("🎯 Get Recommendations", type="primary", use_container_width=True)

st.markdown("---")

# Analysis section
if get_recommendations_btn:
    
    # AI Agent Mode
    if use_ai_agent and agent:
        st.markdown("## 🤖 AI Agent Reasoning")
        
        with st.spinner("🧠 Agent is analyzing funds and reasoning through recommendations..."):
            try:
                # Create prompt for AI agent with context
                agent_prompt = f"""You are an expert mutual fund advisor. A client wants to start a SIP with the following details:

- **Monthly SIP Amount**: ₹{monthly_amount:,}
- **Risk Profile**: {risk_profile}
- **Investment Horizon**: {investment_horizon} years

**Your Task:**
1. Search Azure AI Search to find suitable mutual funds from the available 2,800+ funds
2. Reason through fund selection based on:
   - Risk profile alignment (Conservative = more debt/hybrid, Aggressive = more equity)
   - Fund quality metrics (AUM, expense ratio, returns)
   - Diversification across categories and AMCs
   - Direct plans to minimize costs
3. Recommend 5-8 funds with specific allocation amounts (totaling ₹{monthly_amount:,})
4. Provide detailed reasoning for each recommendation
5. Explain how this portfolio aligns with the client's risk profile and goals

**Target Allocation by Risk Profile:**
- Conservative: 60% Debt, 30% Equity, 10% Hybrid
- Moderate: 60% Equity, 30% Debt, 10% Hybrid
- Aggressive: 80% Equity, 10% Debt, 10% Hybrid

**Output Format:**
Provide a structured response with:
1. Overall strategy and reasoning
2. Detailed fund recommendations with:
   - Fund name
   - Category
   - AMC
   - Allocated amount (₹)
   - Percentage of total
   - Rationale for selection
3. Risk analysis and diversification summary
4. Expected outcomes and recommendations

Use Azure AI Search to find real funds. Be specific and data-driven in your recommendations."""

                # Get response from agent
                response = agent.send_message(agent_prompt)
                
                # Display agent's reasoning in an expandable section
                with st.expander("📖 **View AI Agent's Reasoning Process**", expanded=True):
                    st.markdown(response)
                
                # Try to extract fund recommendations from the response
                st.markdown("---")
                st.markdown("## 📊 Recommended Portfolio")
                
                # Parse the response to extract fund details (this is a simple implementation)
                # In production, you'd want more structured output from the agent
                st.info("💡 **Tip**: The AI agent has provided personalized recommendations above based on real-time fund analysis. Review the reasoning section to understand why each fund was selected.")
                
                # Option to also show rule-based comparison
                with st.expander("🔍 Compare with Rule-Based Allocation"):
                    st.markdown("**Rule-Based Algorithm Results:**")
                    sip_allocator = SIPAllocator(db.session, search_client=search)
                    result = sip_allocator.recommend_sip_allocation(
                        monthly_amount=monthly_amount,
                        risk_profile=risk_profile.lower(),
                        investment_horizon_years=investment_horizon
                    )
                    
                    if result.get('allocations'):
                        allocations_df = pd.DataFrame(result['allocations'])
                        st.dataframe(
                            allocations_df[['scheme_name', 'category', 'amount', 'percentage']],
                            hide_index=True,
                            use_container_width=True
                        )
                
            except Exception as e:
                st.error(f"❌ Error with AI agent: {e}")
                logger.error(f"AI agent error: {e}", exc_info=True)
                st.info("Falling back to rule-based allocation...")
                use_ai_agent = False
    
    # Rule-Based Mode (fallback or user choice)
    if not use_ai_agent or not agent:
        with st.spinner("Analyzing funds and creating optimal allocation..."):
            try:
                # Get recommendations from SIP Allocator with Azure AI Search
                sip_allocator = SIPAllocator(db.session, search_client=search)
                result = sip_allocator.recommend_sip_allocation(
                    monthly_amount=monthly_amount,
                    risk_profile=risk_profile.lower(),
                    investment_horizon_years=investment_horizon
                )
                
                allocations = result['allocations']
                metrics = result['metrics']
                
                if not allocations:
                    st.warning("⚠️ No suitable funds found for allocation. Please check database.")
                    st.stop()
                
                # Display key metrics
                st.markdown("## 📊 Recommended Allocation")
                
                col1, col2, col3 = st.columns(3)
            
                with col1:
                    st.metric(
                        label="Number of Funds",
                        value=len(allocations),
                        help="Diversified across multiple funds"
                    )
                
                with col2:
                    st.metric(
                        label="Diversification Score",
                        value=f"{metrics['diversification_score']:.1f}%",
                        help="Higher is better diversification"
                    )
                
                with col3:
                    avg_overlap = metrics.get('average_overlap', 0)
                    st.metric(
                        label="Average Overlap",
                        value=f"{avg_overlap:.1f}%",
                        help="Lower overlap means better diversification"
                    )
                
                st.markdown("---")
                
                # Visual charts
                col1, col2 = st.columns(2)
            
                with col1:
                    # Pie chart for allocation
                    st.markdown("### 📊 Allocation Distribution")
                    
                    df_alloc = pd.DataFrame(allocations)
                    
                    fig = px.pie(
                        df_alloc,
                        values='amount',
                        names='scheme_name',
                        title=f'Monthly SIP: ₹{monthly_amount:,}',
                        hole=0.4
                    )
                    fig.update_traces(textposition='inside', textinfo='percent+label')
                    fig.update_layout(height=400)
                    st.plotly_chart(fig, use_container_width=True)
            
                with col2:
                    # Bar chart by category
                    st.markdown("### 📈 Allocation by Category")
                    
                    category_amounts = {}
                    for alloc in allocations:
                        cat = alloc.get('category', 'Unknown')
                        category_amounts[cat] = category_amounts.get(cat, 0) + alloc['amount']
                    
                    fig = go.Figure(data=[
                        go.Bar(
                            x=list(category_amounts.keys()),
                            y=list(category_amounts.values()),
                            text=[f"₹{v:,.0f}" for v in category_amounts.values()],
                            textposition='auto',
                            marker_color='lightblue'
                        )
                    ])
                    fig.update_layout(
                        title="Amount by Fund Category",
                        xaxis_title="Category",
                        yaxis_title="Amount (₹)",
                        height=400
                    )
                    st.plotly_chart(fig, use_container_width=True)
            
                st.markdown("---")
                
                # Allocation table
                st.markdown("### 📋 Detailed Allocation")
                
                # Prepare table data
                table_data = []
                for alloc in allocations:
                    table_data.append({
                        "Fund Name": alloc['scheme_name'],
                        "AMC": alloc.get('amc', 'N/A'),
                        "Category": alloc.get('category', 'N/A'),
                        "Amount (₹)": f"₹{alloc['amount']:,.0f}",
                        "Percentage": f"{alloc['percentage']:.1f}%",
                        "Expense Ratio": f"{alloc.get('expense_ratio', 0):.2f}%"
                    })
                
                df_table = pd.DataFrame(table_data)
                st.dataframe(df_table, use_container_width=True, hide_index=True)
                
                # Download button
                csv = df_table.to_csv(index=False)
                st.download_button(
                    label="📥 Download Allocation as CSV",
                    data=csv,
                    file_name=f"sip_allocation_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
            
                st.markdown("---")
                
                # Rationale
                if 'rationale' in result and result['rationale']:
                    st.markdown("### 💡 Why This Allocation?")
                    st.info(result['rationale'])
                else:
                    st.markdown("### 💡 Allocation Rationale")
                    
                    if risk_profile == "Conservative":
                        st.info("""
                        **Conservative Strategy:**
                        - Higher allocation to debt and hybrid funds for stability
                        - Focus on capital preservation with moderate growth
                        - Suitable for risk-averse investors or near-retirement goals
                        """)
                    elif risk_profile == "Moderate":
                        st.info("""
                        **Balanced Strategy:**
                        - Mix of equity and debt funds
                        - Aims for growth with managed risk
                        - Suitable for medium-term goals (5-10 years)
                        """)
                    else:  # Aggressive
                        st.info("""
                        **Growth Strategy:**
                        - Higher equity allocation for maximum growth potential
                        - Accepts short-term volatility for long-term gains
                        - Suitable for long-term wealth creation (10+ years)
                        """)
            
                # Additional insights
                st.markdown("### 🎯 Key Highlights")
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    total_funds = len(allocations)
                    if total_funds >= 5:
                        st.success("✅ Well Diversified")
                    elif total_funds >= 3:
                        st.info("ℹ️ Moderately Diversified")
                    else:
                        st.warning("⚠️ Limited Diversification")
                
                with col2:
                    if metrics['diversification_score'] >= 80:
                        st.success("✅ Excellent Diversification Score")
                    elif metrics['diversification_score'] >= 60:
                        st.info("ℹ️ Good Diversification")
                    else:
                        st.warning("⚠️ Could Be Better")
                
                with col3:
                    if avg_overlap < 30:
                        st.success("✅ Low Overlap Between Funds")
                    elif avg_overlap < 50:
                        st.info("ℹ️ Moderate Overlap")
                    else:
                        st.warning("⚠️ High Overlap Detected")
                
            except Exception as e:
                st.error(f"❌ Error generating recommendations: {e}")
                logger.error(f"SIP allocation error: {e}", exc_info=True)

# Information section
if not get_recommendations_btn or 'result' not in locals():
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🎯 What is SIP?
        
        **Systematic Investment Plan (SIP)** is a disciplined way to invest in mutual funds:
        
        - **Regular Investing**: Fixed amount every month
        - **Rupee Cost Averaging**: Buy more units when prices are low
        - **Power of Compounding**: Long-term wealth creation
        - **Disciplined Approach**: Removes emotional investing
        """)
        
        st.markdown("""
        ### 📈 Risk Profiles Explained
        
        **Conservative:**
        - 20-40% equity, 60-80% debt
        - Lower risk, stable returns
        - Short to medium term goals
        
        **Moderate:**
        - 50-70% equity, 30-50% debt
        - Balanced risk-return
        - Medium to long term goals
        
        **Aggressive:**
        - 80-100% equity
        - Higher risk, higher potential returns
        - Long term wealth creation
        """)
    
    with col2:
        st.markdown("""
        ### 💡 How Our Algorithm Works
        
        **Our AI considers:**
        
        1. **Risk Profile**: Matches fund categories to your risk tolerance
        2. **Diversification**: Selects funds with minimal overlap
        3. **Performance**: Considers historical returns and ratings
        4. **Cost**: Factors in expense ratios
        5. **Portfolio Balance**: Ensures proper asset allocation
        """)
        
        st.markdown("""
        ### ✅ Best Practices
        
        - **Start Early**: Time in market beats timing the market
        - **Stay Invested**: Don't stop SIPs during market downturns
        - **Review Annually**: Rebalance if needed
        - **Increase Gradually**: Step up SIP with income growth
        - **Long Term View**: Give your investments time to grow
        """)

# Footer
st.markdown("---")
st.caption("© 2026 MFunds AI | This is not financial advice. Please consult a financial advisor before investing.")
