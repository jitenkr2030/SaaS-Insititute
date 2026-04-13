import requests
import json
from typing import Dict, Optional, List
from flask import current_app
import logging

logger = logging.getLogger(__name__)

class TranslationService:
    """Translation service using multiple providers"""
    
    def __init__(self):
        self.providers = {
            'google': self._translate_with_google,
            'microsoft': self._translate_with_microsoft,
            'fallback': self._translate_with_fallback
        }
        
        # Cache for translations
        self._cache = {}
    
    def translate_text(self, text: str, target_lang: str, source_lang: str = 'auto', preferred_provider: str = 'google') -> Dict:
        """Translate text using preferred provider with fallback"""
        if not text or not target_lang:
            return {'success': False, 'error': 'Text and target language are required'}
        
        # Check cache first
        cache_key = f"{source_lang}:{target_lang}:{text[:100]}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        # Try preferred provider first
        provider_func = self.providers.get(preferred_provider, self.providers['google'])
        result = provider_func(text, source_lang, target_lang)
        
        # If preferred provider fails, try fallback
        if not result.get('success') and preferred_provider != 'fallback':
            logger.warning(f"Provider {preferred_provider} failed, trying fallback")
            result = self.providers['fallback'](text, source_lang, target_lang)
        
        # Cache successful results
        if result.get('success'):
            self._cache[cache_key] = result
        
        return result
    
    def _translate_with_google(self, text: str, source_lang: str, target_lang: str) -> Dict:
        """Translate using Google Translate API (free version)"""
        try:
            # Using a simple translation library approach
            # In production, you'd use Google Cloud Translation API
            url = "https://translate.googleapis.com/translate_a/single"
            params = {
                'client': 'gtx',
                'sl': source_lang,
                'tl': target_lang,
                'dt': 't',
                'q': text
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data and len(data) > 0 and data[0]:
                    translated_text = ''.join([item[0] for item in data[0] if item[0]])
                    
                    return {
                        'success': True,
                        'translated_text': translated_text,
                        'source_language': source_lang,
                        'target_language': target_lang,
                        'provider': 'google'
                    }
            
            return {'success': False, 'error': 'Translation failed'}
            
        except Exception as e:
            logger.error(f"Google translation error: {e}")
            return {'success': False, 'error': str(e)}
    
    def _translate_with_microsoft(self, text: str, source_lang: str, target_lang: str) -> Dict:
        """Translate using Microsoft Translator (placeholder)"""
        # In production, you'd implement Microsoft Translator API
        # For now, return a placeholder response
        return {
            'success': True,
            'translated_text': f"[Microsoft translated] {text}",
            'source_language': source_lang,
            'target_language': target_lang,
            'provider': 'microsoft'
        }
    
    def _translate_with_fallback(self, text: str, source_lang: str, target_lang: str) -> Dict:
        """Fallback translation method"""
        # Simple fallback - return original text with language indicator
        return {
            'success': True,
            'translated_text': f"[{target_lang.upper()}] {text}",
            'source_language': source_lang,
            'target_language': target_lang,
            'provider': 'fallback'
        }
    
    def detect_language(self, text: str) -> Dict:
        """Detect language of text"""
        try:
            url = "https://translate.googleapis.com/translate_a/single"
            params = {
                'client': 'gtx',
                'dt': 'ld',
                'q': text
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data and len(data) > 2 and data[2]:
                    detected_lang = data[2]
                    
                    return {
                        'success': True,
                        'detected_language': detected_lang,
                        'confidence': 0.8,
                        'provider': 'google'
                    }
            
            return {'success': False, 'error': 'Language detection failed'}
            
        except Exception as e:
            logger.error(f"Language detection error: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_supported_languages(self) -> List[Dict]:
        """Get list of supported languages"""
        return [
            {'code': 'en', 'name': 'English', 'native_name': 'English'},
            {'code': 'es', 'name': 'Spanish', 'native_name': 'Español'},
            {'code': 'fr', 'name': 'French', 'native_name': 'Français'},
            {'code': 'de', 'name': 'German', 'native_name': 'Deutsch'},
            {'code': 'it', 'name': 'Italian', 'native_name': 'Italiano'},
            {'code': 'pt', 'name': 'Portuguese', 'native_name': 'Português'},
            {'code': 'ru', 'name': 'Russian', 'native_name': 'Русский'},
            {'code': 'ja', 'name': 'Japanese', 'native_name': '日本語'},
            {'code': 'ko', 'name': 'Korean', 'native_name': '한국어'},
            {'code': 'zh', 'name': 'Chinese', 'native_name': '中文'},
            {'code': 'ar', 'name': 'Arabic', 'native_name': 'العربية'},
            {'code': 'hi', 'name': 'Hindi', 'native_name': 'हिन्दी'}
        ]
    
    def translate_content_batch(self, content_list: List[Dict], target_lang: str, source_lang: str = 'auto') -> List[Dict]:
        """Translate multiple content items"""
        results = []
        
        for item in content_list:
            text = item.get('text', '')
            if text:
                translation_result = self.translate_text(text, target_lang, source_lang)
                results.append({
                    'id': item.get('id'),
                    'original_text': text,
                    'translated_text': translation_result.get('translated_text', text),
                    'success': translation_result.get('success', False)
                })
            else:
                results.append({
                    'id': item.get('id'),
                    'original_text': '',
                    'translated_text': '',
                    'success': False
                })
        
        return results

# Global translation service instance
translation_service = TranslationService()