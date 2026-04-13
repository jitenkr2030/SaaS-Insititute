"""
Translation Service - Professional Translation API Integration
Integrates with Google Translate, Microsoft Translator, and DeepL APIs
"""

import os
import json
import requests
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import hashlib
import time
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class TranslationProvider:
    """Translation provider configuration"""
    name: str
    api_key: str
    api_endpoint: str
    rate_limit: int  # requests per minute
    cost_per_character: float  # USD
    supported_languages: List[str]
    quality_score: float  # 0-1 scale

@dataclass
class TranslationRequest:
    """Translation request data"""
    text: str
    source_language: str
    target_language: str
    context: Optional[str] = None
    category: Optional[str] = None
    priority: str = 'normal'  # low, normal, high

@dataclass
class TranslationResponse:
    """Translation response data"""
    translated_text: str
    confidence: float
    provider: str
    cost: float
    processing_time: float
    alternatives: List[str]
    quality_score: float

class ProfessionalTranslationService:
    """Professional translation service with multiple providers"""
    
    def __init__(self):
        self.providers = self._initialize_providers()
        self.usage_cache = {}
        self.rate_limits = {}
        self.cache_dir = 'translation_cache'
        self._ensure_cache_dir()
        
    def _initialize_providers(self) -> Dict[str, TranslationProvider]:
        """Initialize translation providers"""
        providers = {}
        
        # Google Translate
        if os.getenv('GOOGLE_TRANSLATE_API_KEY'):
            providers['google'] = TranslationProvider(
                name='Google Translate',
                api_key=os.getenv('GOOGLE_TRANSLATE_API_KEY'),
                api_endpoint='https://translation.googleapis.com/language/translate/v2',
                rate_limit=1000,  # 1000 requests per minute
                cost_per_character=0.000020,  # $20 per 1M characters
                supported_languages=['es', 'fr', 'de', 'it', 'pt', 'ru', 'ja', 'ko', 'zh', 'ar', 'hi', 'th', 'vi'],
                quality_score=0.85
            )
        
        # Microsoft Translator
        if os.getenv('MICROSOFT_TRANSLATOR_KEY'):
            providers['microsoft'] = TranslationProvider(
                name='Microsoft Translator',
                api_key=os.getenv('MICROSOFT_TRANSLATOR_KEY'),
                api_endpoint='https://api.cognitive.microsofttranslator.com/translate',
                rate_limit=2000,  # 2000 requests per minute
                cost_per_character=0.000010,  # $10 per 1M characters
                supported_languages=['es', 'fr', 'de', 'it', 'pt', 'ru', 'ja', 'ko', 'zh', 'ar', 'hi', 'th', 'vi'],
                quality_score=0.88
            )
        
        # DeepL
        if os.getenv('DEEPL_API_KEY'):
            providers['deepl'] = TranslationProvider(
                name='DeepL',
                api_key=os.getenv('DEEPL_API_KEY'),
                api_endpoint='https://api-free.deepl.com/v2/translate',
                rate_limit=500,  # 500 requests per minute for free tier
                cost_per_character=0.000025,  # $25 per 1M characters
                supported_languages=['es', 'fr', 'de', 'it', 'pt', 'ru', 'ja', 'zh'],
                quality_score=0.92
            )
        
        return providers
    
    def _ensure_cache_dir(self):
        """Ensure cache directory exists"""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
    
    def _get_cache_key(self, text: str, source_lang: str, target_lang: str) -> str:
        """Generate cache key for translation"""
        content = f"{text}:{source_lang}:{target_lang}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def _get_cached_translation(self, cache_key: str) -> Optional[TranslationResponse]:
        """Get cached translation"""
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Check if cache is still valid (24 hours)
                    if datetime.fromisoformat(data['cached_at']) > datetime.now() - timedelta(hours=24):
                        return TranslationResponse(**data['response'])
            except Exception as e:
                logger.error(f"Error reading cache: {e}")
        return None
    
    def _cache_translation(self, cache_key: str, response: TranslationResponse):
        """Cache translation response"""
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.json")
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'cached_at': datetime.now().isoformat(),
                    'response': response.__dict__
                }, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Error caching translation: {e}")
    
    def _check_rate_limit(self, provider_name: str) -> bool:
        """Check if provider is within rate limits"""
        if provider_name not in self.rate_limits:
            self.rate_limits[provider_name] = []
        
        now = time.time()
        # Remove requests older than 1 minute
        self.rate_limits[provider_name] = [
            req_time for req_time in self.rate_limits[provider_name] 
            if now - req_time < 60
        ]
        
        provider = self.providers[provider_name]
        return len(self.rate_limits[provider_name]) < provider.rate_limit
    
    def _record_request(self, provider_name: str):
        """Record API request for rate limiting"""
        if provider_name not in self.rate_limits:
            self.rate_limits[provider_name] = []
        self.rate_limits[provider_name].append(time.time())
    
    def _translate_with_google(self, request: TranslationRequest, provider: TranslationProvider) -> TranslationResponse:
        """Translate using Google Translate API"""
        start_time = time.time()
        
        try:
            params = {
                'key': provider.api_key,
                'q': request.text,
                'source': request.source_language,
                'target': request.target_language,
                'format': 'text'
            }
            
            if request.context:
                params['model'] = 'nmt'  # Neural Machine Translation
            
            response = requests.post(provider.api_endpoint, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            translated_text = data['data']['translations'][0]['translatedText']
            
            # Calculate cost
            character_count = len(request.text)
            cost = character_count * provider.cost_per_character
            
            processing_time = time.time() - start_time
            
            return TranslationResponse(
                translated_text=translated_text,
                confidence=0.9,  # Google doesn't provide confidence scores
                provider=provider.name,
                cost=cost,
                processing_time=processing_time,
                alternatives=[],
                quality_score=provider.quality_score
            )
            
        except Exception as e:
            logger.error(f"Google Translate error: {e}")
            raise TranslationError(f"Google Translate API error: {str(e)}")
    
    def _translate_with_microsoft(self, request: TranslationRequest, provider: TranslationProvider) -> TranslationResponse:
        """Translate using Microsoft Translator API"""
        start_time = time.time()
        
        try:
            headers = {
                'Ocp-Apim-Subscription-Key': provider.api_key,
                'Ocp-Apim-Subscription-Region': 'global',
                'Content-Type': 'application/json'
            }
            
            params = {
                'api-version': '3.0',
                'from': request.source_language,
                'to': request.target_language
            }
            
            data = [{'text': request.text}]
            
            response = requests.post(
                provider.api_endpoint,
                headers=headers,
                params=params,
                json=data,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()[0]
            translated_text = result['translations'][0]['text']
            confidence = result['translations'][0].get('confidence', 0.9)
            
            # Calculate cost
            character_count = len(request.text)
            cost = character_count * provider.cost_per_character
            
            processing_time = time.time() - start_time
            
            return TranslationResponse(
                translated_text=translated_text,
                confidence=confidence,
                provider=provider.name,
                cost=cost,
                processing_time=processing_time,
                alternatives=[],
                quality_score=provider.quality_score
            )
            
        except Exception as e:
            logger.error(f"Microsoft Translator error: {e}")
            raise TranslationError(f"Microsoft Translator API error: {str(e)}")
    
    def _translate_with_deepl(self, request: TranslationRequest, provider: TranslationProvider) -> TranslationResponse:
        """Translate using DeepL API"""
        start_time = time.time()
        
        try:
            headers = {
                'Authorization': f'DeepL-Auth-Key {provider.api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'text': [request.text],
                'source_lang': request.source_language.upper(),
                'target_lang': request.target_language.upper()
            }
            
            if request.context:
                data['context'] = request.context
            
            response = requests.post(
                provider.api_endpoint,
                headers=headers,
                json=data,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            translated_text = result['translations'][0]['text']
            
            # Calculate cost
            character_count = len(request.text)
            cost = character_count * provider.cost_per_character
            
            processing_time = time.time() - start_time
            
            return TranslationResponse(
                translated_text=translated_text,
                confidence=0.95,  # DeepL typically has high quality
                provider=provider.name,
                cost=cost,
                processing_time=processing_time,
                alternatives=[],
                quality_score=provider.quality_score
            )
            
        except Exception as e:
            logger.error(f"DeepL error: {e}")
            raise TranslationError(f"DeepL API error: {str(e)}")
    
    def _get_best_provider(self, request: TranslationRequest) -> Optional[str]:
        """Get the best available provider for the request"""
        available_providers = []
        
        for provider_name, provider in self.providers.items():
            # Check if provider supports the language pair
            if (request.target_language in provider.supported_languages and 
                self._check_rate_limit(provider_name)):
                available_providers.append((provider_name, provider.quality_score))
        
        if not available_providers:
            return None
        
        # Sort by quality score and return the best
        available_providers.sort(key=lambda x: x[1], reverse=True)
        return available_providers[0][0]
    
    def translate(self, request: TranslationRequest) -> TranslationResponse:
        """Translate text using the best available provider"""
        # Check cache first
        cache_key = self._get_cache_key(request.text, request.source_language, request.target_language)
        cached_result = self._get_cached_translation(cache_key)
        if cached_result:
            logger.info(f"Using cached translation for {cache_key}")
            return cached_result
        
        # Get best provider
        provider_name = self._get_best_provider(request)
        if not provider_name:
            raise TranslationError("No available translation providers for this language pair")
        
        provider = self.providers[provider_name]
        self._record_request(provider_name)
        
        # Translate with selected provider
        if provider_name == 'google':
            result = self._translate_with_google(request, provider)
        elif provider_name == 'microsoft':
            result = self._translate_with_microsoft(request, provider)
        elif provider_name == 'deepl':
            result = self._translate_with_deepl(request, provider)
        else:
            raise TranslationError(f"Unknown provider: {provider_name}")
        
        # Cache the result
        self._cache_translation(cache_key, result)
        
        # Log usage
        self._log_usage(request, result)
        
        return result
    
    def _log_usage(self, request: TranslationRequest, response: TranslationResponse):
        """Log translation usage for billing and analytics"""
        usage_data = {
            'timestamp': datetime.now().isoformat(),
            'source_language': request.source_language,
            'target_language': request.target_language,
            'character_count': len(request.text),
            'provider': response.provider,
            'cost': response.cost,
            'processing_time': response.processing_time,
            'quality_score': response.quality_score
        }
        
        logger.info(f"Translation usage: {usage_data}")
        
        # In production, store this in database for billing
        # db.collection('translation_usage').insert_one(usage_data)
    
    def get_supported_languages(self) -> Dict[str, List[str]]:
        """Get all supported languages by provider"""
        return {
            name: provider.supported_languages 
            for name, provider in self.providers.items()
        }
    
    def get_usage_stats(self, days: int = 30) -> Dict:
        """Get usage statistics for the past N days"""
        # In production, query database
        return {
            'total_translations': 0,
            'total_characters': 0,
            'total_cost': 0.0,
            'average_quality': 0.0,
            'provider_usage': {}
        }
    
    def batch_translate(self, requests: List[TranslationRequest]) -> List[TranslationResponse]:
        """Translate multiple texts in batch"""
        results = []
        for request in requests:
            try:
                result = self.translate(request)
                results.append(result)
            except TranslationError as e:
                logger.error(f"Batch translation error: {e}")
                # Add error response
                results.append(TranslationResponse(
                    translated_text="",
                    confidence=0.0,
                    provider="error",
                    cost=0.0,
                    processing_time=0.0,
                    alternatives=[],
                    quality_score=0.0
                ))
        return results

class TranslationError(Exception):
    """Translation service error"""
    pass

# Singleton instance
translation_service = ProfessionalTranslationService()