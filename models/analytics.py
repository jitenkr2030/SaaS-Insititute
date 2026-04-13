from datetime import datetime, timedelta
from extensions import db
from models.user import User
from models.course import Course, Enrollment, LessonProgress
from models.payment import Payment

class LearningAnalytics(db.Model):
    __tablename__ = 'learning_analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey('lessons.id'), nullable=True)
    
    # Learning metrics
    time_spent = db.Column(db.Integer, default=0)  # Time in seconds
    completion_rate = db.Column(db.Float, default=0.0)  # Percentage
    engagement_score = db.Column(db.Float, default=0.0)  # 0-100
    difficulty_rating = db.Column(db.Float, default=0.0)  # 1-5 scale
    
    # Activity tracking
    video_watched_time = db.Column(db.Integer, default=0)
    quiz_attempts = db.Column(db.Integer, default=0)
    quiz_average_score = db.Column(db.Float, default=0.0)
    assignment_submissions = db.Column(db.Integer, default=0)
    
    # Timestamps
    date = db.Column(db.Date, default=datetime.utcnow().date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='learning_analytics')
    course = db.relationship('Course', backref='learning_analytics')
    lesson = db.relationship('Lesson', backref='learning_analytics')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'course_id': self.course_id,
            'lesson_id': self.lesson_id,
            'time_spent': self.time_spent,
            'completion_rate': self.completion_rate,
            'engagement_score': self.engagement_score,
            'difficulty_rating': self.difficulty_rating,
            'video_watched_time': self.video_watched_time,
            'quiz_attempts': self.quiz_attempts,
            'quiz_average_score': self.quiz_average_score,
            'assignment_submissions': self.assignment_submissions,
            'date': self.date.isoformat() if self.date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class UserActivity(db.Model):
    __tablename__ = 'user_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Activity details
    activity_type = db.Column(db.String(50), nullable=False)  # login, lesson_view, quiz_complete, etc.
    activity_data = db.Column(db.Text)  # JSON data for additional context
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    session_id = db.Column(db.String(100))
    
    # Geographic data (optional)
    country = db.Column(db.String(100))
    city = db.Column(db.String(100))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='activities')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'activity_type': self.activity_type,
            'activity_data': self.activity_data,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'session_id': self.session_id,
            'country': self.country,
            'city': self.city,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class CourseAnalytics(db.Model):
    __tablename__ = 'course_analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    
    # Enrollment metrics
    total_enrollments = db.Column(db.Integer, default=0)
    active_enrollments = db.Column(db.Integer, default=0)
    completion_rate = db.Column(db.Float, default=0.0)
    dropoff_rate = db.Column(db.Float, default=0.0)
    
    # Engagement metrics
    average_time_to_complete = db.Column(db.Integer, default=0)  # Days
    average_lesson_completion = db.Column(db.Float, default=0.0)
    average_quiz_score = db.Column(db.Float, default=0.0)
    
    # Revenue metrics
    total_revenue = db.Column(db.Float, default=0.0)
    average_revenue_per_student = db.Column(db.Float, default=0.0)
    
    # Rating metrics
    average_rating = db.Column(db.Float, default=0.0)
    total_ratings = db.Column(db.Integer, default=0)
    
    # Time period
    date = db.Column(db.Date, default=datetime.utcnow().date)
    period_type = db.Column(db.String(20), default='daily')  # daily, weekly, monthly
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    course = db.relationship('Course', backref='analytics')
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'total_enrollments': self.total_enrollments,
            'active_enrollments': self.active_enrollments,
            'completion_rate': self.completion_rate,
            'dropoff_rate': self.dropoff_rate,
            'average_time_to_complete': self.average_time_to_complete,
            'average_lesson_completion': self.average_lesson_completion,
            'average_quiz_score': self.average_quiz_score,
            'total_revenue': self.total_revenue,
            'average_revenue_per_student': self.average_revenue_per_student,
            'average_rating': self.average_rating,
            'total_ratings': self.total_ratings,
            'date': self.date.isoformat() if self.date else None,
            'period_type': self.period_type,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class SystemAnalytics(db.Model):
    __tablename__ = 'system_analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # User metrics
    total_users = db.Column(db.Integer, default=0)
    active_users = db.Column(db.Integer, default=0)
    new_users = db.Column(db.Integer, default=0)
    
    # Course metrics
    total_courses = db.Column(db.Integer, default=0)
    active_courses = db.Column(db.Integer, default=0)
    
    # Revenue metrics
    total_revenue = db.Column(db.Float, default=0.0)
    monthly_revenue = db.Column(db.Float, default=0.0)
    
    # Engagement metrics
    total_sessions = db.Column(db.Integer, default=0)
    average_session_duration = db.Column(db.Integer, default=0)  # Seconds
    page_views = db.Column(db.Integer, default=0)
    
    # Performance metrics
    server_response_time = db.Column(db.Float, default=0.0)  # Milliseconds
    error_rate = db.Column(db.Float, default=0.0)  # Percentage
    
    # Time period
    date = db.Column(db.Date, default=datetime.utcnow().date)
    period_type = db.Column(db.String(20), default='daily')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'total_users': self.total_users,
            'active_users': self.active_users,
            'new_users': self.new_users,
            'total_courses': self.total_courses,
            'active_courses': self.active_courses,
            'total_revenue': self.total_revenue,
            'monthly_revenue': self.monthly_revenue,
            'total_sessions': self.total_sessions,
            'average_session_duration': self.average_session_duration,
            'page_views': self.page_views,
            'server_response_time': self.server_response_time,
            'error_rate': self.error_rate,
            'date': self.date.isoformat() if self.date else None,
            'period_type': self.period_type,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }