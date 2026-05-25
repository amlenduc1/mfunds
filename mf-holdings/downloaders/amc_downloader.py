"""
AMC Holdings File Downloader
Downloads portfolio disclosure files from AMC websites
"""
import os
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict
from loguru import logger
import hashlib
from urllib.parse import urlparse


class AMCDownloader:
    """Download holdings files from AMC websites"""
    
    def __init__(self, raw_dir: str = "mf-holdings/data/raw"):
        self.raw_dir = Path(raw_dir)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        
        # Track downloads to avoid duplicates
        self.download_log = self.raw_dir / "download_log.txt"
    
    def _get_file_hash(self, content: bytes) -> str:
        """Calculate MD5 hash of file content"""
        return hashlib.md5(content).hexdigest()
    
    def _is_already_downloaded(self, file_hash: str) -> bool:
        """Check if file with same hash already downloaded"""
        if not self.download_log.exists():
            return False
        
        with open(self.download_log, 'r') as f:
            return file_hash in f.read()
    
    def _log_download(self, amc_code: str, file_hash: str, filepath: str):
        """Log successful download"""
        with open(self.download_log, 'a') as f:
            timestamp = datetime.now().isoformat()
            f.write(f"{timestamp}|{amc_code}|{file_hash}|{filepath}\n")
    
    def download_file(
        self, 
        amc_name: str,
        amc_code: str,
        url: str,
        file_type: str,
        timeout: int = 60,
        skip_if_exists: bool = True
    ) -> Optional[Dict]:
        """
        Download file from AMC website
        
        Args:
            amc_name: Full name of AMC
            amc_code: Short code for AMC
            url: Download URL
            file_type: Expected file type (pdf, excel, zip)
            timeout: Request timeout in seconds
            skip_if_exists: Skip download if file already exists
        
        Returns:
            Dict with download info or None if failed
        """
        try:
            logger.info(f"📥 Downloading from {amc_name}")
            logger.debug(f"   URL: {url}")
            
            # Make request with headers to avoid blocks
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive'
            }
            
            response = requests.get(url, timeout=timeout, headers=headers, allow_redirects=True)
            response.raise_for_status()
            
            # Get content
            content = response.content
            file_hash = self._get_file_hash(content)
            
            # Check if already downloaded
            if skip_if_exists and self._is_already_downloaded(file_hash):
                logger.info(f"⏭️  File already downloaded (hash: {file_hash[:8]}...)")
                return None
            
            # Determine file extension
            content_type = response.headers.get('Content-Type', '').lower()
            
            if file_type == 'pdf' or 'pdf' in content_type:
                ext = 'pdf'
            elif file_type == 'excel' or 'spreadsheet' in content_type or 'excel' in content_type:
                # Detect xlsx vs xls
                if content[:4] == b'PK\x03\x04':  # XLSX magic number
                    ext = 'xlsx'
                else:
                    ext = 'xls'
            elif file_type == 'zip' or 'zip' in content_type:
                ext = 'zip'
            else:
                # Try to detect from URL
                parsed_url = urlparse(url)
                url_ext = Path(parsed_url.path).suffix.lstrip('.')
                ext = url_ext if url_ext else 'bin'
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{amc_code}_{timestamp}.{ext}"
            filepath = self.raw_dir / filename
            
            # Save file
            with open(filepath, 'wb') as f:
                f.write(content)
            
            file_size_mb = len(content) / (1024 * 1024)
            logger.success(f"✅ Downloaded: {filename} ({file_size_mb:.2f} MB)")
            
            # Log download
            self._log_download(amc_code, file_hash, str(filepath))
            
            return {
                'amc_name': amc_name,
                'amc_code': amc_code,
                'filepath': str(filepath),
                'filename': filename,
                'file_type': ext,
                'file_size_mb': file_size_mb,
                'file_hash': file_hash,
                'download_timestamp': datetime.now().isoformat(),
                'source_url': url
            }
            
        except requests.Timeout:
            logger.error(f"⏱️  Timeout downloading from {amc_name}")
            return None
        
        except requests.HTTPError as e:
            logger.error(f"🚫 HTTP Error {e.response.status_code} for {amc_name}")
            return None
        
        except Exception as e:
            logger.error(f"❌ Error downloading from {amc_name}: {e}")
            return None
    
    def download_multiple(self, amc_list: list) -> list:
        """
        Download from multiple AMCs
        
        Args:
            amc_list: List of AMC config dicts
        
        Returns:
            List of successful download results
        """
        results = []
        
        for amc in amc_list:
            if not amc.get('enabled', True):
                logger.info(f"⏭️  Skipping {amc['name']} (disabled)")
                continue
            
            result = self.download_file(
                amc_name=amc['name'],
                amc_code=amc['code'],
                url=amc['url'],
                file_type=amc['type']
            )
            
            if result:
                results.append(result)
        
        return results
    
    def cleanup_old_files(self, days_to_keep: int = 90):
        """Remove files older than specified days"""
        cutoff_time = datetime.now().timestamp() - (days_to_keep * 24 * 60 * 60)
        removed_count = 0
        
        for file in self.raw_dir.glob('*'):
            if file.is_file() and file.name != 'download_log.txt':
                if file.stat().st_mtime < cutoff_time:
                    file.unlink()
                    removed_count += 1
        
        if removed_count > 0:
            logger.info(f"🗑️  Cleaned up {removed_count} old files")


if __name__ == "__main__":
    # Test downloader
    from rich.console import Console
    console = Console()
    
    downloader = AMCDownloader()
    
    # Test with a sample AMC
    test_amc = {
        'name': 'SBI Mutual Fund',
        'code': 'SBI',
        'url': 'https://www.sbimf.com/docs/default-source/portfolio-disclosures/monthly-portfolio.xlsx',
        'type': 'excel',
        'enabled': True
    }
    
    console.print("\n[cyan]Testing AMC Downloader...[/cyan]\n")
    result = downloader.download_file(
        amc_name=test_amc['name'],
        amc_code=test_amc['code'],
        url=test_amc['url'],
        file_type=test_amc['type']
    )
    
    if result:
        console.print(f"\n[green]✅ Success![/green]")
        console.print(f"File: {result['filename']}")
        console.print(f"Size: {result['file_size_mb']:.2f} MB")
    else:
        console.print("\n[red]❌ Download failed[/red]")
