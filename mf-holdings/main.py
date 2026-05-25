"""
Holdings Ingestion Pipeline
Main orchestrator for AMC holdings data ingestion
"""
import os
import sys
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
from loguru import logger
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import modules
from downloaders.amc_downloader import AMCDownloader
from parsers.excel_parser import ExcelParser
from parsers.pdf_parser import PDFParser
from parsers.normalizer import HoldingsNormalizer
from azure.blob_uploader import AzureBlobUploader
from azure.ai_search_indexer import HoldingsSearchIndexer


class HoldingsIngestionPipeline:
    """Main pipeline for AMC holdings data ingestion"""
    
    def __init__(self, config_path: str = "config/amc_sources.yaml"):
        """
        Initialize pipeline
        
        Args:
            config_path: Path to configuration file
        """
        self.console = Console()
        self.config_path = Path(__file__).parent / config_path
        
        # Load configuration
        self.config = self._load_config()
        
        # Initialize components
        self._init_components()
    
    def _load_config(self) -> Dict:
        """Load configuration from YAML"""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            logger.info(f"✅ Loaded config from {self.config_path}")
            return config
        except Exception as e:
            logger.error(f"❌ Error loading config: {e}")
            raise
    
    def _init_components(self):
        """Initialize pipeline components"""
        try:
            # Downloader
            temp_dir = self.config.get('storage', {}).get('local_temp_dir', './downloads')
            self.downloader = AMCDownloader(
                raw_dir=temp_dir
            )
            
            # Parsers
            header_mappings = self.config.get('parsing', {}).get('header_mappings', {})
            self.excel_parser = ExcelParser(header_mappings=header_mappings)
            self.pdf_parser = PDFParser(header_mappings=header_mappings)
            self.normalizer = HoldingsNormalizer()
            
            # Azure components (optional, will fail gracefully if credentials not set)
            try:
                azure_config = self.config.get('azure', {})
                
                # Blob uploader
                self.blob_uploader = AzureBlobUploader(
                    connection_string=azure_config.get('storage_connection_string') or 
                                     os.getenv('AZURE_STORAGE_CONNECTION_STRING'),
                    raw_container=azure_config.get('blob_container', 'mf-holdings-raw'),
                    processed_container=azure_config.get('processed_container', 'mf-holdings-processed')
                )
                
                # Search indexer
                self.search_indexer = HoldingsSearchIndexer(
                    endpoint=azure_config.get('search_endpoint') or 
                            os.getenv('AZURE_SEARCH_ENDPOINT'),
                    api_key=azure_config.get('search_api_key') or 
                            os.getenv('AZURE_SEARCH_API_KEY'),
                    index_name=azure_config.get('search_index', 'mfunds-holdings-detailed')
                )
                
                self.azure_enabled = True
                logger.info("✅ Azure components initialized")
            
            except Exception as e:
                logger.warning(f"⚠️  Azure components not available: {e}")
                self.azure_enabled = False
            
            logger.info("✅ Pipeline components initialized")
        
        except Exception as e:
            logger.error(f"❌ Error initializing components: {e}")
            raise
    
    def process_amc(
        self,
        amc_config: Dict,
        upload_to_azure: bool = True,
        index_to_search: bool = True
    ) -> Dict:
        """
        Process holdings for a single AMC
        
        Args:
            amc_config: AMC configuration dict
            upload_to_azure: Upload files to Azure Blob
            index_to_search: Index holdings to Azure Search
        
        Returns:
            Processing results dict
        """
        amc_name = amc_config['name']
        amc_code = amc_config['code']
        
        results = {
            'amc': amc_name,
            'amc_code': amc_code,
            'success': False,
            'downloaded': False,
            'parsed': False,
            'normalized': False,
            'uploaded': False,
            'indexed': False,
            'holdings_count': 0,
            'errors': []
        }
        
        try:
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing: {amc_name} ({amc_code})")
            logger.info(f"{'='*60}")
            
            # Step 1: Download file
            logger.info("📥 Step 1: Downloading file...")
            download_result = self.downloader.download_file(
                amc_name=amc_name,
                amc_code=amc_code,
                url=amc_config['url'],
                file_type=amc_config['type']
            )
            
            if not download_result:
                results['errors'].append("Download failed or file already exists")
                return results
            
            results['downloaded'] = True
            downloaded_file = download_result['filepath']
            results['file_path'] = downloaded_file
            logger.success(f"✅ Downloaded: {Path(downloaded_file).name}")
            
            # Step 2: Parse file
            logger.info("📊 Step 2: Parsing file...")
            file_type = amc_config['type'].lower()
            
            if file_type in ['xlsx', 'xls', 'excel']:
                holdings = self.excel_parser.parse(
                    filepath=downloaded_file,
                    amc_name=amc_name,
                    amc_code=amc_code
                )
            elif file_type == 'pdf':
                holdings = self.pdf_parser.parse(
                    filepath=downloaded_file,
                    amc_name=amc_name,
                    amc_code=amc_code
                )
            else:
                results['errors'].append(f"Unsupported file type: {file_type}")
                return results
            
            if not holdings:
                results['errors'].append("No holdings extracted")
                return results
            
            results['parsed'] = True
            logger.success(f"✅ Parsed {len(holdings)} holdings")
            
            # Step 3: Normalize data
            logger.info("🔧 Step 3: Normalizing data...")
            normalized_holdings = self.normalizer.normalize(holdings)
            
            if not normalized_holdings:
                results['errors'].append("Normalization failed")
                return results
            
            results['normalized'] = True
            results['holdings_count'] = len(normalized_holdings)
            
            # Show summary
            stats = self.normalizer.get_summary_stats(normalized_holdings)
            logger.info(f"   Quality Score: {stats['avg_quality_score']:.2f}")
            logger.info(f"   With ISIN: {stats['with_isin_pct']}%")
            logger.info(f"   With Sector: {stats['with_sector_pct']}%")
            
            # Step 4: Upload to Azure Blob (optional)
            if upload_to_azure and self.azure_enabled and self.blob_uploader:
                logger.info("☁️  Step 4: Uploading to Azure Blob...")
                
                # Upload raw file
                blob_url = self.blob_uploader.upload_raw_file(
                    filepath=downloaded_file,
                    amc_code=amc_code,
                    metadata={
                        'amc_name': amc_name,
                        'file_type': file_type,
                        'downloaded_at': datetime.now().isoformat()
                    }
                )
                
                # Upload processed data
                processed_url = self.blob_uploader.upload_processed_data(
                    holdings=normalized_holdings,
                    amc_code=amc_code,
                    report_date=datetime.now().strftime('%Y-%m-%d'),
                    metadata={'quality_score': stats['avg_quality_score']}
                )
                
                if blob_url and processed_url:
                    results['uploaded'] = True
                    logger.success("✅ Uploaded to Azure Blob")
            
            # Step 5: Index to Azure Search (optional)
            if index_to_search and self.azure_enabled and self.search_indexer:
                logger.info("🔍 Step 5: Indexing to Azure Search...")
                
                # Delete existing holdings for this AMC and date
                report_date = datetime.now().strftime('%Y-%m-%d')
                self.search_indexer.delete_by_amc_and_date(amc_code, report_date)
                
                # Index new holdings
                index_results = self.search_indexer.index_holdings(normalized_holdings)
                
                if index_results['success'] > 0:
                    results['indexed'] = True
                    results['indexed_count'] = index_results['success']
                    logger.success(f"✅ Indexed {index_results['success']} holdings")
            
            results['success'] = True
            results['normalized_holdings'] = normalized_holdings
            
            return results
        
        except Exception as e:
            logger.error(f"❌ Error processing {amc_name}: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            results['errors'].append(str(e))
            return results
    
    def run(
        self,
        amc_codes: Optional[List[str]] = None,
        priority: Optional[int] = None,
        upload_to_azure: bool = True,
        index_to_search: bool = True
    ) -> Dict:
        """
        Run the pipeline for multiple AMCs
        
        Args:
            amc_codes: List of AMC codes to process (None = all enabled)
            priority: Process only AMCs with this priority
            upload_to_azure: Upload files to Azure Blob
            index_to_search: Index holdings to Azure Search
        
        Returns:
            Pipeline results summary
        """
        self.console.print("\n")
        self.console.print(Panel.fit(
            "[bold cyan]Holdings Ingestion Pipeline[/bold cyan]\n"
            "[dim]Processing AMC holdings data[/dim]",
            border_style="cyan"
        ))
        
        # Get AMCs to process
        amc_sources = self.config.get('amcs', [])
        
        # Filter AMCs
        amcs_to_process = []
        for amc in amc_sources:
            if not amc.get('enabled', True):
                continue
            
            if amc_codes and amc['code'] not in amc_codes:
                continue
            
            if priority is not None and amc.get('priority') != priority:
                continue
            
            amcs_to_process.append(amc)
        
        self.console.print(f"\n[cyan]Processing {len(amcs_to_process)} AMCs...[/cyan]\n")
        
        # Process each AMC
        all_results = []
        
        for amc in amcs_to_process:
            result = self.process_amc(
                amc_config=amc,
                upload_to_azure=upload_to_azure,
                index_to_search=index_to_search
            )
            all_results.append(result)
        
        # Summary
        self._print_summary(all_results)
        
        return {
            'total_amcs': len(amcs_to_process),
            'successful': sum(1 for r in all_results if r['success']),
            'failed': sum(1 for r in all_results if not r['success']),
            'total_holdings': sum(r['holdings_count'] for r in all_results),
            'results': all_results
        }
    
    def _print_summary(self, results: List[Dict]):
        """Print pipeline summary"""
        self.console.print("\n")
        self.console.print("[bold cyan]Pipeline Summary[/bold cyan]")
        self.console.print("="*60)
        
        # Create summary table
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("AMC", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Holdings", justify="right", style="yellow")
        table.add_column("Indexed", justify="right", style="blue")
        
        for result in results:
            status = "✅ Success" if result['success'] else "❌ Failed"
            holdings_count = str(result['holdings_count']) if result['holdings_count'] > 0 else "-"
            indexed_count = str(result.get('indexed_count', '-'))
            
            table.add_row(
                result['amc'],
                status,
                holdings_count,
                indexed_count
            )
        
        self.console.print(table)
        
        # Overall stats
        successful = sum(1 for r in results if r['success'])
        total_holdings = sum(r['holdings_count'] for r in results)
        
        self.console.print(f"\n[green]✅ Successful: {successful}/{len(results)}[/green]")
        self.console.print(f"[yellow]📊 Total Holdings: {total_holdings:,}[/yellow]")
        
        if self.azure_enabled:
            self.console.print(f"[blue]☁️  Azure: Enabled[/blue]")
        
        self.console.print("\n")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AMC Holdings Ingestion Pipeline")
    parser.add_argument('--amc', nargs='+', help='AMC codes to process')
    parser.add_argument('--priority', type=int, help='Process only AMCs with this priority')
    parser.add_argument('--no-azure', action='store_true', help='Skip Azure upload/indexing')
    parser.add_argument('--create-index', action='store_true', help='Create search index before running')
    
    args = parser.parse_args()
    
    # Setup logging
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level="INFO"
    )
    
    # Initialize pipeline
    pipeline = HoldingsIngestionPipeline()
    
    # Create index if requested
    if args.create_index and pipeline.azure_enabled:
        print("\n📋 Creating search index...")
        pipeline.search_indexer.create_index(delete_existing=False)
    
    # Run pipeline
    results = pipeline.run(
        amc_codes=args.amc,
        priority=args.priority,
        upload_to_azure=not args.no_azure,
        index_to_search=not args.no_azure
    )
    
    # Exit code based on success
    sys.exit(0 if results['successful'] > 0 else 1)


if __name__ == "__main__":
    main()
