from extensions import db
from datetime import datetime

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)  # in rupees
    status = db.Column(db.String(50), default='pending')  # pending, completed, failed, refunded
    stripe_session_id = db.Column(db.String(255), nullable=True)
    plan = db.Column(db.String(100), nullable=True)  # plan name for reference
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('payments', lazy=True))
