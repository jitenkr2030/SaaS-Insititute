import requests
import json
from datetime import datetime
from typing import Dict, List, Optional

class ServiceClient:
    """Client for interacting with microservices"""
    
    def __init__(self):
        self.webrtc_url = "http://localhost:3002"
        self.translation_url = "http://localhost:3001"
        self.storage_url = "http://localhost:3004"
    
    def translate_text(self, text: str, target_lang: str, source_lang: str = 'auto') -> Dict:
        """Translate text using translation service"""
        try:
            response = requests.post(f"{self.translation_url}/translate", json={
                'text': text,
                'from': source_lang,
                'to': target_lang
            })
            return response.json()
        except Exception as e:
            print(f"Translation error: {e}")
            return {"success": False, "error": str(e)}
    
    def detect_language(self, text: str) -> Dict:
        """Detect language of text"""
        try:
            response = requests.post(f"{self.translation_url}/detect", json={
                'text': text
            })
            return response.json()
        except Exception as e:
            print(f"Language detection error: {e}")
            return {"success": False, "error": str(e)}
    
    def upload_file(self, file_data: bytes, filename: str, content_type: str, prefix: str = "") -> Dict:
        """Upload file to storage service"""
        try:
            files = {'file': (filename, file_data, content_type)}
            data = {'prefix': prefix}
            
            response = requests.post(f"{self.storage_url}/upload", files=files, data=data)
            return response.json()
        except Exception as e:
            print(f"File upload error: {e}")
            return {"success": False, "error": str(e)}
    
    def upload_recording(self, video_data: bytes, filename: str, session_id: str, user_id: str, duration: int = 0) -> Dict:
        """Upload video recording to storage service"""
        try:
            files = {'video': (filename, video_data, 'video/mp4')}
            data = {
                'sessionId': session_id,
                'userId': user_id,
                'duration': duration
            }
            
            response = requests.post(f"{self.storage_url}/upload/recording", files=files, data=data)
            return response.json()
        except Exception as e:
            print(f"Recording upload error: {e}")
            return {"success": False, "error": str(e)}
    
    def get_webrtc_session_info(self, session_id: str) -> Dict:
        """Get WebRTC session information"""
        try:
            response = requests.get(f"{self.webrtc_url}/sessions/{session_id}")
            return response.json()
        except Exception as e:
            print(f"WebRTC session error: {e}")
            return {"success": False, "error": str(e)}
    
    def get_supported_languages(self) -> Dict:
        """Get supported languages from translation service"""
        try:
            response = requests.get(f"{self.translation_url}/languages")
            return response.json()
        except Exception as e:
            print(f"Languages error: {e}")
            return {"success": False, "error": str(e)}

# Global service client instance
service_client = ServiceClient()