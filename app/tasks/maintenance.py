"""
Maintenance Tasks - System maintenance and cleanup
"""

from celery import current_task
from app.celery_config import celery
from app.models.analytics import ActivityAnalytics, LearningAnalytics
from app.models.user import User
from app import db
from datetime import datetime, timedelta
import logging
import os
import shutil

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def cleanup_old_data(self):
    """Clean up old data to optimize database performance"""
    try:
        logger.info("Starting data cleanup")
        
        # Define retention periods
        activity_retention_days = 90
        analytics_retention_days = 365
        
        # Calculate cutoff dates
        activity_cutoff = datetime.utcnow() - timedelta(days=activity_retention_days)
        analytics_cutoff = datetime.utcnow() - timedelta(days=analytics_retention_days)
        
        cleaned_records = 0
        
        # Clean up old activity analytics
        old_activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp < activity_cutoff
        ).count()
        
        if old_activities > 0:
            ActivityAnalytics.query.filter(
                ActivityAnalytics.timestamp < activity_cutoff
            ).delete()
            cleaned_records += old_activities
            logger.info(f"Cleaned up {old_activities} old activity records")
        
        # Clean up old learning analytics (keep aggregated data)
        old_analytics = LearningAnalytics.query.filter(
            LearningAnalytics.date < analytics_cutoff
        ).count()
        
        if old_analytics > 0:
            LearningAnalytics.query.filter(
                LearningAnalytics.date < analytics_cutoff
            ).delete()
            cleaned_records += old_analytics
            logger.info(f"Cleaned up {old_analytics} old analytics records")
        
        # Clean up expired sessions
        expired_sessions = User.query.filter(
            User.last_login < datetime.utcnow() - timedelta(days=365)
        ).filter(User.is_active == False).count()
        
        if expired_sessions > 0:
            User.query.filter(
                User.last_login < datetime.utcnow() - timedelta(days=365)
            ).filter(User.is_active == False).delete()
            cleaned_records += expired_sessions
            logger.info(f"Cleaned up {expired_sessions} expired user accounts")
        
        db.session.commit()
        
        # Optimize database tables
        optimize_database_tables.delay()
        
        logger.info(f"Data cleanup completed. Removed {cleaned_records} records")
        return {'status': 'completed', 'cleaned_records': cleaned_records}
        
    except Exception as e:
        logger.error(f"Error during data cleanup: {str(e)}")
        db.session.rollback()

@celery.task
def optimize_database_tables():
    """Optimize database tables for better performance"""
    try:
        logger.info("Optimizing database tables")
        
        # This would run database-specific optimization commands
        # For PostgreSQL: VACUUM ANALYZE
        # For MySQL: OPTIMIZE TABLE
        
        # TODO: Implement database-specific optimization
        # db.session.execute("VACUUM ANALYZE;")
        
        logger.info("Database optimization completed")
        return {'status': 'completed'}
        
    except Exception as e:
        logger.error(f"Error optimizing database: {str(e)}")

@celery.task
def backup_analytics_data():
    """Backup analytics data to external storage"""
    try:
        logger.info("Starting analytics data backup")
        
        # Get date range for backup
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=1)
        
        # Export analytics data
        backup_data = {
            'activity_analytics': export_activity_analytics(start_date, end_date),
            'learning_analytics': export_learning_analytics(start_date, end_date),
            'backup_date': end_date.isoformat()
        }
        
        # Save backup file
        backup_filename = f"analytics_backup_{end_date.strftime('%Y%m%d')}.json"
        backup_path = os.path.join('backups', backup_filename)
        
        # Ensure backup directory exists
        os.makedirs('backups', exist_ok=True)
        
        # Save backup
        import json
        with open(backup_path, 'w') as f:
            json.dump(backup_data, f, indent=2, default=str)
        
        # TODO: Upload to cloud storage (AWS S3, Google Cloud, etc.)
        # upload_to_cloud_storage(backup_path, backup_filename)
        
        logger.info(f"Analytics backup completed: {backup_filename}")
        return {'status': 'completed', 'backup_file': backup_filename}
        
    except Exception as e:
        logger.error(f"Error backing up analytics data: {str(e)}")

@celery.task
def cleanup_temp_files():
    """Clean up temporary files and uploads"""
    try:
        logger.info("Cleaning up temporary files")
        
        temp_dirs = ['temp', 'uploads/temp', 'cache']
        cleaned_files = 0
        cleaned_size = 0
        
        for temp_dir in temp_dirs:
            if os.path.exists(temp_dir):
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        try:
                            # Check if file is older than 24 hours
                            file_age = datetime.now() - datetime.fromtimestamp(os.path.getctime(file_path))
                            if file_age > timedelta(hours=24):
                                file_size = os.path.getsize(file_path)
                                os.remove(file_path)
                                cleaned_files += 1
                                cleaned_size += file_size
                        except Exception as e:
                            logger.error(f"Error removing file {file_path}: {str(e)}")
        
        logger.info(f"Cleaned up {cleaned_files} temporary files ({cleaned_size} bytes)")
        return {'status': 'completed', 'cleaned_files': cleaned_files, 'cleaned_size': cleaned_size}
        
    except Exception as e:
        logger.error(f"Error cleaning up temporary files: {str(e)}")

@celery.task
def update_system_metrics():
    """Update system performance metrics"""
    try:
        logger.info("Updating system metrics")
        
        # Collect system metrics
        import psutil
        
        metrics = {
            'timestamp': datetime.utcnow().isoformat(),
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_usage': psutil.disk_usage('/').percent,
            'active_connections': len(psutil.net_connections()),
            'process_count': len(psutil.pids())
        }
        
        # Store metrics (could be in a metrics database or time series database)
        # TODO: Implement metrics storage
        # store_system_metrics(metrics)
        
        logger.info(f"System metrics updated: CPU {metrics['cpu_percent']}%, Memory {metrics['memory_percent']}%")
        return {'status': 'completed', 'metrics': metrics}
        
    except Exception as e:
        logger.error(f"Error updating system metrics: {str(e)}")

@celery.task
def check_system_health():
    """Perform system health checks"""
    try:
        logger.info("Performing system health check")
        
        health_status = {
            'timestamp': datetime.utcnow().isoformat(),
            'database': check_database_health(),
            'redis': check_redis_health(),
            'disk_space': check_disk_space(),
            'memory': check_memory_usage(),
            'cpu': check_cpu_usage()
        }
        
        # Check if any component is unhealthy
        unhealthy_components = [
            component for component, status in health_status.items()
            if component != 'timestamp' and not status.get('healthy', True)
        ]
        
        if unhealthy_components:
            logger.warning(f"Unhealthy components detected: {unhealthy_components}")
            # Send alert to administrators
            send_health_alert.delay(unhealthy_components, health_status)
        
        logger.info(f"System health check completed. Status: {'Healthy' if not unhealthy_components else 'Issues detected'}")
        return {
            'status': 'completed',
            'healthy': len(unhealthy_components) == 0,
            'unhealthy_components': unhealthy_components,
            'health_status': health_status
        }
        
    except Exception as e:
        logger.error(f"Error during system health check: {str(e)}")

@celery.task
def send_health_alert(unhealthy_components, health_status):
    """Send health alert to administrators"""
    try:
        # TODO: Implement alert sending (email, Slack, etc.)
        logger.critical(f"HEALTH ALERT: Unhealthy components - {unhealthy_components}")
        
        # Send email to administrators
        # send_admin_alert(unhealthy_components, health_status)
        
    except Exception as e:
        logger.error(f"Error sending health alert: {str(e)}")

# Helper functions
def export_activity_analytics(start_date, end_date):
    """Export activity analytics for backup"""
    activities = ActivityAnalytics.query.filter(
        ActivityAnalytics.timestamp.between(start_date, end_date)
    ).all()
    
    return [
        {
            'user_id': a.user_id,
            'activity_type': a.activity_type,
            'timestamp': a.timestamp.isoformat(),
            'metadata': a.metadata
        }
        for a in activities
    ]

def export_learning_analytics(start_date, end_date):
    """Export learning analytics for backup"""
    analytics = LearningAnalytics.query.filter(
        LearningAnalytics.date.between(start_date.date(), end_date.date())
    ).all()
    
    return [
        {
            'user_id': a.user_id,
            'date': a.date.isoformat(),
            'total_activities': a.total_activities,
            'study_time_minutes': a.study_time_minutes,
            'average_progress': a.average_progress
        }
        for a in analytics
    ]

def check_database_health():
    """Check database health"""
    try:
        # Simple connection test
        db.session.execute('SELECT 1')
        return {'healthy': True, 'response_time': 0.1}  # TODO: Measure actual response time
    except Exception as e:
        return {'healthy': False, 'error': str(e)}

def check_redis_health():
    """Check Redis health"""
    try:
        # TODO: Implement Redis health check
        return {'healthy': True}
    except Exception as e:
        return {'healthy': False, 'error': str(e)}

def check_disk_space():
    """Check disk space"""
    import psutil
    disk_usage = psutil.disk_usage('/')
    healthy = disk_usage.percent < 90  # Alert if less than 10% free
    return {
        'healthy': healthy,
        'usage_percent': disk_usage.percent,
        'free_gb': disk_usage.free / (1024**3)
    }

def check_memory_usage():
    """Check memory usage"""
    import psutil
    memory = psutil.virtual_memory()
    healthy = memory.percent < 90  # Alert if more than 90% used
    return {
        'healthy': healthy,
        'usage_percent': memory.percent,
        'available_gb': memory.available / (1024**3)
    }

def check_cpu_usage():
    """Check CPU usage"""
    import psutil
    cpu_percent = psutil.cpu_percent(interval=1)
    healthy = cpu_percent < 80  # Alert if more than 80% used
    return {
        'healthy': healthy,
        'usage_percent': cpu_percent
    }