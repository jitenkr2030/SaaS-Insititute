from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import login_required, current_user
from services.translation_service import TranslationService, ContentTranslationService
from models.language import Language, Translation, UserLanguagePreference, ContentTranslation
from extensions import db
from forms import LanguageForm, TranslationForm, ContentTranslationForm
from datetime import datetime

language = Blueprint('language', __name__, url_prefix='/language')

@language.route('/set/<language_code>')
def set_language(language_code):
    """Set the current language"""
    user_id = current_user.id if current_user.is_authenticated else None
    
    success = TranslationService.set_language(language_code, user_id)
    
    if success:
        flash('Language updated successfully!', 'success')
    else:
        flash('Invalid language selected.', 'danger')
    
    # Redirect back to previous page or home
    next_page = request.args.get('next') or request.referrer or url_for('auth.dashboard')
    return redirect(next_page)

@language.route('/switch', methods=['POST'])
def switch_language():
    """Switch language via AJAX"""
    language_code = request.form.get('language_code')
    user_id = current_user.id if current_user.is_authenticated else None
    
    success = TranslationService.set_language(language_code, user_id)
    
    if success:
        # Get current language info
        current_lang = TranslationService.get_current_language()
        return jsonify({
            'success': True,
            'language': current_lang.to_dict(),
            'message': 'Language updated successfully!'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Invalid language selected.'
        }), 400

@language.route('/manage')
@login_required
def manage_languages():
    """Manage languages (admin only)"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    languages = Language.query.order_by(Language.sort_order, Language.name).all()
    
    return render_template('language/manage.html', languages=languages)

@language.route('/create', methods=['GET', 'POST'])
@login_required
def create_language():
    """Create a new language (admin only)"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    form = LanguageForm()
    
    if form.validate_on_submit():
        try:
            language = TranslationService.create_language(
                code=form.code.data,
                name=form.name.data,
                native_name=form.native_name.data,
                is_rtl=form.is_rtl.data,
                flag_icon=form.flag_icon.data,
                sort_order=form.sort_order.data
            )
            
            flash(f'Language {language.name} created successfully!', 'success')
            return redirect(url_for('language.manage_languages'))
            
        except Exception as e:
            flash(f'Error creating language: {str(e)}', 'danger')
    
    return render_template('language/create.html', form=form)

@language.route('/edit/<int:language_id>', methods=['GET', 'POST'])
@login_required
def edit_language(language_id):
    """Edit a language (admin only)"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    language = Language.query.get_or_404(language_id)
    form = LanguageForm(obj=language)
    
    if form.validate_on_submit():
        try:
            language.name = form.name.data
            language.native_name = form.native_name.data
            language.is_active = form.is_active.data
            language.is_default = form.is_default.data
            language.is_rtl = form.is_rtl.data
            language.flag_icon = form.flag_icon.data
            language.sort_order = form.sort_order.data
            language.updated_at = datetime.utcnow()
            
            # Handle default language change
            if form.is_default.data:
                Language.query.filter(Language.id != language_id).update({'is_default': False})
            
            db.session.commit()
            
            flash('Language updated successfully!', 'success')
            return redirect(url_for('language.manage_languages'))
            
        except Exception as e:
            flash(f'Error updating language: {str(e)}', 'danger')
    
    return render_template('language/edit.html', language=language, form=form)

@language.route('/delete/<int:language_id>', methods=['POST'])
@login_required
def delete_language(language_id):
    """Delete a language (admin only)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    
    language = Language.query.get_or_404(language_id)
    
    # Don't allow deletion if it's the only language or default language
    if language.is_default:
        return jsonify({'error': 'Cannot delete default language'}), 400
    
    if Language.query.count() <= 1:
        return jsonify({'error': 'Cannot delete the only available language'}), 400
    
    try:
        db.session.delete(language)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@language.route('/translations/<language_code>')
@login_required
def manage_translations(language_code):
    """Manage translations for a language"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    language = Language.query.filter_by(code=language_code).first_or_404()
    
    # Get translations with pagination
    page = request.args.get('page', 1, type=int)
    context = request.args.get('context', '')
    
    query = Translation.query.filter_by(language_id=language.id)
    
    if context:
        query = query.filter_by(context=context)
    
    translations = query.order_by(Translation.key).paginate(
        page=page, per_page=50, error_out=False
    )
    
    # Get available contexts
    contexts = db.session.query(Translation.context).filter_by(
        language_id=language.id
    ).distinct().all()
    
    return render_template('language/translations.html',
                         language=language,
                         translations=translations,
                         contexts=[c[0] for c in contexts if c[0]],
                         selected_context=context)

@language.route('/translation/add/<language_code>', methods=['GET', 'POST'])
@login_required
def add_translation(language_code):
    """Add a new translation"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    language = Language.query.filter_by(code=language_code).first_or_404()
    form = TranslationForm()
    
    # Populate context choices
    form.context.choices = TranslationService._get_available_contexts()
    
    if form.validate_on_submit():
        try:
            translation = TranslationService.add_translation(
                language_code=language_code,
                key=form.key.data,
                value=form.value.data,
                context=form.context.data,
                plural_form=form.plural_form.data,
                created_by=current_user.id
            )
            
            flash('Translation added successfully!', 'success')
            return redirect(url_for('language.manage_translations', language_code=language_code))
            
        except Exception as e:
            flash(f'Error adding translation: {str(e)}', 'danger')
    
    return render_template('language/add_translation.html', language=language, form=form)

@language.route('/translation/edit/<int:translation_id>', methods=['GET', 'POST'])
@login_required
def edit_translation(translation_id):
    """Edit a translation"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    translation = Translation.query.get_or_404(translation_id)
    language = translation.language
    form = TranslationForm(obj=translation)
    
    # Populate context choices
    form.context.choices = TranslationService._get_available_contexts()
    
    if form.validate_on_submit():
        try:
            translation.value = form.value.data
            translation.context = form.context.data
            translation.plural_form = form.plural_form.data
            translation.is_active = form.is_active.data
            translation.is_verified = form.is_verified.data
            translation.notes = form.notes.data
            translation.updated_by = current_user.id
            translation.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Clear cache
            TranslationService.clear_cache()
            
            flash('Translation updated successfully!', 'success')
            return redirect(url_for('language.manage_translations', language_code=language.code))
            
        except Exception as e:
            flash(f'Error updating translation: {str(e)}', 'danger')
    
    return render_template('language/edit_translation.html', 
                         translation=translation, language=language, form=form)

@language.route('/translation/import/<language_code>', methods=['GET', 'POST'])
@login_required
def import_translations(language_code):
    """Import translations from JSON"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    language = Language.query.filter_by(code=language_code).first_or_404()
    
    if request.method == 'POST':
        try:
            # Handle file upload or JSON text
            if 'file' in request.files and request.files['file'].filename:
                import_data = json.loads(request.files['file'].read().decode('utf-8'))
            else:
                import_data = json.loads(request.form.get('json_data', '{}'))
            
            TranslationService.import_translations(language_code, import_data, current_user.id)
            
            flash('Translations imported successfully!', 'success')
            return redirect(url_for('language.manage_translations', language_code=language_code))
            
        except Exception as e:
            flash(f'Error importing translations: {str(e)}', 'danger')
    
    return render_template('language/import.html', language=language)

@language.route('/translation/export/<language_code>')
@login_required
def export_translations(language_code):
    """Export translations to JSON"""
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    language = Language.query.filter_by(code=language_code).first_or_404()
    
    try:
        translations = TranslationService.export_translations(language_code)
        
        return jsonify({
            'language': language.to_dict(),
            'translations': translations,
            'exported_at': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        flash(f'Error exporting translations: {str(e)}', 'danger')
        return redirect(url_for('language.manage_translations', language_code=language_code))

@language.route('/content')
@login_required
def manage_content_translations():
    """Manage content translations"""
    content_type = request.args.get('content_type', 'course')
    language_code = request.args.get('language_code')
    
    # Get content translations
    query = ContentTranslation.query
    
    if content_type:
        query = query.filter_by(content_type=content_type)
    
    if language_code:
        language = Language.query.filter_by(code=language_code).first()
        if language:
            query = query.filter_by(language_id=language.id)
    
    translations = query.order_by(ContentTranslation.created_at.desc()).limit(100).all()
    
    # Get available languages and content types
    languages = Language.query.filter_by(is_active=True).all()
    content_types = db.session.query(ContentTranslation.content_type).distinct().all()
    
    return render_template('language/content_translations.html',
                         translations=translations,
                         languages=languages,
                         content_types=[ct[0] for ct in content_types],
                         selected_content_type=content_type,
                         selected_language_code=language_code)

@language.route('/content/translate', methods=['GET', 'POST'])
@login_required
def translate_content():
    """Translate content field"""
    if current_user.role not in ['admin', 'instructor']:
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    form = ContentTranslationForm()
    
    # Populate language choices
    form.language_id.choices = [(l.id, l.name) for l in Language.query.filter_by(is_active=True).all()]
    
    if form.validate_on_submit():
        try:
            language = Language.query.get(form.language_id.data)
            
            translation = ContentTranslationService.translate_content_field(
                content_type=form.content_type.data,
                content_id=form.content_id.data,
                field_name=form.field_name.data,
                original_text=form.original_text.data,
                target_language_code=language.code,
                method=form.translation_method.data
            )
            
            flash('Content translation created successfully!', 'success')
            return redirect(url_for('language.manage_content_translations'))
            
        except Exception as e:
            flash(f'Error creating translation: {str(e)}', 'danger')
    
    return render_template('language/translate_content.html', form=form)

@language.route('/api/translate-key')
def translate_key():
    """API endpoint to translate a key"""
    key = request.args.get('key')
    language_code = request.args.get('language_code')
    
    if not key:
        return jsonify({'error': 'Key is required'}), 400
    
    try:
        # Handle parameters for formatting
        kwargs = {}
        for param in request.args:
            if param not in ['key', 'language_code']:
                try:
                    # Try to convert to int for count parameter
                    if param == 'count':
                        kwargs[param] = int(request.args[param])
                    else:
                        kwargs[param] = request.args[param]
                except ValueError:
                    kwargs[param] = request.args[param]
        
        translated = TranslationService.translate(key, language_code, **kwargs)
        
        return jsonify({
            'key': key,
            'translated': translated,
            'language_code': language_code or TranslationService.get_current_language().code
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500