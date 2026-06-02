"""Check the 'id' field for specific fund"""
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

# Get the specific document
result = client.get_document(key="120597")

print(f"Document found:")
print(f"  id: {result.get('id')}")
print(f"  scheme_code: {result.get('scheme_code')}")
print(f"  scheme_name: {result.get('scheme_name')}")
print(f"  nav: {result.get('nav')}")
print(f"  nav_date: {result.get('nav_date')}")
