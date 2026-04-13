from datetime import datetime
from typing import Dict, List, Optional, Any
from flask import session, request
from models.language import Language, Translation, UserLanguagePreference, ContentTranslation
from models.user import User
from extensions import db
import json
import re

class TranslationService:
    """Service for managing multi-language support"""
    
    # Cache for translations
    _translation_cache = {}
    _default_language = None
    
    @staticmethod
    def get_default_language() -> Language:
        """Get the default language"""
        if TranslationService._default_language is None:
            TranslationService._default_language = Language.query.filter_by(
                is_default=True
            ).first()
            
            if not TranslationService._default_language:
                # Fallback to English if no default is set
                TranslationService._default_language = Language.query.filter_by(
                    code='en'
                ).first()
        
        return TranslationService._default_language
    
    @staticmethod
    def get_current_language() -> Language:
        """Get the current user's language preference"""
        # Try to get from session first
        if 'language_code' in session:
            language = Language.query.filter_by(
                code=session['language_code'],
                is_active=True
            ).first()
            if language:
                return language
        
        # Try to get from user preferences if logged in
        if hasattr(request, 'current_user') and request.current_user.is_authenticated:
            preference = UserLanguagePreference.query.filter_by(
                user_id=request.current_user.id,
                is_primary=True
            ).first()
            
            if preference:
                session['language_code'] = preference.language.code
                return preference.language
        
        # Try to detect from browser
        browser_language = TranslationService._detect_browser_language()
        if browser_language:
            session['language_code'] = browser_language.code
            return browser_language
        
        # Fallback to default language
        default_lang = TranslationService.get_default_language()
        session['language_code'] = default_lang.code
        return default_lang
    
    @staticmethod
    def set_language(language_code: str, user_id: int = None) -> bool:
        """Set the current language"""
        language = Language.query.filter_by(
            code=language_code,
            is_active=True
        ).first()
        
        if not language:
            return False
        
        # Set in session
        session['language_code'] = language_code
        
        # Update user preference if logged in
        if user_id:
            # Remove existing primary preference
            UserLanguagePreference.query.filter_by(
                user_id=user_id,
                is_primary=True
            ).update({'is_primary': False})
            
            # Add or update preference
            preference = UserLanguagePreference.query.filter_by(
                user_id=user_id,
                language_id=language.id
            ).first()
            
            if not preference:
                preference = UserLanguagePreference(
                    user_id=user_id,
                    language_id=language.id,
                    is_primary=True
                )
                db.session.add(preference)
            else:
                preference.is_primary = True
                preference.updated_at = datetime.utcnow()
            
            db.session.commit()
        
        return True
    
    @staticmethod
    def translate(key: str, language_code: str = None, **kwargs) -> str:
        """Translate a key to the specified language"""
        if not language_code:
            language = TranslationService.get_current_language()
            language_code = language.code
        
        # Check cache first
        cache_key = f"{language_code}:{key}"
        if cache_key in TranslationService._translation_cache:
            return TranslationService._translation_cache[cache_key]
        
        # Get translation from database
        translation = Translation.query.filter_by(
            language_code=language_code,
            key=key,
            is_active=True
        ).first()
        
        if translation:
            # Handle pluralization
            if 'count' in kwargs:
                plural_form = TranslationService._get_plural_form(kwargs['count'], language_code)
                plural_translation = Translation.query.filter_by(
                    language_code=language_code,
                    key=key,
                    plural_form=plural_form,
                    is_active=True
                ).first()
                
                if plural_translation:
                    translation = plural_translation
            
            # Format with kwargs
            try:
                result = translation.value.format(**kwargs)
            except (KeyError, ValueError):
                result = translation.value
            
            # Cache result
            TranslationService._translation_cache[cache_key] = result
            return result
        
        # Fallback to default language
        default_lang = TranslationService.get_default_language()
        if language_code != default_lang.code:
            return TranslationService.translate(key, default_lang.code, **kwargs)
        
        # Return key if no translation found
        return key
    
    @staticmethod
    def translate_content(content_type: str, content_id: int, field_name: str,
                         language_code: str = None) -> Optional[str]:
        """Translate content fields"""
        if not language_code:
            language = TranslationService.get_current_language()
            language_code = language.code
        
        # Get content translation
        translation = ContentTranslation.query.filter_by(
            content_type=content_type,
            content_id=content_id,
            field_name=field_name,
            language_id=Language.query.filter_by(code=language_code).first().id
        ).filter(
            ContentTranslation.status.in_(['completed', 'reviewed'])
        ).first()
        
        if translation:
            return translation.translated_text
        
        return None
    
    @staticmethod
    def get_available_languages() -> List[Dict]:
        """Get all available languages"""
        languages = Language.query.filter_by(is_active=True).order_by(
            Language.sort_order,
            Language.name
        ).all()
        
        return [lang.to_dict() for lang in languages]
    
    @staticmethod
    def create_language(code: str, name: str, native_name: str, **kwargs) -> Language:
        """Create a new language"""
        language = Language(
            code=code,
            name=name,
            native_name=native_name,
            is_rtl=kwargs.get('is_rtl', False),
            flag_icon=kwargs.get('flag_icon'),
            sort_order=kwargs.get('sort_order', 0)
        )
        
        db.session.add(language)
        db.session.commit()
        
        return language
    
    @staticmethod
    def add_translation(language_code: str, key: str, value: str, **kwargs) -> Translation:
        """Add or update a translation"""
        language = Language.query.filter_by(code=language_code).first()
        if not language:
            raise ValueError(f"Language {language_code} not found")
        
        # Check if translation exists
        translation = Translation.query.filter_by(
            language_id=language.id,
            key=key,
            plural_form=kwargs.get('plural_form', 0)
        ).first()
        
        if translation:
            translation.value = value
            translation.updated_at = datetime.utcnow()
            translation.updated_by = kwargs.get('updated_by')
        else:
            translation = Translation(
                language_id=language.id,
                key=key,
                value=value,
                context=kwargs.get('context'),
                plural_form=kwargs.get('plural_form', 0),
                created_by=kwargs.get('created_by')
            )
            db.session.add(translation)
        
        db.session.commit()
        
        # Clear cache for this key
        cache_keys_to_remove = [k for k in TranslationService._translation_cache.keys() 
                               if k.endswith(f":{key}")]
        for cache_key in cache_keys_to_remove:
            del TranslationService._translation_cache[cache_key]
        
        return translation
    
    @staticmethod
    def get_translations_by_context(language_code: str, context: str) -> Dict[str, str]:
        """Get all translations for a context in a language"""
        language = Language.query.filter_by(code=language_code).first()
        if not language:
            return {}
        
        translations = Translation.query.filter_by(
            language_id=language.id,
            context=context,
            is_active=True
        ).all()
        
        return {t.key: t.value for t in translations}
    
    @staticmethod
    def export_translations(language_code: str) -> Dict:
        """Export all translations for a language"""
        language = Language.query.filter_by(code=language_code).first()
        if not language:
            return {}
        
        translations = Translation.query.filter_by(
            language_id=language.id,
            is_active=True
        ).all()
        
        result = {}
        for translation in translations:
            if translation.key not in result:
                result[translation.key] = {}
            
            if translation.plural_form == 0:
                result[translation.key]['singular'] = translation.value
            else:
                result[translation.key]['plural_' + str(translation.plural_form)] = translation.value
        
        return result
    
    @staticmethod
    def import_translations(language_code: str, translations: Dict, user_id: int = None):
        """Import translations for a language"""
        language = Language.query.filter_by(code=language_code).first()
        if not language:
            raise ValueError(f"Language {language_code} not found")
        
        for key, value in translations.items():
            if isinstance(value, dict):
                # Handle plural forms
                for plural_form, text in value.items():
                    if plural_form == 'singular':
                        plural_form_num = 0
                    elif plural_form.startswith('plural_'):
                        plural_form_num = int(plural_form.split('_')[1])
                    else:
                        continue
                    
                    TranslationService.add_translation(
                        language_code, key, text,
                        plural_form=plural_form_num,
                        created_by=user_id
                    )
            else:
                # Simple translation
                TranslationService.add_translation(
                    language_code, key, value,
                    created_by=user_id
                )
    
    @staticmethod
    def _detect_browser_language() -> Optional[Language]:
        """Detect language from browser headers"""
        if hasattr(request, 'accept_languages'):
            browser_languages = request.accept_languages.best_match(
                [lang.code for lang in Language.query.filter_by(is_active=True).all()]
            )
            
            if browser_languages:
                return Language.query.filter_by(code=browser_languages).first()
        
        return None
    
    @staticmethod
    def _get_plural_form(count: int, language_code: str) -> int:
        """Get plural form for a count in a language"""
        # Simplified pluralization rules
        # In production, you'd use a proper library like babel
        
        if language_code in ['en', 'de', 'nl', 'sv', 'no', 'da', 'es', 'pt', 'it', 'fr']:
            # Languages with 2 forms: singular (1) and plural (0, 2+)
            return 0 if count == 1 else 1
        
        elif language_code in ['ru', 'uk', 'cs', 'sk', 'pl']:
            # Languages with 3 forms: singular (1), plural (2-4), plural (0, 5+)
            if count == 1:
                return 0
            elif 2 <= count <= 4:
                return 1
            else:
                return 2
        
        elif language_code in ['ja', 'ko', 'zh', 'th', 'vi']:
            # Languages with no pluralization
            return 0
        
        else:
            # Default to English rules
            return 0 if count == 1 else 1
    
    @staticmethod
    def clear_cache():
        """Clear translation cache"""
        TranslationService._translation_cache.clear()
    
    @staticmethod
    def warm_cache(language_code: str = None):
        """Warm up translation cache"""
        query = Translation.query.filter_by(is_active=True)
        
        if language_code:
            language = Language.query.filter_by(code=language_code).first()
            if language:
                query = query.filter_by(language_id=language.id)
        
        translations = query.all()
        
        for translation in translations:
            language = Language.query.get(translation.language_id)
            cache_key = f"{language.code}:{translation.key}"
            TranslationService._translation_cache[cache_key] = translation.value

class ContentTranslationService:
    """Service for translating content"""
    
    @staticmethod
    def translate_content_field(content_type: str, content_id: int, 
                               field_name: str, original_text: str,
                               target_language_code: str, method: str = 'manual') -> ContentTranslation:
        """Create a content translation"""
        target_language = Language.query.filter_by(code=target_language_code).first()
        if not target_language:
            raise ValueError(f"Target language {target_language_code} not found")
        
        # Check if translation already exists
        existing = ContentTranslation.query.filter_by(
            language_id=target_language.id,
            content_type=content_type,
            content_id=content_id,
            field_name=field_name
        ).first()
        
        if existing:
            return existing
        
        # Auto-translate if method is auto
        translated_text = original_text
        confidence_score = None
        
        if method == 'auto':
            # In production, integrate with translation API (Google Translate, DeepL, etc.)
            translated_text, confidence_score = ContentTranslationService._auto_translate(
                original_text, target_language_code
            )
        
        translation = ContentTranslation(
            language_id=target_language.id,
            content_type=content_type,
            content_id=content_id,
            field_name=field_name,
            original_text=original_text,
            translated_text=translated_text,
            translation_method=method,
            confidence_score=confidence_score,
            status='completed' if method == 'manual' else 'pending'
        )
        
        db.session.add(translation)
        db.session.commit()
        
        return translation
    
    @staticmethod
    def get_translated_content(content_type: str, content_id: int, 
                              language_code: str = None) -> Dict[str, str]:
        """Get all translated fields for content"""
        if not language_code:
            language = TranslationService.get_current_language()
            language_code = language.code
        
        language = Language.query.filter_by(code=language_code).first()
        if not language:
            return {}
        
        translations = ContentTranslation.query.filter_by(
            content_type=content_type,
            content_id=content_id,
            language_id=language.id
        ).filter(
            ContentTranslation.status.in_(['completed', 'reviewed'])
        ).all()
        
        return {t.field_name: t.translated_text for t in translations}
    
    @staticmethod
    def _auto_translate(text: str, target_language: str) -> tuple:
        """Auto-translate text (placeholder)"""
        # In production, integrate with translation API
        # For now, return placeholder
        return f"[Auto-translated to {target_language}]: {text}", 0.8

# Template helper function
def _(key: str, **kwargs) -> str:
    """Translation helper for templates"""
    return TranslationService.translate(key, **kwargs)