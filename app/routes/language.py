"""
Language Routes - Multi-language support with professional translation
"""

from flask import Blueprint, render_template, request, jsonify, current_app, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
import json
import csv
from datetime import datetime
import tempfile
from app.services.translation_service import translation_service, TranslationRequest, TranslationError
from app.models.language import Language, Translation, TranslationContribution
from app import db

language_bp = Blueprint('language', __name__, url_prefix='/language')

@language_bp.route('/')
@login_required
def language_settings():
    """Main language settings page"""
    # Get all available languages
    languages = Language.query.all()
    
    # Get current language preference
    current_language = current_user.language_preference if current_user.language_preference else 'en'
    
    # Get recent contributions
    recent_contributions = TranslationContribution.query.filter_by(
        user_id=current_user.id
    ).order_by(TranslationContribution.created_at.desc()).limit(5).all()
    
    # Get user contribution stats
    total_contributions = TranslationContribution.query.filter_by(user_id=current_user.id).count()
    approved_contributions = TranslationContribution.query.filter_by(
        user_id=current_user.id, 
        status='approved'
    ).count()
    pending_contributions = TranslationContribution.query.filter_by(
        user_id=current_user.id, 
        status='pending'
    ).count()
    
    return render_template('language/language.html',
                         languages=languages,
                         current_language=current_language,
                         recent_contributions=recent_contributions,
                         user_contributions={
                             'total': total_contributions,
                             'approved': approved_contributions,
                             'pending': pending_contributions,
                             'rank': 1  # TODO: Calculate actual rank
                         })

@language_bp.route('/set/<int:language_id>', methods=['POST'])
@login_required
def set_language(language_id):
    """Set user language preference"""
    try:
        language = Language.query.get_or_404(language_id)
        current_user.language_preference = language.code
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Language changed to {language.name}',
            'language_code': language.code
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

@language_bp.route('/auto-translate', methods=['POST'])
@login_required
def auto_translate():
    """Auto-translate using professional translation service"""
    try:
        data = request.get_json()
        language_id = data['language_id']
        text = data['text']
        
        language = Language.query.get_or_404(language_id)
        
        # Create translation request
        translation_request = TranslationRequest(
            text=text,
            source_language='en',  # Assuming source is English
            target_language=language.code,
            category='auto-translated',
            priority='normal'
        )
        
        # Translate using professional service
        result = translation_service.translate(translation_request)
        
        return jsonify({
            'success': True,
            'translation': result.translated_text,
            'provider': result.provider,
            'confidence': result.confidence,
            'quality_score': result.quality_score
        })
        
    except TranslationError as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Unexpected error: {str(e)}'
        }), 500