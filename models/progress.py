from extensions import db
from datetime import datetime

class Progress(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, nullable=False)
    lesson_id = db.Column(db.Integer, nullable=False)

    completed = db.Column(db.Boolean, default=False)

    watched_seconds = db.Column(db.Integer, default=0)
    total_seconds = db.Column(db.Integer, default=0)

    last_accessed = db.Column(db.DateTime, default=datetime.utcnow)
