"""
Update Azure Search index with NAV data from AMFI
Parses NAVAll_2026.txt and updates existing fund documents
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import os
from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from loguru import logger
from datetime import datetime

load_dotenv("c:\\source\\mfunds\\.env.azure")

AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "mfunds-holdings")

def parse_nav_file(file_path):
    """Parse AMFI NAV file and return dict of scheme_code -> (nav, nav_date, amc)"""
    nav_data = {}
    current_amc = None
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            
            if not line:
                continue
            
            # AMC name line (no semicolons)
            if ';' not in line:
                current_amc = line
                continue
            
            # Skip header
            if line.startswith('Scheme Code'):
                continue
            
            # Parse scheme data: Scheme Code;ISIN;ISIN2;Scheme Name;NAV;Date
            parts = line.split(';')
            if len(parts) >= 6:
                try:
                    scheme_code = parts[0].strip()
                    nav_str = parts[4].strip()
                    date_str = parts[5].strip()
                    
                    if nav_str and nav_str != 'N.A.':
                        nav = float(nav_str)
                        nav_date = datetime.strptime(date_str, '%d-%b-%Y').strftime('%Y-%m-%d')
                        
                        nav_data[scheme_code] = {
                            'nav': nav,
                            'nav_date': nav_date,
                            'amc': current_amc
                        }
                except (ValueError, IndexError) as e:
                    continue
    
    return nav_data

def update_azure_search_with_nav(nav_data):
    """Update Azure Search documents with NAV data"""
    
    credential = AzureKeyCredential(AZURE_SEARCH_KEY)
    search_client = SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=AZURE_SEARCH_INDEX_NAME,
        credential=credential
    )
    
    logger.info(f"Fetching existing documents from Azure Search...")
    
    # Get all documents from index (using pagination)
    documents_to_update = []
    matched_count = 0
    not_matched_count = 0
    page_size = 1000
    skip = 0
    
    while True:
        results = list(search_client.search(
            search_text="*",
            select=["id", "scheme_code", "scheme_name"],
            top=page_size,
            skip=skip
        ))
        
        # If no more results, break
        if not results:
            break
        
        for result in results:
            scheme_code = result.get('scheme_code')
            
            if scheme_code in nav_data:
                nav_info = nav_data[scheme_code]
                
                # Prepare update document - use 'id' as the key field
                doc = {
                    'id': scheme_code,  # Key field (same as scheme_code)
                    'nav': nav_info['nav'],
                    'nav_date': nav_info['nav_date']
                }
                
                documents_to_update.append(doc)
                matched_count += 1
                
                if matched_count % 100 == 0:
                    logger.info(f"Prepared {matched_count} documents for update...")
            else:
                not_matched_count += 1
        
        skip += len(results)
        logger.info(f"Processed {skip} documents so far...")
    
    logger.info(f"Total matched: {matched_count}, Not matched: {not_matched_count}")
    
    # Upload in batches
    batch_size = 100
    total_updated = 0
    
    for i in range(0, len(documents_to_update), batch_size):
        batch = documents_to_update[i:i+batch_size]
        
        try:
            result = search_client.merge_documents(documents=batch)
            successful = sum(1 for r in result if r.succeeded)
            total_updated += successful
            logger.info(f"Batch {i//batch_size + 1}: Updated {successful}/{len(batch)} documents")
        except Exception as e:
            logger.error(f"Error updating batch: {e}")
    
    return total_updated, matched_count

def main():
    print("=" * 70)
    print("UPDATE AZURE SEARCH WITH NAV DATA")
    print("=" * 70)
    
    nav_file = Path("data/NAVAll_2026.txt")
    
    if not nav_file.exists():
        print(f"\nNAV file not found: {nav_file}")
        print("   Run: python scripts/fetch_amfi_2026_data.py")
        return
    
    print(f"\nReading NAV data from: {nav_file}")
    nav_data = parse_nav_file(nav_file)
    print(f"Parsed {len(nav_data)} schemes with NAV data")
    
    # Show sample
    print("\nSample NAV data:")
    for i, (code, info) in enumerate(list(nav_data.items())[:5]):
        print(f"   {code}: NAV={info['nav']:.2f}, Date={info['nav_date']}, AMC={info['amc'][:40]}")
    
    print(f"\nUpdating Azure Search index: {AZURE_SEARCH_INDEX_NAME}")
    updated_count, matched_count = update_azure_search_with_nav(nav_data)
    
    print(f"\n{'=' * 70}")
    print("SUMMARY")
    print("=" * 70)
    print(f"Total NAV records: {len(nav_data)}")
    print(f"Matched in Azure Search: {matched_count}")
    print(f"Successfully updated: {updated_count}")
    print(f"Update rate: {(updated_count/matched_count*100 if matched_count > 0 else 0):.1f}%")
    print("=" * 70)

if __name__ == "__main__":
    main()
