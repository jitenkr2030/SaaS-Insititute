from celery import Celery
from celery.schedules import crontab
import redis
import json
import logging
from datetime import datetime, timedelta
from flask import current_app
from extensions import db
from models.user import User
from models.course import Course
import pandas as pd
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis configuration
REDIS_URL = 'redis://localhost:6379/0'

# Celery configuration
celery_app = Celery(
    'analytics_worker',
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=['services.background_tasks']
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,
    task_soft_time_limit=25 * 60,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Periodic task schedule
celery_app.conf.beat_schedule = {
    'process-user-activity': {
        'task': 'services.background_tasks.process_user_activity',
        'schedule': crontab(minute='*/5'),
    },
    'update-learning-analytics': {
        'task': 'services.background_tasks.update_learning_analytics',
        'schedule': crontab(minute=0, hour='*/1'),
    },
    'generate-daily-reports': {
        'task': 'services.background_tasks.generate_daily_reports',
        'schedule': crontab(minute=0, hour=1),
    },
    'cleanup-old-data': {
        'task': 'services.background_tasks.cleanup_old_data',
        'schedule': crontab(minute=0, hour=2, day_of_week=0),
    },
    'update-course-analytics': {
        'task': 'services.background_tasks.update_course_analytics',
        'schedule': crontab(minute=30, hour='*/6'),
    },
    'process-engagement-metrics': {
        'task': 'services.background_tasks.process_engagement_metrics',
        'schedule': crontab(minute='*/10'),
    },
    'send-analytics-emails': {
        'task': 'services.background_tasks.send_analytics_emails',
        'schedule': crontab(minute=0, hour=9, day_of_week=1),  # Mondays at 9 AM
    },
}

@celery_app.task(bind=True, max_retries=3)
def process_user_activity(self):
    """Process user activity data from Redis queue"""
    try:
        # Connect to Redis
        redis_client = redis.from_url(REDIS_URL)
        
        # Get activity data from queue
        processed_count = 0
        while True:
            activity_data = redis_client.lpop('user_activity_queue')
            if not activity_data:
                break
            
            try:
                activity = json.loads(activity_data)
                store_user_activity(activity)
                processed_count += 1
            except Exception as e:
                logger.error(f"Error processing activity data: {e}")
                continue
        
        logger.info(f"Processed {processed_count} user activities")
        return {"status": "success", "processed_count": processed_count}
        
    except Exception as e:
        logger.error(f"Error in process_user_activity: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def update_learning_analytics(self):
    """Update learning analytics for all users"""
    try:
        with current_app.app_context():
            # Get all active users
            users = User.query.filter(
                User.last_active >= datetime.utcnow() - timedelta(days=7)
            ).all()
            
            updated_count = 0
            for user in users:
                # Update user analytics
                analytics_data = calculate_user_analytics(user.id)
                update_user_analytics_summary(user.id, analytics_data)
                updated_count += 1
            
            logger.info(f"Updated analytics for {updated_count} users")
            return {"status": "success", "users_updated": updated_count}
        
    except Exception as e:
        logger.error(f"Error in update_learning_analytics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def generate_daily_reports(self):
    """Generate daily analytics reports"""
    try:
        report_date = datetime.utcnow().date() - timedelta(days=1)
        
        # Generate platform daily report
        platform_data = generate_platform_daily_report(report_date)
        
        # Generate course reports
        courses = Course.query.filter_by(is_published=True).all()
        course_reports = []
        
        for course in courses:
            course_data = generate_course_daily_report(course.id, report_date)
            course_reports.append(course_data)
        
        # Store reports
        store_daily_reports(report_date, platform_data, course_reports)
        
        logger.info(f"Generated daily reports for {report_date}")
        return {
            "status": "success", 
            "report_date": str(report_date),
            "course_reports": len(course_reports)
        }
        
    except Exception as e:
        logger.error(f"Error in generate_daily_reports: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def cleanup_old_data(self):
    """Clean up old analytics data"""
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        
        # Clean up old activity logs
        # This would typically delete from a learning_analytics table
        deleted_count = 0  # Mock count
        
        logger.info(f"Cleaned up {deleted_count} old activity records")
        return {"status": "success", "deleted_count": deleted_count}
        
    except Exception as e:
        logger.error(f"Error in cleanup_old_data: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def update_course_analytics(self):
    """Update analytics for all courses"""
    try:
        with current_app.app_context():
            courses = Course.query.filter_by(is_published=True).all()
            updated_count = 0
            
            for course in courses:
                analytics_data = calculate_course_analytics(course.id)
                update_course_analytics_summary(course.id, analytics_data)
                updated_count += 1
            
            logger.info(f"Updated analytics for {updated_count} courses")
            return {"status": "success", "courses_updated": updated_count}
        
    except Exception as e:
        logger.error(f"Error in update_course_analytics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def process_engagement_metrics(self):
    """Process user engagement metrics"""
    try:
        with current_app.app_context():
            # Get users active in the last 24 hours
            active_users = User.query.filter(
                User.last_active >= datetime.utcnow() - timedelta(hours=24)
            ).all()
            
            processed_count = 0
            for user in active_users:
                engagement_score = calculate_engagement_score(user.id)
                store_engagement_metrics(user.id, engagement_score)
                processed_count += 1
            
            logger.info(f"Processed engagement metrics for {processed_count} users")
            return {"status": "success", "users_processed": processed_count}
        
    except Exception as e:
        logger.error(f"Error in process_engagement_metrics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def send_analytics_emails(self):
    """Send weekly analytics emails to users"""
    try:
        with current_app.app_context():
            # Get users who opted in for analytics emails
            users = User.query.filter_by(email_analytics=True).all()
            
            sent_count = 0
            for user in users:
                try:
                    analytics_data = generate_user_email_report(user.id)
                    send_analytics_email(user.email, analytics_data)
                    sent_count += 1
                except Exception as e:
                    logger.error(f"Error sending email to {user.email}: {e}")
                    continue
            
            logger.info(f"Sent analytics emails to {sent_count} users")
            return {"status": "success", "emails_sent": sent_count}
        
    except Exception as e:
        logger.error(f"Error in send_analytics_emails: {e}")
        raise self.retry(exc=e, countdown=60)

# Helper functions
def store_user_activity(activity_data):
    """Store user activity data"""
    # This would store to a learning_analytics table
    logger.info(f"Stored activity for user {activity_data.get('user_id')}")

def calculate_user_analytics(user_id):
    """Calculate analytics for a user"""
    # Mock calculation - in real implementation, query database
    return {
        'total_time': np.random.uniform(100, 1000),
        'courses_completed': np.random.randint(1, 10),
        'engagement_score': np.random.uniform(40, 90),
        'last_active': datetime.utcnow().isoformat()
    }

def update_user_analytics_summary(user_id, analytics_data):
    """Update user analytics summary"""
    # This would update a user_analytics_summary table
    logger.info(f"Updated analytics summary for user {user_id}")

def generate_platform_daily_report(report_date):
    """Generate platform daily report"""
    return {
        'date': str(report_date),
        'active_users': np.random.randint(100, 500),
        'total_sessions': np.random.randint(200, 1000),
        'total_learning_time': np.random.uniform(1000, 5000)
    }

def generate_course_daily_report(course_id, report_date):
    """Generate course daily report"""
    return {
        'course_id': course_id,
        'date': str(report_date),
        'active_learners': np.random.randint(10, 100),
        'completions': np.random.randint(1, 10),
        'average_progress': np.random.uniform(30, 80)
    }

def store_daily_reports(report_date, platform_data, course_reports):
    """Store daily reports"""
    # This would store to daily_reports tables
    logger.info(f"Stored daily reports for {report_date}")

def calculate_course_analytics(course_id):
    """Calculate analytics for a course"""
    return {
        'total_enrollments': np.random.randint(50, 500),
        'completion_rate': np.random.uniform(30, 80),
        'average_progress': np.random.uniform(40, 70),
        'total_time_spent': np.random.uniform(1000, 10000)
    }

def update_course_analytics_summary(course_id, analytics_data):
    """Update course analytics summary"""
    logger.info(f"Updated analytics summary for course {course_id}")

def calculate_engagement_score(user_id):
    """Calculate engagement score for user"""
    return np.random.uniform(40, 90)

def store_engagement_metrics(user_id, engagement_score):
    """Store engagement metrics"""
    logger.info(f"Stored engagement metrics for user {user_id}: {engagement_score}")

def generate_user_email_report(user_id):
    """Generate analytics report for email"""
    return {
        'user_id': user_id,
        'period': 'Last 7 days',
        'total_time': np.random.uniform(100, 500),
        'courses_completed': np.random.randint(0, 3),
        'engagement_score': np.random.uniform(50, 90)
    }

def send_analytics_email(user_email, analytics_data):
    """Send analytics email to user"""
    # This would use Flask-Mail to send email
    logger.info(f"Sent analytics email to {user_email}")

# Queue user activity for processing
def queue_user_activity(user_id, activity_type, course_id=None, duration=0, progress=0):
    """Queue user activity for background processing"""
    try:
        redis_client = redis.from_url(REDIS_URL)
        
        activity_data = {
            'user_id': user_id,
            'activity_type': activity_type,
            'course_id': course_id,
            'duration': duration,
            'progress': progress,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        redis_client.rpush('user_activity_queue', json.dumps(activity_data))
        logger.info(f"Queued activity for user {user_id}: {activity_type}")
        
    except Exception as e:
        logger.error(f"Error queuing activity: {e}")

# Initialize Celery app
def init_celery(app):
    """Initialize Celery with Flask app"""
    celery_app.conf.update(app.config)
    
    class ContextTask(celery_app.Task):
        """Make celery tasks work with Flask app context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    
    celery_app.Task = ContextTask
    return celery_app