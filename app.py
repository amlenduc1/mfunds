"""
MFunds AI - Main Application Entry Point
Intelligent Mutual Fund Advisor powered by Microsoft Azure AI Foundry
"""
import streamlit as st
from loguru import logger
from src.database.queries import DatabaseQueries
from datetime import datetime

# Page config - MUST be the first Streamlit command
st.set_page_config(
    page_title="MFunds AI - Intelligent Mutual Fund Advisor",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize Database  
@st.cache_resource
def get_db():
    try:
        return DatabaseQueries()
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return None

db = get_db()

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        background: linear-gradient(90deg, #1e3a8a, #3b82f6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .subtitle {
        font-size: 1.5rem;
        color: #64748b;
        margin-bottom: 2rem;
    }
    .feature-box {
        padding: 1.5rem;
        border-radius: 10px;
        background-color: #f1f5f9;
        margin-bottom: 1rem;
    }
    .metric-card {
        text-align: center;
        padding: 1rem;
        border-radius: 8px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<h1 class="main-header">🚀 MFunds AI</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Intelligent Mutual Fund Advisor Powered by Microsoft Azure AI Foundry</p>', unsafe_allow_html=True)

st.markdown("---")

# Welcome section
col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    ## Welcome to MFunds AI! 👋
    
    **Your AI-powered companion for smart mutual fund investing.**
    
    MFunds AI combines advanced analytics with Microsoft Azure AI Foundry to provide:
    
    - 🤖 **Conversational AI Assistant** - Ask questions in natural language
    - 📊 **Portfolio Analysis** - Deep insights into your investments
    - 💰 **Smart SIP Planning** - AI-powered allocation recommendations
    - 🔍 **Overlap Detection** - Avoid duplicate investments
    - 📈 **Market Intelligence** - Track fund manager activities
    
    ### 🎯 Getting Started
    
    1. **Explore the AI Assistant** - Start chatting with your fund advisor
    2. **Analyze Your Portfolio** - Use our analytics tools
    3. **Plan Your SIPs** - Get personalized allocation advice
    4. **Track Trends** - Stay ahead with accumulation analysis
    """)
    
    # Quick action buttons
    st.markdown("### 🚀 Quick Actions")
    
    col_a, col_b, col_c = st.columns(3)
    
    with col_a:
        if st.button("💬 Chat with AI", use_container_width=True, type="primary"):
            st.switch_page("pages/02_🤖_AI_Assistant.py")
    
    with col_b:
        if st.button("🔄 Check Overlap", use_container_width=True):
            st.switch_page("pages/03_🔄_Overlap_Analyzer.py")
    
    with col_c:
        if st.button("💰 Plan SIP", use_container_width=True):
            st.switch_page("pages/04_💰_SIP_Planner.py")

with col2:
    st.markdown("### 📊 Database Stats")
    
    if db:
        try:
            stats = db.get_database_stats()
            
            # Display metrics
            st.metric(
                label="📁 Total Schemes",
                value=f"{stats['total_funds']:,}",
                help="Total mutual fund schemes"
            )
            
            st.metric(
                label="✅ Active Schemes",
                value=f"{stats['active_funds']:,}",
                help="Currently active schemes"
            )
            
            st.metric(
                label="🏢 AMCs",
                value=f"{stats['total_amcs']:,}",
                help="Asset Management Companies"
            )
            
            st.metric(
                label="📊 With Holdings",
                value=f"{stats['funds_with_holdings']:,}",
                help="Schemes with holdings data"
            )
            
            # Connection status
            st.success("✅ Database Connected")
        except Exception as e:
            st.error(f"⚠️ Database Error: {e}")
    else:
        st.error("❌ Database Not Connected")
        st.info("Please check your database configuration")

st.markdown("---")

# Feature highlights
st.markdown("## 🌟 Platform Features")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    <div class="feature-box">
    <h3>🤖 AI-Powered Insights</h3>
    <p>Chat with GPT-4o-mini trained on mutual fund data. Get instant answers to your investment questions.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>🔄 Overlap Analysis</h3>
    <p>Identify common holdings between funds to build a truly diversified portfolio.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>💰 SIP Optimizer</h3>
    <p>Get AI-generated SIP allocations based on your risk profile and investment goals.</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-box">
    <h3>📊 Sector Heatmap</h3>
    <p>Visualize sector concentration across your portfolio to manage risk effectively.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>👁️ Exposure Tracker</h3>
    <p>Discover hidden stock exposures across multiple funds in your portfolio.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>📈 Accumulation Trends</h3>
    <p>Track which stocks mutual funds are accumulating or reducing.</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="feature-box">
    <h3>🎯 Smart Recommendations</h3>
    <p>AI-powered fund suggestions based on comprehensive analysis and market data.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>📂 Data Management</h3>
    <p>Easy tools to update scheme lists and fetch latest holdings data.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-box">
    <h3>☁️ Cloud-Powered</h3>
    <p>Built on Microsoft Azure AI Foundry for enterprise-grade reliability.</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Technology section
st.markdown("## ⚙️ Powered By")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    **🤖 AI Models**
    - GPT-4o-mini
    - Azure AI Foundry
    - Vector Search
    """)

with col2:
    st.markdown("""
    **☁️ Cloud Platform**
    - Azure AI Search
    - Azure Blob Storage
    - Cognitive Services
    """)

with col3:
    st.markdown("""
    **📊 Data Sources**
    - AMFI (Official)
    - Yahoo Finance
    - NSE/BSE Data
    """)

with col4:
    st.markdown("""
    **🛠️ Technology**
    - Python 3.11+
    - Streamlit
    - SQLite
    - Plotly
    """)

st.markdown("---")

# Sidebar navigation info
with st.sidebar:
    st.markdown("## 📚 Navigation")
    st.info("""
    Use the sidebar to navigate between different features:
    
    - **🏠 Home** - This page
    - **🤖 AI Assistant** - Chat interface
    - **🔄 Overlap Analyzer** - Compare funds
    - **💰 SIP Planner** - Plan investments
    - **📊 Sector Heatmap** - Sector analysis
    - **👁️ Exposure Tracker** - Stock exposure
    - **📈 Accumulation Trends** - Market trends
    - **📂 Data Management** - Manage data
    """)
    
    st.markdown("---")
    
    st.markdown("### 💡 Quick Tips")
    st.success("""
    **New to MFunds AI?**
    
    1. Start with the AI Assistant
    2. Ask about fund types
    3. Try the SIP Planner
    4. Explore analytics tools
    """)
    
    st.markdown("---")
    
    st.caption(f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    st.caption("© 2026 MFunds AI")

# Footer
st.markdown("---")

col1, col2, col3 = st.columns([1, 2, 1])

with col1:
    st.caption("© 2026 MFunds AI")

with col2:
    st.caption("Powered by Microsoft Azure AI Foundry")

with col3:
    st.caption(f"Version 2.0")

# Disclaimer
with st.expander("⚠️ Important Disclaimer"):
    st.warning("""
    **Investment Disclaimer:**
    
    This application is for informational and educational purposes only.
    
    - **Not Financial Advice**: Content should not be treated as investment advice
    - **Do Your Research**: Always conduct your own analysis before investing
    - **Consult Professionals**: Seek advice from certified financial advisors
    - **Market Risks**: Mutual fund investments are subject to market risks
    - **No Guarantees**: Past performance does not guarantee future results
    - **Liability**: The developers assume no liability for investment decisions made using this tool
    
    Read all scheme-related documents carefully before investing.
    """)
