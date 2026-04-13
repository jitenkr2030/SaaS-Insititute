import os
import uuid
import hashlib
from datetime import datetime
from typing import Dict, Optional, List
from werkzeug.utils import secure_filename
from flask import current_app, request
import logging
from PIL import Image
import io

logger = logging.getLogger(__name__)

class FileStorageService:
    """File storage service for handling uploads, recordings, and attachments"""
    
    def __init__(self):
        # Initialize with default config, will be updated when app context is available
        self.upload_folder = 'uploads'
        self.allowed_extensions = {
            'image': {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'},
            'video': {'mp4', 'avi', 'mov', 'wmv', 'flv', 'webm'},
            'audio': {'mp3', 'wav', 'ogg', 'flac', 'aac'},
            'document': {'pdf', 'doc', 'docx', 'txt', 'rtf', 'odt'},
            'spreadsheet': {'xls', 'xlsx', 'csv', 'ods'},
            'presentation': {'ppt', 'pptx', 'odp'},
            'archive': {'zip', 'rar', '7z', 'tar', 'gz'}
        }
        
        # Ensure upload folders exist
        self._ensure_upload_folders()
    
    def init_app(self, app):
        """Initialize with Flask app context"""
        self.upload_folder = app.config.get('UPLOAD_FOLDER', 'uploads')
    
    def _ensure_upload_folders(self):
        """Create necessary upload folders"""
        folders = [
            self.upload_folder,
            os.path.join(self.upload_folder, 'images'),
            os.path.join(self.upload_folder, 'videos'),
            os.path.join(self.upload_folder, 'documents'),
            os.path.join(self.upload_folder, 'recordings'),
            os.path.join(self.upload_folder, 'avatars'),
            os.path.join(self.upload_folder, 'temp')
        ]
        
        for folder in folders:
            os.makedirs(folder, exist_ok=True)
    
    def get_file_type(self, filename: str) -> str:
        """Determine file type based on extension"""
        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        
        for file_type, extensions in self.allowed_extensions.items():
            if ext in extensions:
                return file_type
        
        return 'other'
    
    def is_allowed_file(self, filename: str, file_types: List[str] = None) -> bool:
        """Check if file type is allowed"""
        if not filename:
            return False
        
        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        
        if file_types:
            allowed_exts = set()
            for file_type in file_types:
                allowed_exts.update(self.allowed_extensions.get(file_type, []))
            return ext in allowed_exts
        
        # Check all allowed extensions
        all_extensions = set()
        for extensions in self.allowed_extensions.values():
            all_extensions.update(extensions)
        
        return ext in all_extensions
    
    def generate_filename(self, original_filename: str, prefix: str = '') -> str:
        """Generate unique filename"""
        ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        
        if prefix:
            filename = f"{prefix}_{timestamp}_{unique_id}.{ext}"
        else:
            filename = f"{timestamp}_{unique_id}.{ext}"
        
        return secure_filename(filename)
    
    def save_uploaded_file(self, file, folder: str = '', prefix: str = '') -> Dict:
        """Save uploaded file and return file info"""
        try:
            if not file or not file.filename:
                return {'success': False, 'error': 'No file provided'}
            
            original_filename = file.filename
            file_type = self.get_file_type(original_filename)
            
            # Validate file type
            if not self.is_allowed_file(original_filename):
                return {'success': False, 'error': 'File type not allowed'}
            
            # Generate unique filename
            filename = self.generate_filename(original_filename, prefix)
            
            # Determine save path
            if folder:
                save_path = os.path.join(self.upload_folder, folder)
                os.makedirs(save_path, exist_ok=True)
            else:
                save_path = os.path.join(self.upload_folder, file_type + 's')
                os.makedirs(save_path, exist_ok=True)
            
            file_path = os.path.join(save_path, filename)
            
            # Save file
            file.save(file_path)
            
            # Get file info
            file_size = os.path.getsize(file_path)
            file_hash = self._calculate_file_hash(file_path)
            
            # Process image if needed
            processed_info = {}
            if file_type == 'image':
                processed_info = self._process_image(file_path)
            
            return {
                'success': True,
                'filename': filename,
                'original_filename': original_filename,
                'file_path': file_path,
                'file_url': f"/files/{file_type + 's'}/{filename}" if not folder else f"/files/{folder}/{filename}",
                'file_type': file_type,
                'file_size': file_size,
                'file_hash': file_hash,
                'uploaded_at': datetime.utcnow().isoformat(),
                **processed_info
            }
            
        except Exception as e:
            logger.error(f"Error saving file: {e}")
            return {'success': False, 'error': str(e)}
    
    def save_recording(self, video_data: bytes, filename: str, session_id: str, user_id: str) -> Dict:
        """Save video recording from live session"""
        try:
            # Generate filename with session info
            prefix = f"session_{session_id}_user_{user_id}"
            recording_filename = self.generate_filename(filename, prefix)
            
            # Save to recordings folder
            recordings_path = os.path.join(self.upload_folder, 'recordings')
            os.makedirs(recordings_path, exist_ok=True)
            
            file_path = os.path.join(recordings_path, recording_filename)
            
            # Save video data
            with open(file_path, 'wb') as f:
                f.write(video_data)
            
            file_size = len(video_data)
            file_hash = hashlib.md5(video_data).hexdigest()
            
            return {
                'success': True,
                'filename': recording_filename,
                'file_path': file_path,
                'file_url': f"/files/recordings/{recording_filename}",
                'file_type': 'video',
                'file_size': file_size,
                'file_hash': file_hash,
                'session_id': session_id,
                'user_id': user_id,
                'recorded_at': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error saving recording: {e}")
            return {'success': False, 'error': str(e)}
    
    def _process_image(self, file_path: str) -> Dict:
        """Process uploaded image (resize, optimize)"""
        try:
            with Image.open(file_path) as img:
                original_width, original_height = img.size
                
                # Create different sizes
                sizes = {
                    'thumbnail': (150, 150),
                    'medium': (500, 500),
                    'large': (1200, 1200)
                }
                
                processed_images = {}
                
                for size_name, size in sizes.items():
                    # Create copy for resizing
                    img_copy = img.copy()
                    
                    # Resize while maintaining aspect ratio
                    img_copy.thumbnail(size, Image.Resampling.LANCZOS)
                    
                    # Save processed image
                    base_name, ext = os.path.splitext(file_path)
                    processed_filename = f"{base_name}_{size_name}{ext}"
                    img_copy.save(processed_filename, optimize=True, quality=85)
                    
                    processed_images[f'{size_name}_url'] = processed_filename.replace(self.upload_folder, '/files')
                    processed_images[f'{size_name}_size'] = os.path.getsize(processed_filename)
                
                return {
                    'original_width': original_width,
                    'original_height': original_height,
                    'processed_images': processed_images
                }
                
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            return {}
    
    def _calculate_file_hash(self, file_path: str) -> str:
        """Calculate MD5 hash of file"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def delete_file(self, file_path: str) -> Dict:
        """Delete file from storage"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                
                # Also delete processed images if it's an image
                if self.get_file_type(file_path) == 'image':
                    base_name, ext = os.path.splitext(file_path)
                    for size in ['thumbnail', 'medium', 'large']:
                        processed_file = f"{base_name}_{size}{ext}"
                        if os.path.exists(processed_file):
                            os.remove(processed_file)
                
                return {'success': True, 'message': 'File deleted successfully'}
            else:
                return {'success': False, 'error': 'File not found'}
                
        except Exception as e:
            logger.error(f"Error deleting file: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_file_info(self, file_path: str) -> Dict:
        """Get file information"""
        try:
            if not os.path.exists(file_path):
                return {'success': False, 'error': 'File not found'}
            
            stat = os.stat(file_path)
            filename = os.path.basename(file_path)
            file_type = self.get_file_type(filename)
            
            return {
                'success': True,
                'filename': filename,
                'file_path': file_path,
                'file_url': file_path.replace(self.upload_folder, '/files'),
                'file_type': file_type,
                'file_size': stat.st_size,
                'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting file info: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_storage_stats(self) -> Dict:
        """Get storage statistics"""
        try:
            total_size = 0
            file_count = 0
            type_stats = {}
            
            for root, dirs, files in os.walk(self.upload_folder):
                for file in files:
                    file_path = os.path.join(root, file)
                    file_size = os.path.getsize(file_path)
                    total_size += file_size
                    file_count += 1
                    
                    # Categorize by type
                    filename = os.path.basename(file_path)
                    file_type = self.get_file_type(filename)
                    
                    if file_type not in type_stats:
                        type_stats[file_type] = {'count': 0, 'size': 0}
                    
                    type_stats[file_type]['count'] += 1
                    type_stats[file_type]['size'] += file_size
            
            return {
                'total_files': file_count,
                'total_size': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'type_breakdown': type_stats
            }
            
        except Exception as e:
            logger.error(f"Error getting storage stats: {e}")
            return {'error': str(e)}
    
    def cleanup_temp_files(self, hours: int = 24) -> Dict:
        """Clean up temporary files older than specified hours"""
        try:
            temp_path = os.path.join(self.upload_folder, 'temp')
            if not os.path.exists(temp_path):
                return {'success': True, 'deleted_count': 0}
            
            cutoff_time = datetime.utcnow().timestamp() - (hours * 3600)
            deleted_count = 0
            
            for filename in os.listdir(temp_path):
                file_path = os.path.join(temp_path, filename)
                if os.path.getmtime(file_path) < cutoff_time:
                    os.remove(file_path)
                    deleted_count += 1
            
            return {
                'success': True,
                'deleted_count': deleted_count
            }
            
        except Exception as e:
            logger.error(f"Error cleaning up temp files: {e}")
            return {'success': False, 'error': str(e)}

# Global file storage service instance
file_storage_service = FileStorageService()