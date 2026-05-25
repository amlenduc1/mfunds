# AMC Holdings Ingestion System

Automated system for downloading, parsing, normalizing, and indexing mutual fund holdings data from AMC websites into Azure AI Search.

## 🏗️ Architecture

```
RAW FILES → PARSERS → NORMALIZER → AZURE BLOB → AZURE AI SEARCH
```

### Data Flow

1. **Download**: Fetch portfolio disclosure files from AMC websites (PDF/Excel)
2. **Parse**: Extract holdings using format-specific parsers
3. **Normalize**: Standardize to canonical schema with data quality scoring
4. **Store**: Upload raw files and processed JSON to Azure Blob Storage
5. **Index**: Index normalized holdings into Azure AI Search for querying

## 📁 Project Structure

```
mf-holdings/
├── config/
│   └── amc_sources.yaml         # AMC configurations (URLs, parsing rules)
├── downloaders/
│   └── amc_downloader.py        # Download files from AMC websites
├── parsers/
│   ├── excel_parser.py          # Parse XLSX/XLS files
│   ├── pdf_parser.py            # Parse PDF files using pdfplumber
│   └── normalizer.py            # Normalize to canonical schema
├── azure/
│   ├── blob_uploader.py         # Upload to Azure Blob Storage
│   └── ai_search_indexer.py    # Index to Azure AI Search
├── agents/
│   └── url_discovery_agent.py   # AI agent for URL discovery (future)
├── main.py                      # Main pipeline orchestrator
└── requirements.txt             # Python dependencies
```

## 📋 Canonical Schema

All holdings are normalized to this schema:

```python
{
    'id': str,                    # Unique identifier (UUID)
    'amc': str,                   # AMC name
    'amc_code': str,              # AMC code (e.g., HDFC, ICICI)
    'scheme_name': str,           # Mutual fund scheme name
    'scheme_code': str,           # Scheme code (optional)
    'report_date': str,           # Report date (YYYY-MM-DD)
    'security_name': str,         # Security/stock name
    'isin': str,                  # ISIN code (validated format)
    'sector': str,                # Standardized sector name
    'asset_type': str,            # Equity/Debt/Cash/REITs/InvITs
    'quantity': float,            # Number of shares/units
    'market_value': float,        # Market value in INR
    'weight_pct': float,          # Portfolio weight (0-100)
    'data_quality_score': float,  # Quality score (0-1)
    'created_at': str             # Timestamp
}
```

## 🚀 Installation

### 1. Install Dependencies

```bash
cd c:\source\mfunds\mf-holdings
pip install -r requirements.txt
```

### 2. Configure Azure Credentials

Set environment variables in `.env.azure` or system environment:

```bash
# Azure Storage
AZURE_STORAGE_CONNECTION_STRING=<your-connection-string>

# Azure AI Search
AZURE_SEARCH_ENDPOINT=https://search-mfunds-1366.search.windows.net
AZURE_SEARCH_API_KEY=<your-api-key>
```

### 3. Configure AMC Sources

Edit `config/amc_sources.yaml` to add/update AMC sources:

```yaml
amc_sources:
  - name: HDFC Mutual Fund
    code: HDFC
    url: https://www.hdfcfund.com/docs/portfolio-disclosure.xlsx
    type: excel
    enabled: true
    priority: 1  # Higher priority = processed first
```

## 📝 Usage

### Process All Enabled AMCs

```bash
python main.py
```

### Process Specific AMCs

```bash
python main.py --amc HDFC ICICI SBI
```

### Process Only Priority 1 AMCs

```bash
python main.py --priority 1
```

### Create Azure Search Index

```bash
python main.py --create-index
```

### Local Processing Only (Skip Azure)

```bash
python main.py --no-azure
```

## 🔍 Azure AI Search Index

### Index Name
`mfunds-holdings-detailed`

### Searchable Fields
- `security_name`: Full-text search on security names
- `scheme_name`: Full-text search on scheme names
- `sector`: Full-text search on sectors

### Filterable Fields
- `amc_code`: Filter by AMC
- `asset_type`: Filter by asset type (Equity/Debt/Cash)
- `sector`: Filter by sector
- `isin`: Filter by ISIN
- `report_date`: Filter by report date
- `weight_pct`: Range filters on portfolio weight
- `data_quality_score`: Filter by data quality

### Example Queries

```python
from azure.ai_search_indexer import HoldingsSearchIndexer

indexer = HoldingsSearchIndexer()

# Get all holdings for HDFC AMC
hdfc_holdings = indexer.get_holdings_by_amc('HDFC')

# Get all funds holding a specific security
reliance_holdings = indexer.get_holdings_by_security('INE002A01018')

# Get IT sector exposure across all funds
it_holdings = indexer.get_sector_exposure('Information Technology')

# Custom search
results = indexer.search_holdings(
    query="reliance",
    filters="asset_type eq 'Equity' and weight_pct gt 5.0",
    top=100
)
```

## 🤖 AI Agent Integration (Future)

The `agents/` folder is prepared for Azure AI Foundry agent integration:

### Planned Capabilities
1. **URL Discovery**: Detect when AMC URLs change
2. **Format Detection**: Identify file formats and table structures
3. **Header Normalization**: Map diverse column names to standard schema
4. **Data Validation**: Detect anomalies and data quality issues
5. **Enrichment**: Add missing sector/ISIN data using external APIs

## 📊 Data Quality Scoring

The normalizer calculates a quality score (0-1) based on field completeness:

| Field | Weight |
|-------|--------|
| ISIN present | 30% |
| Sector present | 20% |
| Weight % present | 30% |
| Quantity present | 10% |
| Market value present | 10% |

**High Quality** (>0.8): All critical fields present  
**Medium Quality** (0.5-0.8): Some missing fields  
**Low Quality** (<0.5): Many missing fields

## 🛠️ Configuration Options

### amc_sources.yaml

```yaml
# AMC source configuration
amc_sources:
  - name: string           # Display name
    code: string           # Unique code (3-6 chars)
    url: string            # Download URL
    type: enum             # pdf|excel|xlsx|xls
    enabled: boolean       # Process this AMC?
    priority: int          # 1=highest, 3=lowest

# Column header mappings
parsing:
  header_mappings:
    security_name:
      - "security name"
      - "scrip name"
      - "name of the security"
    isin:
      - "isin"
      - "isin code"
    # ... more mappings

# Azure configuration
azure:
  storage_connection_string: env:AZURE_STORAGE_CONNECTION_STRING
  raw_container: mf-holdings-raw
  processed_container: mf-holdings-processed
  search_endpoint: env:AZURE_SEARCH_ENDPOINT
  search_api_key: env:AZURE_SEARCH_API_KEY
  holdings_index_name: mfunds-holdings-detailed

# Storage settings
storage:
  local_temp_dir: ./downloads
  retention_days: 30  # Clean up old downloads
```

## 🔄 Delta Processing (Future)

Planned features for incremental processing:

1. **Change Detection**: Compare file hashes to skip unchanged files
2. **Incremental Indexing**: Only index new/updated holdings
3. **Historical Tracking**: Maintain holdings history over time
4. **Deduplication**: Handle duplicate entries across periods

## 📈 Monitoring & Logging

Logs are output to console with rich formatting:

```
12:34:56 | INFO     | Processing: HDFC Mutual Fund (HDFC)
12:34:57 | SUCCESS  | ✅ Downloaded: portfolio.xlsx
12:34:58 | SUCCESS  | ✅ Parsed 523 holdings
12:34:59 | INFO     |    Quality Score: 0.87
12:35:00 | SUCCESS  | ✅ Indexed 523 holdings
```

## 🧪 Testing

### Test Individual Components

```bash
# Test Excel parser
python parsers/excel_parser.py

# Test PDF parser
python parsers/pdf_parser.py

# Test normalizer
python parsers/normalizer.py

# Test Azure indexer
python azure/ai_search_indexer.py
```

### Test with Sample Data

```python
from parsers.excel_parser import ExcelParser

parser = ExcelParser()
holdings = parser.parse(
    filepath='test_file.xlsx',
    amc_name='Test AMC',
    amc_code='TEST'
)

print(f"Extracted {len(holdings)} holdings")
```

## 📚 Documentation

- [Azure AI Search Documentation](https://learn.microsoft.com/azure/search/)
- [Azure Blob Storage Documentation](https://learn.microsoft.com/azure/storage/blobs/)
- [pdfplumber Documentation](https://github.com/jsvine/pdfplumber)

## 🤝 Contributing

To add a new AMC:

1. Add configuration to `config/amc_sources.yaml`
2. Test with `python main.py --amc NEW_AMC_CODE`
3. Verify holdings in Azure Search
4. Update header mappings if needed

## 📄 License

See parent project LICENSE file.

## 🐛 Troubleshooting

### "Azure SDK not installed"
```bash
pip install azure-storage-blob azure-search-documents
```

### "Could not detect any standard columns"
- Check `parsing.header_mappings` in `config/amc_sources.yaml`
- Add variations of column names used by that AMC

### "No tables found in PDF"
- Verify PDF contains actual tables (not scanned images)
- Consider using OCR preprocessing if needed

### "Index not found"
```bash
python main.py --create-index
```

---

**Last Updated**: May 2026  
**Version**: 1.0.0
