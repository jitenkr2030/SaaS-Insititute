from extensions import db
from datetime import datetime

class Lesson(db.Model):
    __searchable__ = ['title', 'content']
    
    id = db.Column(db.Integer, primary_key=True)
    module_id = db.Column(db.Integer, db.ForeignKey('module.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    video_url = db.Column(db.String(500))  # YouTube / MP4 / HLS
    order_index = db.Column(db.Integer, default=0)
    duration = db.Column(db.Integer, default=0)  # minutes
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    module = db.relationship('Module', backref=db.backref('lessons', lazy=True, cascade='all, delete-orphan'))
