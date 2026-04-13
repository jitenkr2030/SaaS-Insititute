from extensions import db
from datetime import datetime
import os

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    lesson_id = db.Column(db.Integer, db.ForeignKey('lesson.id'), nullable=False)
    due_date = db.Column(db.DateTime, nullable=True)
    max_score = db.Column(db.Integer, default=100)
    max_file_size = db.Column(db.Integer, default=10485760)  # 10MB in bytes
    allowed_file_types = db.Column(db.Text, default='pdf,doc,docx,txt,jpg,png')  # comma-separated
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    lesson = db.relationship('Lesson', backref=db.backref('assignments', lazy=True))
    submissions = db.relationship('AssignmentSubmission', backref='assignment', lazy=True, cascade='all, delete-orphan')

class AssignmentSubmission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignment.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=True)  # text content if submitted as text
    file_path = db.Column(db.String(500), nullable=True)  # path to uploaded file
    file_name = db.Column(db.String(255), nullable=True)  # original filename
    file_size = db.Column(db.Integer, nullable=True)
    score = db.Column(db.Integer, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='submitted')  # submitted, graded, returned
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    graded_at = db.Column(db.DateTime, nullable=True)
    graded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('assignment_submissions', lazy=True), foreign_keys=[user_id])
    grader = db.relationship('User', backref=db.backref('graded_assignments', lazy=True), foreign_keys=[graded_by])
    
    def get_file_extension(self):
        if self.file_name:
            return os.path.splitext(self.file_name)[1].lower()
        return None
    
    def is_late(self):
        if self.assignment.due_date:
            return self.submitted_at > self.assignment.due_date
        return False

class FileUpload(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    mime_type = db.Column(db.String(100), nullable=True)
    upload_type = db.Column(db.String(50), default='general')  # assignment, avatar, general
    is_public = db.Column(db.Boolean, default=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('file_uploads', lazy=True))