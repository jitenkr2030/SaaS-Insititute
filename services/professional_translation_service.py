"""
Professional Translation Service Integration
Supports Google Translate, DeepL, and Microsoft Translator
"""

import os
import requests
import json
import logging
from typing import Dict, List, Optional, Tuple
from abc import ABC, abstractmethod
from datetime import datetime

logger = logging.getLogger(__name__)

class TranslationProvider(ABC):
    """Abstract base class for translation providers"""
    
    @abstractmethod
    async def translate(self, text: str, target_language: str, source_language: str = 'auto') -> Tuple[str, float]:
        """
        Translate text to target language
        Returns: (translated_text, confidence_score)
        """
        pass
    
    @abstractmethod
    async def detect_language(self, text: str) -> str:
        """Detect the language of the given text"""
        pass
    
    @abstractmethod
    def get_supported_languages(self) -> List[str]:
        """Get list of supported language codes"""
        pass

class GoogleTranslateProvider(TranslationProvider):
    """Google Translate API provider"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://translation.googleapis.com/language/translate/v2"
    
    async def translate(self, text: str, target_language: str, source_language: str = 'auto') -> Tuple[str, float]:
        try:
            url = f"{self.base_url}"
            params = {
                'key': self.api_key,
                'q': text,
                'target': target_language,
                'source': source_language if source_language != 'auto' else None,
                'format': 'text'
            }
            
            response = requests.post(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            translated_text = data['data']['translations'][0]['translatedText']
            
            # Google doesn't provide confidence scores in basic API
            confidence_score = 0.85  # Default confidence
            
            return translated_text, confidence_score
            
        except Exception as e:
            logger.error(f"Google Translate error: {str(e)}")
            raise
    
    async def detect_language(self, text: str) -> str:
        try:
            url = f"{self.base_url}/detect"
            params = {
                'key': self.api_key,
                'q': text
            }
            
            response = requests.post(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            detected_language = data['data']['detections'][0][0]['language']
            
            return detected_language
            
        except Exception as e:
            logger.error(f"Google language detection error: {str(e)}")
            return 'en'  # Default to English
    
    def get_supported_languages(self) -> List[str]:
        # Google Translate supports many languages
        return [
            'af', 'sq', 'am', 'ar', 'hy', 'az', 'eu', 'be', 'bn', 'bs', 'bg', 'ca', 'ceb',
            'ny', 'zh-cn', 'zh-tw', 'co', 'hr', 'cs', 'da', 'nl', 'en', 'eo', 'et', 'tl',
            'fi', 'fr', 'fy', 'gl', 'ka', 'de', 'el', 'gu', 'ht', 'ha', 'haw', 'iw', 'he',
            'hi', 'hmn', 'hu', 'is', 'ig', 'id', 'ga', 'it', 'ja', 'jw', 'kn', 'kk', 'km',
            'ko', 'ku', 'ky', 'lo', 'la', 'lv', 'lt', 'lb', 'mk', 'mg', 'ms', 'ml', 'mt',
            'mi', 'mr', 'mn', 'my', 'ne', 'no', 'or', 'ps', 'fa', 'pl', 'pt', 'pa', 'ro',
            'ru', 'sm', 'gd', 'sr', 'st', 'sn', 'sd', 'si', 'sk', 'sl', 'so', 'es', 'su',
            'sw', 'sv', 'tg', 'ta', 'te', 'th', 'tr', 'uk', 'ur', 'ug', 'uz', 'vi', 'cy',
            'xh', 'yi', 'yo', 'zu'
        ]

class DeepLProvider(TranslationProvider):
    """DeepL API provider"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api-free.deepl.com/v2/translate"
    
    async def translate(self, text: str, target_language: str, source_language: str = 'auto') -> Tuple[str, float]:
        try:
            headers = {
                'Authorization': f'DeepL-Auth-Key {self.api_key}',
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            
            data = {
                'text': text,
                'target_lang': target_language.upper()
            }
            
            if source_language != 'auto':
                data['source_lang'] = source_language.upper()
            
            response = requests.post(self.base_url, headers=headers, data=data)
            response.raise_for_status()
            
            result = response.json()
            translated_text = result['translations'][0]['text']
            
            # DeepL provides high-quality translations
            confidence_score = 0.95
            
            return translated_text, confidence_score
            
        except Exception as e:
            logger.error(f"DeepL error: {str(e)}")
            raise
    
    async def detect_language(self, text: str) -> str:
        # DeepL doesn't have a separate detection endpoint
        # We'll use auto-detection in translate
        try:
            translated, _ = await self.translate(text[:100], 'EN', 'auto')
            # This is a workaround - in production, you'd use a proper detection service
            return 'auto'
        except:
            return 'en'
    
    def get_supported_languages(self) -> List[str]:
        # DeepL supports fewer languages but with higher quality
        return [
            'bg', 'cs', 'da', 'de', 'el', 'en', 'es', 'et', 'fi', 'fr', 'hu', 'id',
            'it', 'ja', 'ko', 'lt', 'lv', 'nb', 'nl', 'pl', 'pt', 'ro', 'ru', 'sk',
            'sl', 'sv', 'tr', 'uk', 'zh'
        ]

class MicrosoftTranslatorProvider(TranslationProvider):
    """Microsoft Azure Translator provider"""
    
    def __init__(self, api_key: str, region: str = 'global'):
        self.api_key = api_key
        self.region = region
        self.base_url = "https://api.cognitive.microsofttranslator.com"
        self.token_url = f"{self.base_url}/sts/v1.0/issuetoken"
    
    async def _get_access_token(self) -> str:
        """Get access token for Microsoft Translator"""
        headers = {
            'Ocp-Apim-Subscription-Key': self.api_key,
            'Ocp-Apim-Subscription-Region': self.region
        }
        
        response = requests.post(self.token_url, headers=headers)
        response.raise_for_status()
        
        return response.text
    
    async def translate(self, text: str, target_language: str, source_language: str = 'auto') -> Tuple[str, float]:
        try:
            access_token = await self._get_access_token()
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'text': [text]
            }
            
            params = {
                'api-version': '3.0',
                'to': target_language
            }
            
            if source_language != 'auto':
                params['from'] = source_language
            
            url = f"{self.base_url}/translate"
            response = requests.post(url, headers=headers, params=params, json=data)
            response.raise_for_status()
            
            result = response.json()
            translated_text = result[0]['translations'][0]['text']
            
            # Microsoft provides confidence scores in some cases
            confidence = result[0]['translations'][0].get('confidence', 0.9)
            
            return translated_text, confidence
            
        except Exception as e:
            logger.error(f"Microsoft Translator error: {str(e)}")
            raise
    
    async def detect_language(self, text: str) -> str:
        try:
            access_token = await self._get_access_token()
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'text': [text]
            }
            
            params = {
                'api-version': '3.0'
            }
            
            url = f"{self.base_url}/detect"
            response = requests.post(url, headers=headers, params=params, json=data)
            response.raise_for_status()
            
            result = response.json()
            detected_language = result[0]['language']
            
            return detected_language
            
        except Exception as e:
            logger.error(f"Microsoft language detection error: {str(e)}")
            return 'en'
    
    def get_supported_languages(self) -> List[str]:
        # Microsoft Translator supports many languages
        return [
            'af', 'ar', 'bg', 'bn', 'bs', 'ca', 'cs', 'cy', 'da', 'de', 'el', 'en', 'es',
            'et', 'fa', 'fi', 'fr', 'ga', 'gu', 'he', 'hi', 'hr', 'hu', 'id', 'is', 'it',
            'ja', 'kn', 'ko', 'lt', 'lv', 'ml', 'mr', 'ms', 'mt', 'nb', 'nl', 'pa', 'pl',
            'pt', 'ro', 'ru', 'sk', 'sl', 'sr', 'sv', 'sw', 'ta', 'te', 'th', 'tr', 'uk',
            'ur', 'vi', 'zh'
        ]

class ProfessionalTranslationService:
    """Service that manages multiple translation providers"""
    
    def __init__(self):
        self.providers = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize available translation providers"""
        
        # Initialize Google Translate
        google_api_key = os.getenv('GOOGLE_TRANSLATE_API_KEY')
        if google_api_key:
            self.providers['google'] = GoogleTranslateProvider(google_api_key)
            logger.info("Google Translate provider initialized")
        
        # Initialize DeepL
        deepl_api_key = os.getenv('DEEPL_API_KEY')
        if deepl_api_key:
            self.providers['deepl'] = DeepLProvider(deepl_api_key)
            logger.info("DeepL provider initialized")
        
        # Initialize Microsoft Translator
        ms_api_key = os.getenv('MICROSOFT_TRANSLATOR_API_KEY')
        ms_region = os.getenv('MICROSOFT_TRANSLATOR_REGION', 'global')
        if ms_api_key:
            self.providers['microsoft'] = MicrosoftTranslatorProvider(ms_api_key, ms_region)
            logger.info("Microsoft Translator provider initialized")
        
        if not self.providers:
            logger.warning("No translation providers initialized")
    
    def get_provider(self, provider_name: str = None) -> TranslationProvider:
        """Get a specific translation provider"""
        if provider_name and provider_name in self.providers:
            return self.providers[provider_name]
        
        # Return default provider (prefer DeepL, then Google, then Microsoft)
        if 'deepl' in self.providers:
            return self.providers['deepl']
        elif 'google' in self.providers:
            return self.providers['google']
        elif 'microsoft' in self.providers:
            return self.providers['microsoft']
        
        raise ValueError("No translation providers available")
    
    async def translate_text(self, text: str, target_language: str, 
                           source_language: str = 'auto', 
                           provider_name: str = None) -> Tuple[str, float, str]:
        """
        Translate text using specified or best available provider
        Returns: (translated_text, confidence_score, provider_used)
        """
        try:
            provider = self.get_provider(provider_name)
            translated_text, confidence_score = await provider.translate(text, target_language, source_language)
            
            return translated_text, confidence_score, provider.__class__.__name__
            
        except Exception as e:
            logger.error(f"Translation failed: {str(e)}")
            
            # Fallback to another provider if available
            if provider_name:
                try:
                    fallback_provider = self.get_provider()
                    translated_text, confidence_score = await fallback_provider.translate(text, target_language, source_language)
                    return translated_text, confidence_score, fallback_provider.__class__.__name__
                except:
                    pass
            
            # Return original text if all providers fail
            return text, 0.0, 'fallback'
    
    async def detect_language(self, text: str, provider_name: str = None) -> str:
        """Detect language of text"""
        try:
            provider = self.get_provider(provider_name)
            return await provider.detect_language(text)
        except Exception as e:
            logger.error(f"Language detection failed: {str(e)}")
            return 'en'  # Default to English
    
    def get_supported_languages(self, provider_name: str = None) -> List[str]:
        """Get supported languages from provider"""
        try:
            provider = self.get_provider(provider_name)
            return provider.get_supported_languages()
        except Exception as e:
            logger.error(f"Error getting supported languages: {str(e)}")
            return ['en']  # Default to English
    
    async def translate_batch(self, texts: List[str], target_language: str,
                            source_language: str = 'auto', 
                            provider_name: str = None) -> List[Tuple[str, float]]:
        """Translate multiple texts in batch"""
        results = []
        
        for text in texts:
            try:
                translated, confidence, _ = await self.translate_text(
                    text, target_language, source_language, provider_name
                )
                results.append((translated, confidence))
            except Exception as e:
                logger.error(f"Batch translation failed for text: {str(e)}")
                results.append((text, 0.0))
        
        return results
    
    async def translate_content_field(self, content_type: str, content_id: int,
                                   field_name: str, original_text: str,
                                   target_language: str, provider_name: str = None) -> Dict:
        """
        Translate a content field and store it
        """
        try:
            # Get translation
            translated_text, confidence_score, provider_used = await self.translate_text(
                original_text, target_language, 'auto', provider_name
            )
            
            # Store in database (this would be implemented in the main application)
            translation_data = {
                'content_type': content_type,
                'content_id': content_id,
                'field_name': field_name,
                'original_text': original_text,
                'translated_text': translated_text,
                'target_language': target_language,
                'confidence_score': confidence_score,
                'provider_used': provider_used,
                'translation_method': 'auto',
                'status': 'completed',
                'created_at': datetime.utcnow().isoformat()
            }
            
            logger.info(f"Translated {content_type} field '{field_name}' to {target_language} using {provider_used}")
            
            return translation_data
            
        except Exception as e:
            logger.error(f"Error translating content field: {str(e)}")
            return {
                'error': str(e),
                'status': 'failed'
            }

# Global translation service instance
translation_service = ProfessionalTranslationService()

# Utility functions for integration with the main application
async def translate_ui_text(text: str, target_language: str) -> str:
    """Translate UI text with caching"""
    # In production, this would check cache first
    translated, _, _ = await translation_service.translate_text(text, target_language)
    return translated

async def translate_course_content(course_id: int, target_language: str):
    """Translate all content for a course"""
    # This would be implemented to translate course titles, descriptions, lessons, etc.
    # For now, it's a placeholder
    logger.info(f"Translating course {course_id} to {target_language}")

# Example usage and testing
async def test_translation_providers():
    """Test all available translation providers"""
    test_text = "Hello, how are you today?"
    target_lang = 'es'
    
    for provider_name in translation_service.providers.keys():
        try:
            translated, confidence, provider = await translation_service.translate_text(
                test_text, target_lang, 'en', provider_name
            )
            print(f"{provider}: {test_text} -> {translated} (confidence: {confidence})")
        except Exception as e:
            print(f"{provider_name} failed: {str(e)}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_translation_providers())