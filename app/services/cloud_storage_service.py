"""
Cloud Storage Service - Handle file storage with AWS S3 and Google Cloud
"""

import os
import boto3
import logging
from datetime import datetime, timedelta
from typing import Optional, BinaryIO, Dict, List
from werkzeug.utils import secure_filename
import mimetypes

logger = logging.getLogger(__name__)

class CloudStorageService:
    """Service for managing cloud storage across multiple providers"""
    
    def __init__(self):
        self.provider = os.getenv('CLOUD_STORAGE_PROVIDER', 'aws').lower()
        self.bucket_name = os.getenv('CLOUD_STORAGE_BUCKET')
        self.region = os.getenv('CLOUD_STORAGE_REGION', 'us-east-1')
        
        if self.provider == 'aws':
            self._init_aws_s3()
        elif self.provider == 'gcp':
            self._init_gcp_storage()
        else:
            raise ValueError(f"Unsupported storage provider: {self.provider}")
    
    def _init_aws_s3(self):
        """Initialize AWS S3 client"""
        try:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
                aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
                region_name=self.region
            )
            
            # Test connection
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            logger.info("AWS S3 client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize AWS S3: {str(e)}")
            raise
    
    def _init_gcp_storage(self):
        """Initialize Google Cloud Storage client"""
        try:
            from google.cloud import storage
            self.gcs_client = storage.Client(
                project=os.getenv('GCP_PROJECT_ID')
            )
            self.gcs_bucket = self.gcs_client.bucket(self.bucket_name)
            
            # Test connection
            self.gcs_bucket.reload()
            logger.info("Google Cloud Storage client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Google Cloud Storage: {str(e)}")
            raise
    
    def upload_file(self, file: BinaryIO, filename: str, 
                   folder: str = 'uploads', 
                   content_type: Optional[str] = None,
                   metadata: Optional[Dict] = None) -> Dict:
        """Upload a file to cloud storage"""
        try:
            # Generate secure filename
            secure_name = secure_filename(filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            object_key = f"{folder}/{timestamp}_{secure_name}"
            
            # Determine content type
            if not content_type:
                content_type, _ = mimetypes.guess_type(filename)
                content_type = content_type or 'application/octet-stream'
            
            if self.provider == 'aws':
                return self._upload_aws_s3(file, object_key, content_type, metadata)
            elif self.provider == 'gcp':
                return self._upload_gcp_storage(file, object_key, content_type, metadata)
                
        except Exception as e:
            logger.error(f"Error uploading file {filename}: {str(e)}")
            raise
    
    def _upload_aws_s3(self, file: BinaryIO, object_key: str, 
                      content_type: str, metadata: Optional[Dict]) -> Dict:
        """Upload file to AWS S3"""
        try:
            # Prepare extra args
            extra_args = {
                'ContentType': content_type,
                'ACL': 'private'  # Change to 'public-read' if needed
            }
            
            if metadata:
                extra_args['Metadata'] = metadata
            
            # Upload file
            self.s3_client.upload_fileobj(
                file,
                self.bucket_name,
                object_key,
                ExtraArgs=extra_args
            )
            
            # Generate presigned URL (valid for 1 hour)
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': object_key},
                ExpiresIn=3600
            )
            
            return {
                'success': True,
                'object_key': object_key,
                'url': url,
                'provider': 'aws',
                'bucket': self.bucket_name,
                'content_type': content_type
            }
            
        except Exception as e:
            logger.error(f"Error uploading to AWS S3: {str(e)}")
            raise
    
    def _upload_gcp_storage(self, file: BinaryIO, object_key: str,
                           content_type: str, metadata: Optional[Dict]) -> Dict:
        """Upload file to Google Cloud Storage"""
        try:
            # Create blob object
            blob = self.gcs_bucket.blob(object_key)
            
            # Set metadata
            blob.content_type = content_type
            if metadata:
                blob.metadata = metadata
            
            # Upload file
            blob.upload_from_file(file)
            
            # Generate signed URL (valid for 1 hour)
            url = blob.generate_signed_url(
                version='v4',
                expiration=timedelta(hours=1),
                method='GET'
            )
            
            return {
                'success': True,
                'object_key': object_key,
                'url': url,
                'provider': 'gcp',
                'bucket': self.bucket_name,
                'content_type': content_type
            }
            
        except Exception as e:
            logger.error(f"Error uploading to Google Cloud Storage: {str(e)}")
            raise
    
    def download_file(self, object_key: str) -> BinaryIO:
        """Download a file from cloud storage"""
        try:
            if self.provider == 'aws':
                return self._download_aws_s3(object_key)
            elif self.provider == 'gcp':
                return self._download_gcp_storage(object_key)
                
        except Exception as e:
            logger.error(f"Error downloading file {object_key}: {str(e)}")
            raise
    
    def _download_aws_s3(self, object_key: str) -> BinaryIO:
        """Download file from AWS S3"""
        try:
            import io
            buffer = io.BytesIO()
            
            self.s3_client.download_fileobj(
                self.bucket_name,
                object_key,
                buffer
            )
            
            buffer.seek(0)
            return buffer
            
        except Exception as e:
            logger.error(f"Error downloading from AWS S3: {str(e)}")
            raise
    
    def _download_gcp_storage(self, object_key: str) -> BinaryIO:
        """Download file from Google Cloud Storage"""
        try:
            import io
            buffer = io.BytesIO()
            
            blob = self.gcs_bucket.blob(object_key)
            blob.download_to_file(buffer)
            
            buffer.seek(0)
            return buffer
            
        except Exception as e:
            logger.error(f"Error downloading from Google Cloud Storage: {str(e)}")
            raise
    
    def delete_file(self, object_key: str) -> bool:
        """Delete a file from cloud storage"""
        try:
            if self.provider == 'aws':
                self.s3_client.delete_object(Bucket=self.bucket_name, Key=object_key)
            elif self.provider == 'gcp':
                blob = self.gcs_bucket.blob(object_key)
                blob.delete()
            
            logger.info(f"Deleted file: {object_key}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting file {object_key}: {str(e)}")
            return False
    
    def list_files(self, folder: str = '', max_results: int = 100) -> List[Dict]:
        """List files in a folder"""
        try:
            if self.provider == 'aws':
                return self._list_aws_s3(folder, max_results)
            elif self.provider == 'gcp':
                return self._list_gcp_storage(folder, max_results)
                
        except Exception as e:
            logger.error(f"Error listing files in {folder}: {str(e)}")
            return []
    
    def _list_aws_s3(self, folder: str, max_results: int) -> List[Dict]:
        """List files from AWS S3"""
        try:
            prefix = folder + '/' if folder else ''
            
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=max_results
            )
            
            files = []
            for obj in response.get('Contents', []):
                files.append({
                    'object_key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'],
                    'etag': obj['ETag']
                })
            
            return files
            
        except Exception as e:
            logger.error(f"Error listing AWS S3 files: {str(e)}")
            return []
    
    def _list_gcp_storage(self, folder: str, max_results: int) -> List[Dict]:
        """List files from Google Cloud Storage"""
        try:
            prefix = folder + '/' if folder else ''
            
            blobs = self.gcs_client.list_blobs(
                self.bucket_name,
                prefix=prefix,
                max_results=max_results
            )
            
            files = []
            for blob in blobs:
                files.append({
                    'object_key': blob.name,
                    'size': blob.size,
                    'last_modified': blob.updated,
                    'etag': blob.etag
                })
            
            return files
            
        except Exception as e:
            logger.error(f"Error listing Google Cloud Storage files: {str(e)}")
            return []
    
    def get_presigned_url(self, object_key: str, expiration: int = 3600) -> Optional[str]:
        """Generate a presigned URL for file access"""
        try:
            if self.provider == 'aws':
                return self.s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': self.bucket_name, 'Key': object_key},
                    ExpiresIn=expiration
                )
            elif self.provider == 'gcp':
                blob = self.gcs_bucket.blob(object_key)
                return blob.generate_signed_url(
                    version='v4',
                    expiration=timedelta(seconds=expiration),
                    method='GET'
                )
                
        except Exception as e:
            logger.error(f"Error generating presigned URL for {object_key}: {str(e)}")
            return None
    
    def get_file_info(self, object_key: str) -> Optional[Dict]:
        """Get file information"""
        try:
            if self.provider == 'aws':
                response = self.s3_client.head_object(Bucket=self.bucket_name, Key=object_key)
                return {
                    'size': response['ContentLength'],
                    'last_modified': response['LastModified'],
                    'content_type': response['ContentType'],
                    'etag': response['ETag'],
                    'metadata': response.get('Metadata', {})
                }
            elif self.provider == 'gcp':
                blob = self.gcs_bucket.blob(object_key)
                blob.reload()
                return {
                    'size': blob.size,
                    'last_modified': blob.updated,
                    'content_type': blob.content_type,
                    'etag': blob.etag,
                    'metadata': blob.metadata or {}
                }
                
        except Exception as e:
            logger.error(f"Error getting file info for {object_key}: {str(e)}")
            return None

# Specialized storage classes for different use cases
class LiveSessionStorage(CloudStorageService):
    """Storage for live session recordings"""
    
    def __init__(self):
        super().__init__()
        self.folder = 'live-session-recordings'
    
    def save_recording(self, file: BinaryIO, session_id: str, 
                      recording_type: str = 'video') -> Dict:
        """Save a live session recording"""
        filename = f"session_{session_id}_{recording_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.webm"
        
        metadata = {
            'session_id': session_id,
            'recording_type': recording_type,
            'recorded_at': datetime.now().isoformat()
        }
        
        return self.upload_file(file, filename, self.folder, metadata=metadata)

class UserUploadStorage(CloudStorageService):
    """Storage for user uploads"""
    
    def __init__(self):
        super().__init__()
        self.folder = 'user-uploads'
    
    def save_user_file(self, file: BinaryIO, user_id: str, 
                      filename: str, file_type: str = 'general') -> Dict:
        """Save a user-uploaded file"""
        user_folder = f"{self.folder}/user_{user_id}/{file_type}"
        
        metadata = {
            'user_id': user_id,
            'file_type': file_type,
            'uploaded_at': datetime.now().isoformat()
        }
        
        return self.upload_file(file, filename, user_folder, metadata=metadata)

class AnalyticsExportStorage(CloudStorageService):
    """Storage for analytics exports"""
    
    def __init__(self):
        super().__init__()
        self.folder = 'analytics-exports'
    
    def save_export(self, file: BinaryIO, export_type: str, 
                   date_range: str) -> Dict:
        """Save an analytics export"""
        filename = f"analytics_{export_type}_{date_range}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        metadata = {
            'export_type': export_type,
            'date_range': date_range,
            'generated_at': datetime.now().isoformat()
        }
        
        return self.upload_file(file, filename, self.folder, metadata=metadata)

# Singleton instances
cloud_storage = CloudStorageService()
live_session_storage = LiveSessionStorage()
user_upload_storage = UserUploadStorage()
analytics_export_storage = AnalyticsExportStorage()