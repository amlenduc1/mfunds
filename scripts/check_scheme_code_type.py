"""Check scheme_code type in Azure Search"""
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
import os
from dotenv import load_dotenv

load_dotenv('.env.azure')

client = SearchClient(
    endpoint=os.getenv('AZURE_SEARCH_ENDPOINT'),
    index_name="mfunds-holdings",
    credential=AzureKeyCredential(os.getenv('AZURE_SEARCH_KEY'))
)

# Get a few documents
results = client.search(
    search_text="ICICI Prudential Large & Mid Cap",
    select=["id", "scheme_code", "scheme_name", "nav"],
    top=5
)

print("Checking scheme_code types in Azure Search:\n")
for result in results:
    scheme_code = result.get('scheme_code')
    print(f"Scheme: {result.get('scheme_name')[:50]}")
    print(f"  scheme_code: {repr(scheme_code)} (type: {type(scheme_code).__name__})")
    print(f"  id: {repr(result.get('id'))} (type: {type(result.get('id')).__name__})")
    print(f"  nav: {result.get('nav')}")
    print()
