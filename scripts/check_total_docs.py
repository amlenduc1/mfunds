"""Check total document count in Azure Search"""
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

# Get total count
results = client.search(
    search_text="*",
    include_total_count=True,
    top=0
)

print(f"Total documents in index: {results.get_count()}")
