from extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255))
    
    # Additional fields for enhanced functionality
    role = db.Column(db.String(20), default='student')  # admin, instructor, student
    plan = db.Column(db.String(50), default="free")  # free, pro, premium
    is_active = db.Column(db.Boolean, default=True)
    email_verified = db.Column(db.Boolean, default=False)
    email_verification_token = db.Column(db.String(255), nullable=True)
    password_reset_token = db.Column(db.String(255), nullable=True)
    password_reset_expires = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    
    # Profile fields
    phone = db.Column(db.String(20), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    avatar_url = db.Column(db.String(500), nullable=True)
    location = db.Column(db.String(100), nullable=True)
    website = db.Column(db.String(200), nullable=True)

    def set_password(self, raw_password):
        self.password = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password, raw_password)
    
    def generate_email_verification_token(self):
        from itsdangerous import URLSafeTimedSerializer
        from config import Config
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        self.email_verification_token = s.dumps(self.email, salt='email-verification')
        return self.email_verification_token
    
    def verify_email_token(self, token, max_age=3600):
        from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
        from config import Config
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        try:
            email = s.loads(token, salt='email-verification', max_age=max_age)
            return email == self.email
        except (SignatureExpired, BadSignature):
            return False
    
    def generate_password_reset_token(self):
        from itsdangerous import URLSafeTimedSerializer
        from config import Config
        from datetime import datetime, timedelta
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        self.password_reset_token = s.dumps(self.email, salt='password-reset')
        self.password_reset_expires = datetime.utcnow() + timedelta(hours=1)
        return self.password_reset_token
    
    def verify_password_reset_token(self, token, max_age=3600):
        from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
        from config import Config
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        try:
            email = s.loads(token, salt='password-reset', max_age=max_age)
            return email == self.email and self.password_reset_expires > datetime.utcnow()
        except (SignatureExpired, BadSignature):
            return False
    
    def clear_password_reset_token(self):
        self.password_reset_token = None
        self.password_reset_expires = None
