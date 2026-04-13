"""
Celery Configuration - Background task processing
"""

from celery import Celery
from celery.schedules import crontab
import os
from datetime import datetime, timedelta

# Create Celery instance
celery = Celery('saas_institute')

# Configure Celery
celery.conf.update(
    broker_url=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    result_backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0'),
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

# Configure beat schedule for periodic tasks
celery.conf.beat_schedule = {
    # Analytics processing tasks
    'process-daily-analytics': {
        'task': 'app.tasks.analytics.process_daily_analytics',
        'schedule': crontab(hour=1, minute=0),  # 1:00 AM daily
    },
    'process-weekly-analytics': {
        'task': 'app.tasks.analytics.process_weekly_analytics',
        'schedule': crontab(hour=2, minute=0, day_of_week=1),  # 2:00 AM every Monday
    },
    'process-monthly-analytics': {
        'task': 'app.tasks.analytics.process_monthly_analytics',
        'schedule': crontab(hour=3, minute=0, day=1),  # 3:00 AM on 1st of each month
    },
    
    # User engagement tasks
    'update-user-engagement': {
        'task': 'app.tasks.analytics.update_user_engagement',
        'schedule': crontab(minute='*/30'),  # Every 30 minutes
    },
    'calculate-learning-streaks': {
        'task': 'app.tasks.gamification.calculate_learning_streaks',
        'schedule': crontab(hour=0, minute=5),  # 12:05 AM daily
    },
    
    # Email notification tasks
    'send-daily-reports': {
        'task': 'app.tasks.emails.send_daily_analytics_reports',
        'schedule': crontab(hour=8, minute=0),  # 8:00 AM daily
    },
    'send-weekly-reports': {
        'task': 'app.tasks.emails.send_weekly_analytics_reports',
        'schedule': crontab(hour=9, minute=0, day_of_week=1),  # 9:00 AM every Monday
    },
    'send-live-session-reminders': {
        'task': 'app.tasks.emails.send_live_session_reminders',
        'schedule': crontab(minute='*/15'),  # Every 15 minutes
    },
    
    # Content recommendation tasks
    'update-content-recommendations': {
        'task': 'app.tasks.analytics.update_content_recommendations',
        'schedule': crontab(hour=2, minute=30),  # 2:30 AM daily
    },
    
    # System maintenance tasks
    'cleanup-old-data': {
        'task': 'app.tasks.maintenance.cleanup_old_data',
        'schedule': crontab(hour=4, minute=0, day_of_week=0),  # 4:00 AM every Sunday
    },
    'backup-analytics-data': {
        'task': 'app.tasks.maintenance.backup_analytics_data',
        'schedule': crontab(hour=5, minute=0),  # 5:00 AM daily
    },
    
    # Translation tasks
    'process-translation-queue': {
        'task': 'app.tasks.translation.process_translation_queue',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    'update-translation-cache': {
        'task': 'app.tasks.translation.update_translation_cache',
        'schedule': crontab(hour=6, minute=0),  # 6:00 AM daily
    },
}

# Import tasks after configuration to avoid circular imports
from app.tasks import analytics, emails, gamification, translation, maintenance