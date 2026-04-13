"""
Cloud Storage Service for Recordings and Attachments
Supports AWS S3, Google Cloud Storage, and Azure Blob Storage
"""

import os
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, BinaryIO
from datetime import datetime, timedelta
import mimetypes
import hashlib
import uuid

# Cloud storage providers
try:
    import boto3
    from botocore.exceptions import ClientError
    AWS_AVAILABLE = True
except ImportError:
    AWS_AVAILABLE = False

try:
    from google.cloud import storage as gcs
    from google.cloud.exceptions import GoogleCloudError
    GCS_AVAILABLE = True
except ImportError:
    GCS_AVAILABLE = False

try:
    from azure.storage.blob import BlobServiceClient, BlobClient
    from azure.core.exceptions import AzureError
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False

logger = logging.getLogger(__name__)

class CloudStorageProvider(ABC):
    """Abstract base class for cloud storage providers"""
    
    @abstractmethod
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file to cloud storage and return URL"""
        pass
    
    @abstractmethod
    async def download_file(self, file_path: str) -> bytes:
        """Download file from cloud storage"""
        pass
    
    @abstractmethod
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from cloud storage"""
        pass
    
    @abstractmethod
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get presigned URL for file access"""
        pass
    
    @abstractmethod
    async def list_files(self, prefix: str = "") -> list:
        """List files in storage with given prefix"""
        pass
    
    @abstractmethod
    async def get_file_info(self, file_path: str) -> Dict:
        """Get file metadata and information"""
        pass

class S3StorageProvider(CloudStorageProvider):
    """Amazon S3 storage provider"""
    
    def __init__(self, bucket_name: str, aws_access_key: str = None, 
                 aws_secret_key: str = None, region: str = 'us-east-1'):
        if not AWS_AVAILABLE:
            raise ImportError("boto3 is required for S3 storage. Install with: pip install boto3")
        
        self.bucket_name = bucket_name
        self.region = region
        
        # Initialize S3 client
        session = boto3.Session(
            aws_access_key_id=aws_access_key or os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=aws_secret_key or os.getenv('AWS_SECRET_ACCESS_KEY'),
            region_name=region
        )
        
        self.s3_client = session.client('s3')
        self.s3_resource = session.resource('s3')
        
        # Ensure bucket exists
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist"""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                # Bucket doesn't exist, create it
                try:
                    if self.region == 'us-east-1':
                        self.s3_client.create_bucket(Bucket=self.bucket_name)
                    else:
                        self.s3_client.create_bucket(
                            Bucket=self.bucket_name,
                            CreateBucketConfiguration={'LocationConstraint': self.region}
                        )
                    logger.info(f"Created S3 bucket: {self.bucket_name}")
                except ClientError as create_error:
                    logger.error(f"Failed to create bucket: {create_error}")
                    raise
            else:
                raise
    
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file to S3"""
        try:
            # Reset file pointer
            file_data.seek(0)
            
            # Determine content type
            if not content_type:
                content_type, _ = mimetypes.guess_type(file_path)
                if not content_type:
                    content_type = 'application/octet-stream'
            
            # Prepare extra args
            extra_args = {
                'ContentType': content_type,
                'Metadata': metadata or {}
            }
            
            # Add server-side encryption if configured
            if os.getenv('S3_SERVER_SIDE_ENCRYPTION'):
                extra_args['ServerSideEncryption'] = os.getenv('S3_SERVER_SIDE_ENCRYPTION')
            
            # Upload file
            self.s3_client.upload_fileobj(
                file_data,
                self.bucket_name,
                file_path,
                ExtraArgs=extra_args
            )
            
            # Generate URL
            file_url = f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{file_path}"
            
            logger.info(f"Uploaded file to S3: {file_path}")
            return file_url
            
        except Exception as e:
            logger.error(f"Error uploading file to S3: {str(e)}")
            raise
    
    async def download_file(self, file_path: str) -> bytes:
        """Download file from S3"""
        try:
            response = self.s3_client.get_object(Bucket=self.bucket_name, Key=file_path)
            return response['Body'].read()
        except Exception as e:
            logger.error(f"Error downloading file from S3: {str(e)}")
            raise
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from S3"""
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=file_path)
            logger.info(f"Deleted file from S3: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Error deleting file from S3: {str(e)}")
            return False
    
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get presigned URL for S3 file"""
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': file_path},
                ExpiresIn=expires_in
            )
            return url
        except Exception as e:
            logger.error(f"Error generating presigned URL: {str(e)}")
            raise
    
    async def list_files(self, prefix: str = "") -> list:
        """List files in S3 bucket"""
        try:
            response = self.s3_client.list_objects_v2(Bucket=self.bucket_name, Prefix=prefix)
            files = []
            
            for obj in response.get('Contents', []):
                files.append({
                    'key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'],
                    'etag': obj['ETag']
                })
            
            return files
        except Exception as e:
            logger.error(f"Error listing S3 files: {str(e)}")
            return []
    
    async def get_file_info(self, file_path: str) -> Dict:
        """Get S3 file metadata"""
        try:
            response = self.s3_client.head_object(Bucket=self.bucket_name, Key=file_path)
            return {
                'content_length': response['ContentLength'],
                'content_type': response['ContentType'],
                'last_modified': response['LastModified'],
                'etag': response['ETag'],
                'metadata': response.get('Metadata', {}),
                'storage_class': response.get('StorageClass', 'STANDARD')
            }
        except Exception as e:
            logger.error(f"Error getting S3 file info: {str(e)}")
            return {}

class GCSStorageProvider(CloudStorageProvider):
    """Google Cloud Storage provider"""
    
    def __init__(self, bucket_name: str, credentials_path: str = None):
        if not GCS_AVAILABLE:
            raise ImportError("google-cloud-storage is required for GCS. Install with: pip install google-cloud-storage")
        
        self.bucket_name = bucket_name
        
        # Initialize GCS client
        if credentials_path:
            self.client = gcs.Client.from_service_account_json(credentials_path)
        else:
            self.client = gcs.Client()
        
        # Get bucket
        self.bucket = self.client.bucket(bucket_name)
        
        # Ensure bucket exists
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist"""
        try:
            self.bucket.reload()
        except GoogleCloudError:
            try:
                self.client.create_bucket(self.bucket_name)
                logger.info(f"Created GCS bucket: {self.bucket_name}")
            except GoogleCloudError as e:
                logger.error(f"Failed to create bucket: {e}")
                raise
    
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file to GCS"""
        try:
            # Reset file pointer
            file_data.seek(0)
            
            # Determine content type
            if not content_type:
                content_type, _ = mimetypes.guess_type(file_path)
                if not content_type:
                    content_type = 'application/octet-stream'
            
            # Create blob
            blob = self.bucket.blob(file_path)
            
            # Upload file
            blob.upload_from_file(
                file_data,
                content_type=content_type,
                metadata=metadata or {}
            )
            
            # Generate URL
            file_url = f"https://storage.googleapis.com/{self.bucket_name}/{file_path}"
            
            logger.info(f"Uploaded file to GCS: {file_path}")
            return file_url
            
        except Exception as e:
            logger.error(f"Error uploading file to GCS: {str(e)}")
            raise
    
    async def download_file(self, file_path: str) -> bytes:
        """Download file from GCS"""
        try:
            blob = self.bucket.blob(file_path)
            return blob.download_as_bytes()
        except Exception as e:
            logger.error(f"Error downloading file from GCS: {str(e)}")
            raise
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from GCS"""
        try:
            blob = self.bucket.blob(file_path)
            blob.delete()
            logger.info(f"Deleted file from GCS: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Error deleting file from GCS: {str(e)}")
            return False
    
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get presigned URL for GCS file"""
        try:
            blob = self.bucket.blob(file_path)
            url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(seconds=expires_in),
                method="GET"
            )
            return url
        except Exception as e:
            logger.error(f"Error generating presigned URL: {str(e)}")
            raise
    
    async def list_files(self, prefix: str = "") -> list:
        """List files in GCS bucket"""
        try:
            blobs = self.client.list_blobs(self.bucket_name, prefix=prefix)
            files = []
            
            for blob in blobs:
                files.append({
                    'key': blob.name,
                    'size': blob.size,
                    'time_created': blob.time_created,
                    'updated': blob.updated,
                    'generation': blob.generation
                })
            
            return files
        except Exception as e:
            logger.error(f"Error listing GCS files: {str(e)}")
            return []
    
    async def get_file_info(self, file_path: str) -> Dict:
        """Get GCS file metadata"""
        try:
            blob = self.bucket.blob(file_path)
            blob.reload()
            
            return {
                'content_length': blob.size,
                'content_type': blob.content_type,
                'time_created': blob.time_created,
                'updated': blob.updated,
                'generation': blob.generation,
                'metadata': blob.metadata or {},
                'md5_hash': blob.md5_hash
            }
        except Exception as e:
            logger.error(f"Error getting GCS file info: {str(e)}")
            return {}

class AzureBlobStorageProvider(CloudStorageProvider):
    """Azure Blob Storage provider"""
    
    def __init__(self, connection_string: str, container_name: str):
        if not AZURE_AVAILABLE:
            raise ImportError("azure-storage-blob is required for Azure. Install with: pip install azure-storage-blob")
        
        self.connection_string = connection_string
        self.container_name = container_name
        
        # Initialize BlobServiceClient
        self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        
        # Ensure container exists
        self._ensure_container_exists()
    
    def _ensure_container_exists(self):
        """Create container if it doesn't exist"""
        try:
            self.blob_service_client.get_container_client(self.container_name).get_container_properties()
        except AzureError:
            try:
                self.blob_service_client.create_container(self.container_name)
                logger.info(f"Created Azure container: {self.container_name}")
            except AzureError as e:
                logger.error(f"Failed to create container: {e}")
                raise
    
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file to Azure Blob Storage"""
        try:
            # Reset file pointer
            file_data.seek(0)
            
            # Determine content type
            if not content_type:
                content_type, _ = mimetypes.guess_type(file_path)
                if not content_type:
                    content_type = 'application/octet-stream'
            
            # Create blob client
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=file_path
            )
            
            # Upload file
            blob_client.upload_blob(
                file_data,
                content_type=content_type,
                metadata=metadata or {}
            )
            
            # Generate URL
            file_url = blob_client.url
            
            logger.info(f"Uploaded file to Azure: {file_path}")
            return file_url
            
        except Exception as e:
            logger.error(f"Error uploading file to Azure: {str(e)}")
            raise
    
    async def download_file(self, file_path: str) -> bytes:
        """Download file from Azure Blob Storage"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=file_path
            )
            
            download_stream = blob_client.download_blob()
            return download_stream.readall()
        except Exception as e:
            logger.error(f"Error downloading file from Azure: {str(e)}")
            raise
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from Azure Blob Storage"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=file_path
            )
            blob_client.delete_blob()
            logger.info(f"Deleted file from Azure: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Error deleting file from Azure: {str(e)}")
            return False
    
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get SAS URL for Azure blob"""
        try:
            from azure.storage.blob import generate_blob_sas, BlobSasPermissions
            
            sas_token = generate_blob_sas(
                account_name=self.blob_service_client.account_name,
                container_name=self.container_name,
                blob_name=file_path,
                account_key=self.blob_service_client.credential.account_key,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.utcnow() + timedelta(seconds=expires_in)
            )
            
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=file_path
            )
            
            return f"{blob_client.url}?{sas_token}"
        except Exception as e:
            logger.error(f"Error generating SAS URL: {str(e)}")
            raise
    
    async def list_files(self, prefix: str = "") -> list:
        """List files in Azure container"""
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            blobs = container_client.list_blobs(name_starts_with=prefix)
            
            files = []
            for blob in blobs:
                files.append({
                    'key': blob.name,
                    'size': blob.size,
                    'last_modified': blob.last_modified,
                    'content_type': blob.content_settings.content_type,
                    'etag': blob.etag
                })
            
            return files
        except Exception as e:
            logger.error(f"Error listing Azure files: {str(e)}")
            return []
    
    async def get_file_info(self, file_path: str) -> Dict:
        """Get Azure blob metadata"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=file_path
            )
            
            properties = blob_client.get_blob_properties()
            
            return {
                'content_length': properties.size,
                'content_type': properties.content_settings.content_type,
                'last_modified': properties.last_modified,
                'etag': properties.etag,
                'metadata': properties.metadata or {},
                'blob_type': properties.blob_type,
                'lease_status': properties.lease.status if properties.lease else None
            }
        except Exception as e:
            logger.error(f"Error getting Azure file info: {str(e)}")
            return {}

class CloudStorageService:
    """Service that manages multiple cloud storage providers"""
    
    def __init__(self):
        self.provider = None
        self.provider_type = None
        self._initialize_provider()
    
    def _initialize_provider(self):
        """Initialize the appropriate storage provider"""
        
        # Try S3 first
        if os.getenv('AWS_ACCESS_KEY_ID') and os.getenv('AWS_SECRET_ACCESS_KEY'):
            try:
                self.provider = S3StorageProvider(
                    bucket_name=os.getenv('S3_BUCKET_NAME', 'saas-institute'),
                    region=os.getenv('AWS_REGION', 'us-east-1')
                )
                self.provider_type = 's3'
                logger.info("Initialized S3 storage provider")
                return
            except Exception as e:
                logger.warning(f"Failed to initialize S3 provider: {e}")
        
        # Try GCS
        if os.getenv('GOOGLE_APPLICATION_CREDENTIALS'):
            try:
                self.provider = GCSStorageProvider(
                    bucket_name=os.getenv('GCS_BUCKET_NAME', 'saas-institute')
                )
                self.provider_type = 'gcs'
                logger.info("Initialized GCS storage provider")
                return
            except Exception as e:
                logger.warning(f"Failed to initialize GCS provider: {e}")
        
        # Try Azure
        if os.getenv('AZURE_STORAGE_CONNECTION_STRING'):
            try:
                self.provider = AzureBlobStorageProvider(
                    connection_string=os.getenv('AZURE_STORAGE_CONNECTION_STRING'),
                    container_name=os.getenv('AZURE_CONTAINER_NAME', 'saas-institute')
                )
                self.provider_type = 'azure'
                logger.info("Initialized Azure storage provider")
                return
            except Exception as e:
                logger.warning(f"Failed to initialize Azure provider: {e}")
        
        # Fallback to local storage (for development)
        logger.warning("No cloud storage provider configured. Using local storage fallback.")
        self.provider = LocalStorageProvider()
        self.provider_type = 'local'
    
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file using configured provider"""
        return await self.provider.upload_file(file_data, file_path, content_type, metadata)
    
    async def download_file(self, file_path: str) -> bytes:
        """Download file using configured provider"""
        return await self.provider.download_file(file_path)
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file using configured provider"""
        return await self.provider.delete_file(file_path)
    
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get file URL using configured provider"""
        return await self.provider.get_file_url(file_path, expires_in)
    
    async def list_files(self, prefix: str = "") -> list:
        """List files using configured provider"""
        return await self.provider.list_files(prefix)
    
    async def get_file_info(self, file_path: str) -> Dict:
        """Get file info using configured provider"""
        return await self.provider.get_file_info(file_path)
    
    def get_provider_type(self) -> str:
        """Get the type of storage provider being used"""
        return self.provider_type

class LocalStorageProvider(CloudStorageProvider):
    """Local file system storage provider (for development/testing)"""
    
    def __init__(self, storage_path: str = 'uploads'):
        self.storage_path = storage_path
        os.makedirs(storage_path, exist_ok=True)
    
    async def upload_file(self, file_data: BinaryIO, file_path: str, 
                          content_type: str = None, metadata: Dict = None) -> str:
        """Upload file to local storage"""
        try:
            full_path = os.path.join(self.storage_path, file_path)
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            # Reset file pointer
            file_data.seek(0)
            
            # Write file
            with open(full_path, 'wb') as f:
                f.write(file_data.read())
            
            # Return relative URL
            return f"/{self.storage_path}/{file_path}"
            
        except Exception as e:
            logger.error(f"Error uploading file locally: {str(e)}")
            raise
    
    async def download_file(self, file_path: str) -> bytes:
        """Download file from local storage"""
        try:
            full_path = os.path.join(self.storage_path, file_path)
            with open(full_path, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Error downloading file locally: {str(e)}")
            raise
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from local storage"""
        try:
            full_path = os.path.join(self.storage_path, file_path)
            os.remove(full_path)
            return True
        except Exception as e:
            logger.error(f"Error deleting file locally: {str(e)}")
            return False
    
    async def get_file_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Get file URL for local storage"""
        return f"/{self.storage_path}/{file_path}"
    
    async def list_files(self, prefix: str = "") -> list:
        """List files in local storage"""
        try:
            files = []
            search_path = os.path.join(self.storage_path, prefix)
            
            for root, dirs, filenames in os.walk(search_path):
                for filename in filenames:
                    full_path = os.path.join(root, filename)
                    relative_path = os.path.relpath(full_path, self.storage_path)
                    
                    stat = os.stat(full_path)
                    files.append({
                        'key': relative_path,
                        'size': stat.st_size,
                        'last_modified': datetime.fromtimestamp(stat.st_mtime),
                        'etag': hashlib.md5(str(stat.st_mtime).encode()).hexdigest()
                    })
            
            return files
        except Exception as e:
            logger.error(f"Error listing local files: {str(e)}")
            return []
    
    async def get_file_info(self, file_path: str) -> Dict:
        """Get local file info"""
        try:
            full_path = os.path.join(self.storage_path, file_path)
            stat = os.stat(full_path)
            
            return {
                'content_length': stat.st_size,
                'content_type': mimetypes.guess_type(full_path)[0] or 'application/octet-stream',
                'last_modified': datetime.fromtimestamp(stat.st_mtime),
                'etag': hashlib.md5(str(stat.st_mtime).encode()).hexdigest()
            }
        except Exception as e:
            logger.error(f"Error getting local file info: {str(e)}")
            return {}

# Global storage service instance
storage_service = CloudStorageService()

# Utility functions
def generate_unique_filename(original_filename: str, prefix: str = "") -> str:
    """Generate unique filename to prevent conflicts"""
    # Extract file extension
    name, ext = os.path.splitext(original_filename)
    
    # Clean filename
    clean_name = "".join(c for c in name if c.isalnum() or c in ('-', '_')).rstrip()
    
    # Generate unique identifier
    unique_id = str(uuid.uuid4())[:8]
    
    # Combine parts
    if prefix:
        filename = f"{prefix}_{clean_name}_{unique_id}{ext}"
    else:
        filename = f"{clean_name}_{unique_id}{ext}"
    
    return filename

def get_file_category(file_path: str) -> str:
    """Determine file category based on path"""
    path_parts = file_path.lower().split('/')
    
    if 'recordings' in path_parts:
        return 'recordings'
    elif 'attachments' in path_parts:
        return 'attachments'
    elif 'avatars' in path_parts:
        return 'avatars'
    elif 'documents' in path_parts:
        return 'documents'
    elif 'images' in path_parts:
        return 'images'
    else:
        return 'general'

async def store_live_session_recording(recording_data: bytes, session_id: int, 
                                      session_title: str, duration: int) -> str:
    """Store live session recording in cloud storage"""
    try:
        # Generate filename
        filename = generate_unique_filename(
            f"session_{session_id}_{session_title.replace(' ', '_')}",
            prefix="recordings/live_sessions"
        )
        
        # Add metadata
        metadata = {
            'session_id': str(session_id),
            'session_title': session_title,
            'duration': str(duration),
            'recorded_at': datetime.utcnow().isoformat(),
            'file_type': 'live_session_recording'
        }
        
        # Upload to cloud storage
        file_url = await storage_service.upload_file(
            recording_data,
            filename,
            content_type='video/mp4',
            metadata=metadata
        )
        
        logger.info(f"Stored live session recording: {filename}")
        return file_url
        
    except Exception as e:
        logger.error(f"Error storing live session recording: {str(e)}")
        raise

async def store_assignment_submission(file_data: BinaryIO, original_filename: str,
                                    user_id: int, assignment_id: int) -> str:
    """Store assignment submission in cloud storage"""
    try:
        # Generate filename
        filename = generate_unique_filename(
            f"user_{user_id}_assignment_{assignment_id}_{original_filename}",
            prefix="attachments/assignments"
        )
        
        # Add metadata
        metadata = {
            'user_id': str(user_id),
            'assignment_id': str(assignment_id),
            'original_filename': original_filename,
            'submitted_at': datetime.utcnow().isoformat(),
            'file_type': 'assignment_submission'
        }
        
        # Determine content type
        content_type, _ = mimetypes.guess_type(original_filename)
        
        # Upload to cloud storage
        file_url = await storage_service.upload_file(
            file_data,
            filename,
            content_type=content_type,
            metadata=metadata
        )
        
        logger.info(f"Stored assignment submission: {filename}")
        return file_url
        
    except Exception as e:
        logger.error(f"Error storing assignment submission: {str(e)}")
        raise

async def store_user_avatar(image_data: BinaryIO, user_id: int) -> str:
    """Store user avatar in cloud storage"""
    try:
        # Generate filename
        filename = generate_unique_filename(
            f"user_{user_id}_avatar",
            prefix="avatars/users"
        )
        
        # Add metadata
        metadata = {
            'user_id': str(user_id),
            'uploaded_at': datetime.utcnow().isoformat(),
            'file_type': 'user_avatar'
        }
        
        # Upload to cloud storage
        file_url = await storage_service.upload_file(
            image_data,
            filename,
            content_type='image/jpeg',
            metadata=metadata
        )
        
        logger.info(f"Stored user avatar: {filename}")
        return file_url
        
    except Exception as e:
        logger.error(f"Error storing user avatar: {str(e)}")
        raise

if __name__ == "__main__":
    import asyncio
    
    async def test_storage():
        """Test cloud storage functionality"""
        try:
            # Test file info
            info = await storage_service.get_file_info('test.txt')
            print(f"Storage provider type: {storage_service.get_provider_type()}")
            print(f"File info: {info}")
            
        except Exception as e:
            print(f"Storage test error: {e}")
    
    asyncio.run(test_storage())