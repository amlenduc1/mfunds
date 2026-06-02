# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the App

```powershell
# Activate the virtual environment first
.\venv\Scripts\Activate.ps1

# Start the Streamlit app
streamlit run app.py

# Or use the convenience script (activates venv, installs deps, then runs)
.\run_foundry.ps1
```

## Environment Setup

All Azure credentials live in `.env.azure` (not committed). Copy `.env.azure.example` and fill in your values. The app will fail at startup if `AZURE_SEARCH_ENDPOINT` and `AZURE_SEARCH_KEY` are missing — these are required for `src/search_client.py` and all Azure analytics engines.

Key variables:
- `AZURE_SEARCH_ENDPOINT` / `AZURE_SEARCH_KEY` / `AZURE_SEARCH_INDEX_NAME` — Azure AI Search (primary data store)
- `AZURE_OPENAI_ENDPOINT` / `AZURE_OPENAI_KEY` / `AZURE_OPENAI_CHAT_DEPLOYMENT` — GPT-4o-mini chat model
- `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` — `text-embedding-3-small` for vector search
- `AZURE_PROJECT_ENDPOINT` / `AZURE_AGENT_NAME` — Azure AI Foundry agent (AI Assistant page)

## Data Pipeline Scripts

Run these from the repo root with the venv activated:

```powershell
# Fetch latest AMFI NAV data and push to Azure Search
python scripts/fetch_amfi_2026_data.py
python scripts/update_nav_in_azure.py

# Update AUM data
python scripts/update_aum_data.py

# Create or update the Foundry agent
python scripts/create_agent.py
```

Diagnostic/check scripts (moved to `scripts/`) are prefixed `check_` or `test_` and are safe to run standalone for troubleshooting Azure Search data.

## Architecture Overview

### Data Store

**Azure AI Search** (`src/search_client.py` → `AzureSearchClient`) is the sole data store. The index `mfunds-holdings` holds fund metadata, NAV, AUM, expense ratios, 1Y/3Y/5Y returns, and pre-computed holdings/sectors as text fields for semantic search. All Streamlit pages query this via the singleton returned by `get_search_client()`.

### Analytics Engines

Three Azure-backed engines live in `src/analytics/`:
- `azure_overlap_engine.py` — pairwise Jaccard overlap across `mfunds-holdings-detailed` index
- `azure_sector_analyzer.py` — sector concentration analysis
- `azure_exposure_tracker.py` — per-stock exposure across funds

All are initialized with `@st.cache_resource` in the pages that use them.

### Streamlit Multi-Page Layout

`app.py` is the home page. Pages live in `pages/` and are auto-discovered by Streamlit:
| Page | Purpose |
|------|---------|
| `02_AI_Assistant.py` | Chat with the Azure AI Foundry agent (FoundryAgentClientV2) |
| `03_Overlap_Analyzer.py` | Pairwise overlap heatmap between selected funds |
| `05_Sector_Heatmap.py` | Sector concentration across a fund selection |
| `06_Exposure_Tracker.py` | Find which funds hold a given stock |
| `07_Accumulation_Trends.py` | Stock holding trends across funds over time |
| `08_Data_Management.py` | Azure Search index status, fund counts, data freshness |
| `09_Portfolio_Health_Check.py` | Composite A–F health score using all three azure engines |
| `10_Advanced_Financial_Planner.py` | Profile-based projections and SIP planning |

Every page must call `load_css()` and `render_sidebar_nav()` from `src/ui_utils.py` after `st.set_page_config(...)`.

### AI / LLM Layer

- **Azure AI Foundry agent** (`src/foundry_client_v2.py`, `FoundryAgentClientV2`): used by the AI Assistant page. Connects via `AIProjectClient` to a named agent hosted in Azure AI Projects. Prefers API key auth, falls back to `DefaultAzureCredential`.
- **Ollama** (`src/llm/ollama_client.py`): local LLM option (phi3 / llama3.1). Configured in `config.py`. Used by legacy SIP allocator and fund discovery modules; not used by current pages.

### Configuration

`config.py` has static defaults (OVERLAP_THRESHOLD, RISK_PROFILES, SIP limits, etc.) and reads a few env vars (DB_PATH, OLLAMA_URL). Azure credentials are **not** in `config.py` — they are always read from `.env.azure` via `dotenv` at the module level in each `src/` file that needs them.

## Diagnostic Scripts

The `check_*.py` and `debug_nav_parsing.py` files in the root are one-off inspection scripts for verifying Azure Search data integrity. They are not part of the app but are useful for troubleshooting data issues.
