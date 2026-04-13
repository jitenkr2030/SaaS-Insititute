"""
Celery configuration for background tasks
Handles analytics processing, email notifications, and other async tasks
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

# Auto-discover tasks
celery.autodiscover_tasks(['tasks'])

# Periodic tasks schedule
celery.conf.beat_schedule = {
    # Analytics processing
    'process-daily-analytics': {
        'task': 'tasks.process_daily_analytics',
        'schedule': crontab(hour=1, minute=0),  # 1:00 AM UTC daily
    },
    
    'process-user-activity-streaks': {
        'task': 'tasks.update_user_activity_streaks',
        'schedule': crontab(hour=2, minute=0),  # 2:00 AM UTC daily
    },
    
    'generate-course-reports': {
        'task': 'tasks.generate_course_reports',
        'schedule': crontab(hour=3, minute=0, day_of_week=1),  # 3:00 AM UTC weekly on Monday
    },
    
    'cleanup-old-data': {
        'task': 'tasks.cleanup_old_data',
        'schedule': crontab(hour=4, minute=0, day_of_month=1),  # 4:00 AM UTC monthly
    },
    
    # Email notifications
    'send-daily-digest': {
        'task': 'tasks.send_daily_digest_emails',
        'schedule': crontab(hour=8, minute=0),  # 8:00 AM UTC daily
    },
    
    'send-weekly-progress': {
        'task': 'tasks.send_weekly_progress_emails',
        'schedule': crontab(hour=9, minute=0, day_of_week=5),  # 9:00 AM UTC weekly on Friday
    },
    
    # System maintenance
    'update-search-index': {
        'task': 'tasks.update_search_index',
        'schedule': crontab(hour=5, minute=0),  # 5:00 AM UTC daily
    },
    
    'backup-database': {
        'task': 'tasks.backup_database',
        'schedule': crontab(hour=6, minute=0, day_of_week=0),  # 6:00 AM UTC weekly on Sunday
    },
}

# Task routing
celery.conf.task_routes = {
    'tasks.process_analytics': {'queue': 'analytics'},
    'tasks.send_email': {'queue': 'email'},
    'tasks.process_video': {'queue': 'media'},
    'tasks.generate_reports': {'queue': 'reports'},
}

# Error handling
celery.conf.task_annotations = {
    'tasks.process_analytics': {'rate_limit': '10/m'},
    'tasks.send_email': {'rate_limit': '20/m'},
}

# Worker configuration
celery.conf.worker_send_task_events = True
celery.conf.task_send_sent_event = True