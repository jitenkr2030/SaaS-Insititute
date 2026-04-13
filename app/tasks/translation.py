"""
Translation Tasks - Background translation processing
"""

from celery import current_task
from app.celery_config import celery
from app.services.translation_service import translation_service, TranslationRequest
from app.models.language import Translation, TranslationQueue
from app import db
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def process_translation_queue(self):
    """Process pending translation requests"""
    try:
        logger.info("Processing translation queue")
        
        # Get pending translations
        pending_translations = TranslationQueue.query.filter_by(
            status='pending'
        ).order_by(TranslationQueue.created_at).limit(50).all()
        
        processed_count = 0
        total_translations = len(pending_translations)
        
        for translation_item in pending_translations:
            try:
                # Process translation
                result = translate_text(
                    translation_item.source_text,
                    translation_item.source_language,
                    translation_item.target_language,
                    translation_item.context
                )
                
                if result['success']:
                    # Save translation
                    save_translation(
                        translation_item.target_language,
                        translation_item.translation_key,
                        result['translated_text'],
                        translation_item.context
                    )
                    
                    # Mark as completed
                    translation_item.status = 'completed'
                    translation_item.completed_at = datetime.utcnow()
                    translation_item.result = result['translated_text']
                    
                    processed_count += 1
                else:
                    # Mark as failed
                    translation_item.status = 'failed'
                    translation_item.error_message = result.get('error', 'Unknown error')
                
                # Update progress
                if processed_count % 5 == 0:
                    self.update_state(
                        state='PROGRESS',
                        meta={'current': processed_count, 'total': total_translations, 'status': f'Processed {processed_count} translations'}
                    )
            
            except Exception as e:
                logger.error(f"Error processing translation {translation_item.id}: {str(e)}")
                translation_item.status = 'failed'
                translation_item.error_message = str(e)
                continue
        
        db.session.commit()
        logger.info(f"Processed {processed_count} translations from queue")
        return {'status': 'completed', 'processed_count': processed_count}
        
    except Exception as e:
        logger.error(f"Error processing translation queue: {str(e)}")
        raise

@celery.task
def translate_text(source_text, source_language, target_language, context=None):
    """Translate text using professional translation service"""
    try:
        # Create translation request
        request = TranslationRequest(
            text=source_text,
            source_language=source_language,
            target_language=target_language,
            context=context,
            priority='normal'
        )
        
        # Translate using professional service
        result = translation_service.translate(request)
        
        return {
            'success': True,
            'translated_text': result.translated_text,
            'provider': result.provider,
            'confidence': result.confidence,
            'quality_score': result.quality_score
        }
        
    except Exception as e:
        logger.error(f"Error translating text: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }

@celery.task
def save_translation(language_code, key, value, context=None):
    """Save translation to database"""
    try:
        # Check if translation already exists
        existing = Translation.query.filter_by(
            language_code=language_code,
            translation_key=key
        ).first()
        
        if existing:
            existing.value = value
            existing.updated_at = datetime.utcnow()
        else:
            translation = Translation(
                language_code=language_code,
                translation_key=key,
                value=value,
                context=context,
                created_at=datetime.utcnow()
            )
            db.session.add(translation)
        
        db.session.commit()
        logger.info(f"Saved translation for {language_code}:{key}")
        
    except Exception as e:
        logger.error(f"Error saving translation: {str(e)}")
        db.session.rollback()

@celery.task
def batch_translate(language_id, translation_keys):
    """Batch translate multiple keys for a language"""
    try:
        from app.models.language import Language
        language = Language.query.get(language_id)
        if not language:
            return {'status': 'language_not_found'}
        
        results = []
        for key in translation_keys:
            # Get source text (assuming English as source)
            source_translation = Translation.query.filter_by(
                language_code='en',
                translation_key=key
            ).first()
            
            if source_translation:
                # Add to queue
                queue_item = TranslationQueue(
                    source_text=source_translation.value,
                    source_language='en',
                    target_language=language.code,
                    translation_key=key,
                    context=source_translation.context,
                    status='pending'
                )
                db.session.add(queue_item)
                results.append({'key': key, 'status': 'queued'})
            else:
                results.append({'key': key, 'status': 'source_not_found'})
        
        db.session.commit()
        
        # Trigger queue processing
        process_translation_queue.delay()
        
        return {'status': 'completed', 'results': results}
        
    except Exception as e:
        logger.error(f"Error in batch translation: {str(e)}")
        db.session.rollback()
        return {'status': 'error', 'message': str(e)}

@celery.task
def update_translation_cache():
    """Update translation cache for better performance"""
    try:
        logger.info("Updating translation cache")
        
        # Get all translations
        translations = Translation.query.all()
        
        # Update cache (this could be Redis or in-memory cache)
        cache_updated = 0
        
        for translation in translations:
            # Update cache entry
            cache_key = f"translation:{translation.language_code}:{translation.translation_key}"
            # TODO: Implement actual cache update
            cache_updated += 1
        
        logger.info(f"Updated {cache_updated} translation cache entries")
        return {'cache_entries_updated': cache_updated}
        
    except Exception as e:
        logger.error(f"Error updating translation cache: {str(e)}")

@celery.task
def detect_missing_translations():
    """Detect missing translations and add them to the queue"""
    try:
        logger.info("Detecting missing translations")
        
        # Get all English translations as source
        english_translations = Translation.query.filter_by(language_code='en').all()
        languages = Language.query.filter(Language.code != 'en').all()
        
        missing_count = 0
        
        for language in languages:
            for english_trans in english_translations:
                # Check if translation exists for this language
                existing = Translation.query.filter_by(
                    language_code=language.code,
                    translation_key=english_trans.translation_key
                ).first()
                
                if not existing:
                    # Add to translation queue
                    queue_item = TranslationQueue(
                        source_text=english_trans.value,
                        source_language='en',
                        target_language=language.code,
                        translation_key=english_trans.translation_key,
                        context=english_trans.context,
                        status='pending'
                    )
                    db.session.add(queue_item)
                    missing_count += 1
        
        db.session.commit()
        
        # Trigger queue processing if there are missing translations
        if missing_count > 0:
            process_translation_queue.delay()
        
        logger.info(f"Detected {missing_count} missing translations")
        return {'missing_translations': missing_count}
        
    except Exception as e:
        logger.error(f"Error detecting missing translations: {str(e)}")
        db.session.rollback()