# Contributing to MFunds AI

Thank you for your interest in contributing to MFunds AI! This document provides guidelines for contributing to the project.

## 🤝 How to Contribute

### Reporting Bugs
1. Check if the bug has already been reported in [Issues](https://github.com/YOUR_USERNAME/mfunds-ai/issues)
2. If not, create a new issue with:
   - Clear title and description
   - Steps to reproduce
   - Expected vs actual behavior
   - Screenshots if applicable
   - Environment details (OS, Python version, etc.)

### Suggesting Enhancements
1. Open an issue with the `enhancement` label
2. Describe the feature and its benefits
3. Provide examples of how it would work

### Pull Requests
1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes
4. Write/update tests if applicable
5. Update documentation
6. Commit with clear messages: `git commit -m "Add feature: description"`
7. Push to your fork: `git push origin feature/your-feature-name`
8. Open a Pull Request

## 📝 Development Setup

### Prerequisites
- Python 3.12+
- Azure subscription (for Azure AI features)
- Git

### Setup Steps
```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/mfunds-ai.git
cd mfunds-ai

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Copy environment template
copy .env.sample .env.foundry

# Configure Azure credentials in .env.foundry

# Initialize database
python scripts/init_database.py

# Fetch data
python scripts/fetch_mf_data.py
python scripts/fetch_holdings.py

# Ingest to Azure AI Search
python scripts/ingest_to_azure_search.py

# Run application
streamlit run app.py
```

## 🏗️ Project Structure

```
src/
├── analytics/          # Analytics engines (overlap, sector, SIP, etc.)
├── database/          # Database models and queries
├── data_ingestion/    # Data scrapers and fetchers
├── llm/               # LLM utilities and prompts
├── search_client.py   # Azure AI Search client
└── foundry_client_v2.py  # Azure AI Foundry client

pages/                 # Streamlit pages (UI)
scripts/               # Utility scripts
```

## 🎯 Coding Guidelines

### Python Style
- Follow PEP 8 style guide
- Use type hints where possible
- Maximum line length: 120 characters
- Use docstrings for functions and classes

### Example
```python
from typing import List, Dict, Optional

def calculate_overlap(fund1_code: str, fund2_code: str) -> Dict[str, any]:
    """
    Calculate portfolio overlap between two funds.
    
    Args:
        fund1_code: Scheme code of first fund
        fund2_code: Scheme code of second fund
        
    Returns:
        Dictionary with overlap metrics
    """
    # Implementation
    pass
```

### Naming Conventions
- **Functions**: `snake_case`
- **Classes**: `PascalCase`
- **Constants**: `UPPER_SNAKE_CASE`
- **Private methods**: `_leading_underscore`

### Imports
```python
# Standard library
import os
from typing import List, Dict

# Third-party
import pandas as pd
import streamlit as st

# Local
from src.database.queries import DatabaseQueries
from src.analytics.overlap_engine import OverlapAnalyzer
```

## 🧪 Testing

### Running Tests
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_overlap_engine.py

# Run with coverage
pytest --cov=src tests/
```

### Writing Tests
- Place tests in `tests/` directory
- Name test files: `test_<module_name>.py`
- Name test functions: `test_<function_name>_<scenario>`

Example:
```python
def test_calculate_overlap_with_valid_funds():
    """Test overlap calculation with valid fund codes."""
    result = calculate_overlap("100001", "100002")
    assert "overlap_percentage" in result
    assert 0 <= result["overlap_percentage"] <= 100
```

## 📚 Documentation

### Code Documentation
- Add docstrings to all public functions and classes
- Use Google-style docstrings
- Include type hints

### README Updates
- Update README.md when adding new features
- Keep setup instructions current
- Add examples for new features

## 🔍 Areas for Contribution

### High Priority
- [ ] Unit tests for analytics engines
- [ ] Integration tests for Azure AI components
- [ ] Performance optimization for large datasets
- [ ] Additional data sources (BSE, NSE)
- [ ] Real-time NAV updates

### Medium Priority
- [ ] Export functionality (PDF reports)
- [ ] Email notifications
- [ ] Comparison with benchmarks
- [ ] Historical performance tracking
- [ ] Tax calculation features

### Low Priority
- [ ] Mobile-responsive UI improvements
- [ ] Dark mode theme
- [ ] Multi-language support
- [ ] Custom dashboard layouts
- [ ] Advanced charting options

## 🐛 Known Issues

Check [Issues](https://github.com/YOUR_USERNAME/mfunds-ai/issues) for current known issues.

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

## 💬 Communication

- **Issues**: Use GitHub Issues for bug reports and feature requests
- **Discussions**: Use GitHub Discussions for questions and general discussion
- **Email**: [your-email@example.com] for private matters

## 🙏 Thank You!

Every contribution, no matter how small, is valuable. Thank you for helping make MFunds AI better!
