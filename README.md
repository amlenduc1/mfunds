# 🚀 MFunds AI - Intelligent Mutual Fund Advisor

An AI-powered mutual fund analysis and advisory platform built with **Microsoft Azure AI**, **Streamlit**, and **Python**. Provides intelligent fund recommendations, portfolio analysis, and AI-driven insights using Azure AI Foundry agents and Azure AI Search.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Azure AI](https://img.shields.io/badge/Azure%20AI-Foundry-0078D4)
![Streamlit](https://img.shields.io/badge/Streamlit-1.45-FF4B4B)
![License](https://img.shields.io/badge/License-MIT-green)

## ✨ Features

### 🤖 AI-Powered Features
- **AI Assistant**: Chat with GPT-4o agent for personalized fund advice
- **Smart SIP Planner**: AI ReAct agent that reasons through optimal SIP allocation
- **Semantic Search**: Natural language fund discovery with Azure AI Search
- **Intelligent Recommendations**: Context-aware fund suggestions based on risk profile

### 📊 Advanced Analytics
- **Portfolio Overlap Analyzer**: Identify duplicate holdings across funds
- **Sector Exposure Heatmap**: Visualize sector concentration risks
- **Hidden Exposure Tracker**: Discover indirect stock holdings
- **Accumulation Trends**: Track institutional accumulation patterns

### 🔍 Fund Discovery
- **Azure AI Search Integration**: Fast, semantic search across 2,800+ funds
- **Advanced Filtering**: By category, AMC, AUM, expense ratio, returns
- **Real-time Data**: Updated fund metrics and holdings

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Streamlit UI                          │
│  (Multi-page app with 8 analysis modules)              │
└──────────────────┬──────────────────────────────────────┘
                   │
    ┌──────────────┴──────────────┐
    │                             │
┌───▼──────────┐      ┌──────────▼───────┐
│ Azure AI     │      │ Azure AI Search  │
│ Foundry      │      │ (2,800+ funds)   │
│ - GPT-4o     │      │ - Semantic       │
│ - ReAct      │      │ - Hybrid         │
│ - Tools      │      │ - Vector         │
└───┬──────────┘      └──────────┬───────┘
    │                             │
    └──────────────┬──────────────┘
                   │
           ┌───────▼────────┐
           │  SQLite DB     │
           │  - Holdings    │
           │  - NAV History │
           │  - Analytics   │
           └────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- Azure subscription
- Azure AI Foundry project
- Azure AI Search service

### 1. Clone Repository
```bash
git clone https://github.com/YOUR_USERNAME/mfunds-ai.git
cd mfunds-ai
```

### 2. Install Dependencies
```bash
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

pip install -r requirements.txt
```

### 3. Configure Environment
```bash
# Copy sample environment file
copy .env.sample .env.foundry

# Edit .env.foundry with your Azure credentials
# - Azure AI Foundry endpoint and API key
# - Azure AI Search endpoint and admin key
```

### 4. Initialize Database
```bash
# Initialize database schema
python scripts/init_database.py

# Fetch mutual fund data
python scripts/fetch_mf_data.py
python scripts/fetch_holdings.py
```

### 5. Ingest to Azure AI Search
```bash
# Upload fund data to Azure AI Search
python scripts/ingest_to_azure_search.py
```

### 6. Run Application
```bash
streamlit run app.py
```

Open browser at `http://localhost:8501`

## 📋 Configuration

### Azure AI Foundry Setup
1. Create project at [ai.azure.com](https://ai.azure.com)
2. Deploy GPT-4o model
3. Create agent with Azure AI Search tool
4. Copy endpoint and API key to `.env.foundry`

### Azure AI Search Setup
1. Create search service in [Azure Portal](https://portal.azure.com)
2. Choose Basic tier ($75/month) or Free tier (development)
3. Run `azure-search-setup.ps1` to create index
4. Copy endpoint and admin key to `.env.foundry`

See [AZURE_SEARCH_INTEGRATION.md](AZURE_SEARCH_INTEGRATION.md) for detailed integration guide.

## 📁 Project Structure

```
mfunds-ai/
├── app.py                      # Main Streamlit entry point
├── config.py                   # Application configuration
├── requirements.txt            # Python dependencies
├── .env.sample                 # Environment template
│
├── pages/                      # Streamlit pages
│   ├── 01_Home.py             # Dashboard with featured funds
│   ├── 02_AI_Assistant.py     # Chat with Foundry agent
│   ├── 03_Overlap_Analyzer.py # Portfolio overlap analysis
│   ├── 04_SIP_Planner.py      # AI-powered SIP allocation
│   ├── 05_Sector_Heatmap.py   # Sector exposure visualization
│   ├── 06_Exposure_Tracker.py # Hidden stock exposure
│   ├── 07_Accumulation_Trends.py
│   └── 08_Data_Management.py  # Database management
│
├── src/
│   ├── search_client.py       # Azure AI Search client
│   ├── foundry_client_v2.py   # Foundry agent client
│   ├── api_client.py          # Backend API client
│   │
│   ├── analytics/             # Analytics engines
│   │   ├── overlap_engine.py
│   │   ├── sector_analyzer.py
│   │   ├── exposure_tracker.py
│   │   └── sip_allocator.py
│   │
│   ├── database/              # Database models & queries
│   │   ├── models.py
│   │   └── queries.py
│   │
│   └── data_ingestion/        # Data scrapers
│       ├── amfi_scraper.py
│       └── yahoo_finance_client.py
│
├── scripts/                    # Utility scripts
│   ├── init_database.py       # Initialize DB schema
│   ├── fetch_mf_data.py       # Fetch fund data
│   ├── fetch_holdings.py      # Fetch holdings data
│   ├── ingest_to_azure_search.py  # Upload to search
│   └── create_agent.py        # Create Foundry agent
│
└── data/                       # SQLite database (gitignored)
    └── mfunds.db
```

## 🔧 Key Technologies

- **Azure AI Foundry**: Hosted AI agents with GPT-4o
- **Azure AI Search**: Semantic + hybrid search with vector embeddings
- **Streamlit**: Interactive web UI framework
- **SQLAlchemy**: Database ORM
- **Plotly**: Interactive visualizations
- **Pandas**: Data analysis

## 📊 Database Schema

- **mutual_fund_schemes**: Fund metadata (scheme_name, AMC, category, NAV, AUM, etc.)
- **holdings**: Individual stock holdings per fund
- **sector_allocations**: Sector-wise allocation
- **nav_history**: Historical NAV data

## 🎯 Use Cases

1. **Individual Investors**: Find suitable funds, analyze portfolio overlap
2. **Financial Advisors**: Generate client-specific fund recommendations
3. **Researchers**: Analyze market trends and fund performance
4. **Portfolio Managers**: Track sector exposure and risk concentration

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file.

## 🙏 Acknowledgments

- **Microsoft Azure AI**: For Foundry platform and AI Search
- **AMFI**: For mutual fund data
- **Yahoo Finance**: For supplementary fund information

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

**Built with ❤️ using Microsoft Azure AI**
