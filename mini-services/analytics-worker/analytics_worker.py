from celery import Celery
from celery.schedules import crontab
import redis
import json
import logging
from datetime import datetime, timedelta
import pandas as pd
import sqlite3
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')

# Celery configuration
celery_app = Celery(
    'analytics_worker',
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=['analytics_worker']
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Database configuration
DB_PATH = os.getenv('DB_PATH', '/home/z/my-project/app.db')

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Periodic tasks
celery_app.conf.beat_schedule = {
    'process-user-activity': {
        'task': 'analytics_worker.process_user_activity',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    'update-learning-analytics': {
        'task': 'analytics_worker.update_learning_analytics',
        'schedule': crontab(minute=0, hour='*/1'),  # Every hour
    },
    'generate-daily-reports': {
        'task': 'analytics_worker.generate_daily_reports',
        'schedule': crontab(minute=0, hour=1),  # Daily at 1 AM
    },
    'cleanup-old-data': {
        'task': 'analytics_worker.cleanup_old_data',
        'schedule': crontab(minute=0, hour=2, day_of_week=0),  # Weekly on Sunday at 2 AM
    },
    'update-course-analytics': {
        'task': 'analytics_worker.update_course_analytics',
        'schedule': crontab(minute=30, hour='*/6'),  # Every 6 hours at minute 30
    },
    'process-engagement-metrics': {
        'task': 'analytics_worker.process_engagement_metrics',
        'schedule': crontab(minute='*/10'),  # Every 10 minutes
    },
}

@celery_app.task(bind=True, max_retries=3)
def process_user_activity(self):
    """Process user activity data from Redis queue"""
    try:
        # Connect to Redis
        redis_client = redis.from_url(REDIS_URL)
        
        # Get activity data from queue
        while True:
            activity_data = redis_client.lpop('user_activity_queue')
            if not activity_data:
                break
            
            try:
                activity = json.loads(activity_data)
                store_user_activity(activity)
            except Exception as e:
                logger.error(f"Error processing activity data: {e}")
                continue
        
        logger.info("User activity processing completed")
        return {"status": "success", "processed": "user activities"}
        
    except Exception as e:
        logger.error(f"Error in process_user_activity: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def update_learning_analytics(self):
    """Update learning analytics for all users"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all active users
        cursor.execute("""
            SELECT id FROM users 
            WHERE last_active > datetime('now', '-7 days')
        """)
        users = cursor.fetchall()
        
        for user in users:
            user_id = user['id']
            
            # Calculate learning metrics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_sessions,
                    SUM(duration) as total_time,
                    AVG(progress_percentage) as avg_progress,
                    MAX(created_at) as last_session
                FROM learning_analytics 
                WHERE user_id = ?
            """, (user_id,))
            
            analytics = cursor.fetchone()
            
            # Update user analytics summary
            cursor.execute("""
                INSERT OR REPLACE INTO user_analytics_summary (
                    user_id, total_sessions, total_learning_time, 
                    average_progress, last_activity_date, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                analytics['total_sessions'] or 0,
                analytics['total_time'] or 0,
                analytics['avg_progress'] or 0,
                analytics['last_session'],
                datetime.utcnow()
            ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Updated learning analytics for {len(users)} users")
        return {"status": "success", "users_updated": len(users)}
        
    except Exception as e:
        logger.error(f"Error in update_learning_analytics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def generate_daily_reports(self):
    """Generate daily analytics reports"""
    try:
        report_date = datetime.utcnow().date() - timedelta(days=1)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Generate daily user activity report
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT user_id) as active_users,
                COUNT(*) as total_sessions,
                SUM(duration) as total_learning_time,
                AVG(progress_percentage) as avg_progress
            FROM learning_analytics 
            WHERE date(created_at) = ?
        """, (report_date,))
        
        daily_stats = cursor.fetchone()
        
        # Store daily report
        cursor.execute("""
            INSERT OR REPLACE INTO daily_analytics_reports (
                report_date, active_users, total_sessions, 
                total_learning_time, average_progress, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (
            report_date,
            daily_stats['active_users'],
            daily_stats['total_sessions'],
            daily_stats['total_learning_time'],
            daily_stats['avg_progress'],
            datetime.utcnow()
        ))
        
        # Generate course performance report
        cursor.execute("""
            SELECT 
                c.id as course_id,
                c.title,
                COUNT(DISTINCT la.user_id) as active_learners,
                AVG(la.progress_percentage) as avg_progress,
                COUNT(la.id) as total_sessions
            FROM courses c
            LEFT JOIN learning_analytics la ON c.id = la.course_id
            WHERE date(la.created_at) = ?
            GROUP BY c.id, c.title
        """, (report_date,))
        
        course_stats = cursor.fetchall()
        
        # Store course performance data
        for stat in course_stats:
            cursor.execute("""
                INSERT OR REPLACE INTO course_daily_analytics (
                    course_id, report_date, active_learners, 
                    average_progress, total_sessions, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                stat['course_id'],
                report_date,
                stat['active_learners'],
                stat['avg_progress'],
                stat['total_sessions'],
                datetime.utcnow()
            ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Generated daily reports for {report_date}")
        return {"status": "success", "report_date": str(report_date)}
        
    except Exception as e:
        logger.error(f"Error in generate_daily_reports: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def cleanup_old_data(self):
    """Clean up old analytics data"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Delete activity logs older than 90 days
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        
        cursor.execute("""
            DELETE FROM learning_analytics 
            WHERE created_at < ?
        """, (cutoff_date,))
        
        deleted_activities = cursor.rowcount
        
        # Delete old daily reports older than 1 year
        report_cutoff = datetime.utcnow() - timedelta(days=365)
        
        cursor.execute("""
            DELETE FROM daily_analytics_reports 
            WHERE report_date < ?
        """, (report_cutoff.date(),))
        
        deleted_reports = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        logger.info(f"Cleaned up {deleted_activities} activity records and {deleted_reports} reports")
        return {
            "status": "success", 
            "deleted_activities": deleted_activities,
            "deleted_reports": deleted_reports
        }
        
    except Exception as e:
        logger.error(f"Error in cleanup_old_data: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def update_course_analytics(self):
    """Update analytics for all courses"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all courses
        cursor.execute("SELECT id FROM courses")
        courses = cursor.fetchall()
        
        for course in courses:
            course_id = course['id']
            
            # Calculate course metrics
            cursor.execute("""
                SELECT 
                    COUNT(DISTINCT user_id) as total_enrollments,
                    COUNT(DISTINCT CASE WHEN progress_percentage >= 100 THEN user_id END) as completions,
                    AVG(progress_percentage) as avg_progress,
                    SUM(duration) as total_time_spent,
                    COUNT(*) as total_sessions
                FROM learning_analytics 
                WHERE course_id = ?
            """, (course_id,))
            
            analytics = cursor.fetchone()
            
            # Calculate completion rate
            completion_rate = 0
            if analytics['total_enrollments'] > 0:
                completion_rate = (analytics['completions'] / analytics['total_enrollments']) * 100
            
            # Update course analytics
            cursor.execute("""
                INSERT OR REPLACE INTO course_analytics (
                    course_id, total_enrollments, completion_count, 
                    completion_rate, average_progress, total_time_spent, 
                    total_sessions, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                course_id,
                analytics['total_enrollments'] or 0,
                analytics['completions'] or 0,
                completion_rate,
                analytics['avg_progress'] or 0,
                analytics['total_time_spent'] or 0,
                analytics['total_sessions'] or 0,
                datetime.utcnow()
            ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Updated analytics for {len(courses)} courses")
        return {"status": "success", "courses_updated": len(courses)}
        
    except Exception as e:
        logger.error(f"Error in update_course_analytics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def process_engagement_metrics(self):
    """Process user engagement metrics"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get users active in the last 24 hours
        cursor.execute("""
            SELECT DISTINCT user_id FROM learning_analytics 
            WHERE created_at > datetime('now', '-1 day')
        """)
        active_users = cursor.fetchall()
        
        for user in active_users:
            user_id = user['user_id']
            
            # Calculate engagement score based on various factors
            cursor.execute("""
                SELECT 
                    COUNT(*) as sessions_today,
                    SUM(duration) as time_today,
                    AVG(progress_percentage) as avg_progress,
                    COUNT(DISTINCT course_id) as courses_accessed
                FROM learning_analytics 
                WHERE user_id = ? 
                AND created_at > datetime('now', '-1 day')
            """, (user_id,))
            
            engagement_data = cursor.fetchone()
            
            # Calculate engagement score (0-100)
            engagement_score = 0
            if engagement_data['sessions_today']:
                # Base score from sessions (max 30 points)
                engagement_score += min(engagement_data['sessions_today'] * 10, 30)
                
                # Time spent score (max 40 points)
                hours_today = (engagement_data['time_today'] or 0) / 3600
                engagement_score += min(hours_today * 10, 40)
                
                # Progress score (max 20 points)
                if engagement_data['avg_progress']:
                    engagement_score += min(engagement_data['avg_progress'] / 5, 20)
                
                # Course variety score (max 10 points)
                engagement_score += min(engagement_data['courses_accessed'] * 2, 10)
            
            # Store engagement metrics
            cursor.execute("""
                INSERT OR REPLACE INTO user_engagement_metrics (
                    user_id, engagement_score, sessions_count, 
                    time_spent, courses_accessed, metric_date, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                engagement_score,
                engagement_data['sessions_today'] or 0,
                engagement_data['time_today'] or 0,
                engagement_data['courses_accessed'] or 0,
                datetime.utcnow().date(),
                datetime.utcnow()
            ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Processed engagement metrics for {len(active_users)} users")
        return {"status": "success", "users_processed": len(active_users)}
        
    except Exception as e:
        logger.error(f"Error in process_engagement_metrics: {e}")
        raise self.retry(exc=e, countdown=60)

@celery_app.task(bind=True, max_retries=3)
def send_analytics_email_report(self, user_id, report_type='daily'):
    """Send analytics report via email"""
    try:
        # This would integrate with your email service
        # For now, we'll just log the action
        logger.info(f"Sending {report_type} analytics report to user {user_id}")
        
        # TODO: Implement actual email sending logic
        # - Generate report data
        # - Create email template
        # - Send via email service
        
        return {"status": "success", "user_id": user_id, "report_type": report_type}
        
    except Exception as e:
        logger.error(f"Error sending analytics email: {e}")
        raise self.retry(exc=e, countdown=60)

def store_user_activity(activity_data):
    """Store user activity data in database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO learning_analytics (
                user_id, course_id, activity_type, duration, 
                progress_percentage, metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            activity_data['user_id'],
            activity_data.get('course_id'),
            activity_data['activity_type'],
            activity_data.get('duration', 0),
            activity_data.get('progress_percentage', 0),
            json.dumps(activity_data.get('metadata', {})),
            datetime.utcnow()
        ))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        logger.error(f"Error storing user activity: {e}")
        raise

if __name__ == '__main__':
    celery_app.start()