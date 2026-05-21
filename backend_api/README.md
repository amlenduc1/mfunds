# Backend API - Azure Functions

FastAPI backend deployed as Azure Functions for MFunds AI platform.

## Architecture

```
Yahoo Finance → Backend API → Azure AI Search → Azure Foundry Agent
                    ↓
                Streamlit Client
```

## Endpoints

### Health Check
- `GET /` - Health check
- `GET /api/health` - Detailed health status

### Fund Data
- `GET /api/funds` - List all funds (with filters)
- `GET /api/funds/{scheme_code}` - Get fund details
- `POST /api/search` - Semantic search

### Analytics
- `POST /api/overlap` - Calculate portfolio overlap
- `POST /api/sip-planner` - Generate SIP allocation plan
- `POST /api/sector-analysis` - Analyze sector exposure
- `POST /api/exposure-tracker` - Track stock exposure
- `POST /api/accumulation-trends` - Get accumulation trends

### Data Management
- `GET /api/data/status` - Get index statistics
- `POST /api/data/refresh` - Refresh data from Yahoo Finance
- `GET /api/categories` - Get all categories
- `GET /api/amcs` - Get all AMCs

## Local Development

```powershell
# Install dependencies
cd backend_api
pip install -r requirements.txt

# Run locally with Uvicorn
uvicorn main:app --reload --port 8000

# Or with Azure Functions Core Tools
func start
```

## Deployment to Azure

```powershell
# Deploy to Azure Functions
.\deploy-backend.ps1
```

## Environment Variables

Required in Azure Functions App Settings:
- `AZURE_SEARCH_ENDPOINT`
- `AZURE_SEARCH_KEY`
- `AZURE_SEARCH_INDEX_NAME`
- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_KEY`
- `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`
- `AZURE_OPENAI_API_VERSION`

## Caching

Currently uses in-memory caching. For production with multiple instances, upgrade to Azure Redis Cache in `services/cache_service.py`.

## Cost Estimate

- Azure Functions (Consumption): ~$0-5/month
- Scales automatically with demand
- Free tier: 1M executions/month
