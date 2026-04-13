from datetime import datetime
from extensions import db

class Language(db.Model):
    __tablename__ = 'languages'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)  # e.g., 'en', 'es', 'fr'
    name = db.Column(db.String(100), nullable=False)  # e.g., 'English', 'Español', 'Français'
    native_name = db.Column(db.String(100), nullable=False)  # e.g., 'English', 'Español', 'Français'
    
    # Language settings
    is_active = db.Column(db.Boolean, default=True)
    is_default = db.Column(db.Boolean, default=False)
    is_rtl = db.Column(db.Boolean, default=False)  # Right-to-left
    
    # Display settings
    flag_icon = db.Column(db.String(50))  # Flag icon class or emoji
    sort_order = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    translations = db.relationship('Translation', backref='language', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'native_name': self.native_name,
            'is_active': self.is_active,
            'is_default': self.is_default,
            'is_rtl': self.is_rtl,
            'flag_icon': self.flag_icon,
            'sort_order': self.sort_order,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'translation_count': len(self.translations)
        }

class Translation(db.Model):
    __tablename__ = 'translations'
    
    id = db.Column(db.Integer, primary_key=True)
    language_id = db.Column(db.Integer, db.ForeignKey('languages.id'), nullable=False)
    
    # Translation key and value
    key = db.Column(db.String(200), nullable=False)  # Translation key
    value = db.Column(db.Text, nullable=False)  # Translated text
    
    # Context
    context = db.Column(db.String(100))  # e.g., 'navbar', 'buttons', 'errors'
    plural_form = db.Column(db.Integer, default=0)  # For pluralization
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)  # Verified by translator
    
    # Metadata
    notes = db.Column(db.Text)  # Translator notes
    created_by = db.Column(db.Integer)  # User who created translation
    updated_by = db.Column(db.Integer)  # User who last updated
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint
    __table_args__ = (db.UniqueConstraint('language_id', 'key', 'plural_form'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'language_id': self.language_id,
            'key': self.key,
            'value': self.value,
            'context': self.context,
            'plural_form': self.plural_form,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'notes': self.notes,
            'created_by': self.created_by,
            'updated_by': self.updated_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class UserLanguagePreference(db.Model):
    __tablename__ = 'user_language_preferences'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    language_id = db.Column(db.Integer, db.ForeignKey('languages.id'), nullable=False)
    
    # Preferences
    is_primary = db.Column(db.Boolean, default=True)  # Primary display language
    is_content_translation = db.Column(db.Boolean, default=True)  # Auto-translate content
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='language_preferences')
    language = db.relationship('Language')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'language_id': self.language_id,
            'is_primary': self.is_primary,
            'is_content_translation': self.is_content_translation,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class ContentTranslation(db.Model):
    __tablename__ = 'content_translations'
    
    id = db.Column(db.Integer, primary_key=True)
    language_id = db.Column(db.Integer, db.ForeignKey('languages.id'), nullable=False)
    
    # Content reference
    content_type = db.Column(db.String(50), nullable=False)  # 'course', 'lesson', 'quiz', etc.
    content_id = db.Column(db.Integer, nullable=False)
    field_name = db.Column(db.String(100), nullable=False)  # 'title', 'description', 'content', etc.
    
    # Translation
    original_text = db.Column(db.Text, nullable=False)
    translated_text = db.Column(db.Text, nullable=False)
    
    # Translation status
    status = db.Column(db.String(20), default='pending')  # 'pending', 'in_progress', 'completed', 'reviewed'
    translation_method = db.Column(db.String(20), default='manual')  # 'manual', 'auto', 'hybrid'
    
    # Quality metrics
    confidence_score = db.Column(db.Float)  # For auto-translations
    quality_rating = db.Column(db.Integer)  # 1-5 rating
    
    # Metadata
    translated_by = db.Column(db.Integer)  # User who translated
    reviewed_by = db.Column(db.Integer)  # User who reviewed
    notes = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    language = db.relationship('Language')
    
    def to_dict(self):
        return {
            'id': self.id,
            'language_id': self.language_id,
            'content_type': self.content_type,
            'content_id': self.content_id,
            'field_name': self.field_name,
            'original_text': self.original_text,
            'translated_text': self.translated_text,
            'status': self.status,
            'translation_method': self.translation_method,
            'confidence_score': self.confidence_score,
            'quality_rating': self.quality_rating,
            'translated_by': self.translated_by,
            'reviewed_by': self.reviewed_by,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }