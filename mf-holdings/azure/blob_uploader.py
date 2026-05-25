"""
Azure Blob Storage Uploader
Stores raw and processed holdings files in Azure Blob Storage
"""
import os
import json
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from loguru import logger

try:
    from azure.storage.blob import BlobServiceClient, BlobClient, ContainerClient
    from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False
    logger.warning("⚠️  Azure Storage SDK not installed. Run: pip install azure-storage-blob")


class AzureBlobUploader:
    """Upload holdings files to Azure Blob Storage"""
    
    def __init__(
        self,
        connection_string: Optional[str] = None,
        raw_container: str = "mf-holdings-raw",
        processed_container: str = "mf-holdings-processed"
    ):
        """
        Args:
            connection_string: Azure Storage connection string
            raw_container: Container for raw files
            processed_container: Container for processed files
        """
        if not AZURE_AVAILABLE:
            raise ImportError("Azure Storage SDK not available")
        
        self.connection_string = connection_string or os.getenv("AZURE_STORAGE_CONNECTION_STRING")
        
        if not self.connection_string:
            raise ValueError("Azure Storage connection string not provided")
        
        self.raw_container = raw_container
        self.processed_container = processed_container
        
        # Initialize blob service client
        self.blob_service_client = BlobServiceClient.from_connection_string(
            self.connection_string
        )
        
        # Ensure containers exist
        self._ensure_containers()
    
    def _ensure_containers(self):
        """Create containers if they don't exist"""
        for container_name in [self.raw_container, self.processed_container]:
            try:
                self.blob_service_client.create_container(container_name)
                logger.info(f"✅ Created container: {container_name}")
            except ResourceExistsError:
                logger.debug(f"   Container already exists: {container_name}")
            except Exception as e:
                logger.error(f"❌ Error creating container {container_name}: {e}")
    
    def upload_raw_file(
        self,
        filepath: str,
        amc_code: str,
        file_date: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> Optional[str]:
        """
        Upload raw file to blob storage
        
        Args:
            filepath: Path to file to upload
            amc_code: AMC code for organizing files
            file_date: Date string for file organization (YYYY-MM-DD)
            metadata: Additional metadata to store with blob
        
        Returns:
            Blob URL if successful, None otherwise
        """
        try:
            file_path = Path(filepath)
            
            if not file_path.exists():
                logger.error(f"❌ File not found: {filepath}")
                return None
            
            # Generate blob name with structure: amc_code/YYYY/MM/filename
            if not file_date:
                file_date = datetime.now().strftime('%Y-%m-%d')
            
            year = file_date[:4]
            month = file_date[5:7]
            
            blob_name = f"{amc_code}/{year}/{month}/{file_path.name}"
            
            # Get blob client
            blob_client = self.blob_service_client.get_blob_client(
                container=self.raw_container,
                blob=blob_name
            )
            
            # Upload file
            with open(filepath, 'rb') as data:
                blob_client.upload_blob(
                    data,
                    overwrite=True,
                    metadata=metadata
                )
            
            blob_url = blob_client.url
            logger.success(f"✅ Uploaded to blob: {blob_name}")
            
            return blob_url
        
        except Exception as e:
            logger.error(f"❌ Error uploading file to blob: {e}")
            return None
    
    def upload_processed_data(
        self,
        holdings: List[Dict],
        amc_code: str,
        report_date: str,
        metadata: Optional[Dict] = None
    ) -> Optional[str]:
        """
        Upload processed holdings data as JSON to blob storage
        
        Args:
            holdings: List of holdings dicts
            amc_code: AMC code
            report_date: Report date (YYYY-MM-DD)
            metadata: Additional metadata
        
        Returns:
            Blob URL if successful
        """
        try:
            # Generate blob name
            year = report_date[:4]
            month = report_date[5:7]
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            blob_name = f"{amc_code}/{year}/{month}/holdings_{timestamp}.json"
            
            # Prepare data
            data = {
                'amc_code': amc_code,
                'report_date': report_date,
                'total_holdings': len(holdings),
                'generated_at': datetime.now().isoformat(),
                'holdings': holdings
            }
            
            if metadata:
                data['metadata'] = metadata
            
            # Convert to JSON
            json_data = json.dumps(data, indent=2)
            
            # Get blob client
            blob_client = self.blob_service_client.get_blob_client(
                container=self.processed_container,
                blob=blob_name
            )
            
            # Upload
            blob_client.upload_blob(
                json_data.encode('utf-8'),
                overwrite=True,
                metadata={'content_type': 'application/json'}
            )
            
            blob_url = blob_client.url
            logger.success(f"✅ Uploaded processed data: {blob_name} ({len(holdings)} holdings)")
            
            return blob_url
        
        except Exception as e:
            logger.error(f"❌ Error uploading processed data: {e}")
            return None
    
    def list_files(
        self,
        container: str,
        prefix: Optional[str] = None
    ) -> List[str]:
        """
        List files in container
        
        Args:
            container: Container name
            prefix: Prefix to filter blobs
        
        Returns:
            List of blob names
        """
        try:
            container_client = self.blob_service_client.get_container_client(container)
            blob_list = container_client.list_blobs(name_starts_with=prefix)
            
            return [blob.name for blob in blob_list]
        
        except Exception as e:
            logger.error(f"❌ Error listing files: {e}")
            return []
    
    def delete_old_files(
        self,
        container: str,
        days_to_keep: int = 90
    ) -> int:
        """
        Delete files older than specified days
        
        Args:
            container: Container name
            days_to_keep: Keep files newer than this many days
        
        Returns:
            Number of files deleted
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            container_client = self.blob_service_client.get_container_client(container)
            
            deleted_count = 0
            
            for blob in container_client.list_blobs():
                if blob.last_modified < cutoff_date:
                    container_client.delete_blob(blob.name)
                    deleted_count += 1
            
            if deleted_count > 0:
                logger.info(f"🗑️  Deleted {deleted_count} old files from {container}")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"❌ Error deleting old files: {e}")
            return 0


if __name__ == "__main__":
    # Test uploader
    from rich.console import Console
    console = Console()
    
    console.print("\n[cyan]Testing Azure Blob Uploader...[/cyan]\n")
    
    if not AZURE_AVAILABLE:
        console.print("[red]❌ Azure Storage SDK not installed[/red]")
        console.print("[yellow]Run: pip install azure-storage-blob[/yellow]\n")
    else:
        connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
        if not connection_string:
            console.print("[yellow]⚠️  AZURE_STORAGE_CONNECTION_STRING not set[/yellow]")
            console.print("[dim]Set environment variable to test[/dim]\n")
        else:
            try:
                uploader = AzureBlobUploader(connection_string=connection_string)
                console.print("[green]✅ Uploader initialized successfully[/green]\n")
            except Exception as e:
                console.print(f"[red]❌ Error: {e}[/red]\n")
