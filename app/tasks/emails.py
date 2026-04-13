"""
Email Tasks - Background email processing
"""

from celery import current_task
from app.celery_config import celery
from app.services.email_service import email_service
from app.models.user import User
from app.models.live_session import LiveSession
from app.models.forum import ForumThread, ForumPost
from app.models.gamification import Achievement, UserAchievement
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def send_daily_analytics_reports(self):
    """Send daily analytics reports to users"""
    try:
        logger.info("Starting daily analytics reports")
        
        # Get users who subscribed to daily reports
        users = User.query.filter_by(email_notifications=True).all()
        
        sent_count = 0
        total_users = len(users)
        
        for user in users:
            try:
                # Check if user wants daily reports
                if user.email_frequency == 'daily':
                    # Generate daily report data
                    report_data = generate_daily_report_data(user.id)
                    
                    # Send email
                    email_service.send_analytics_report(
                        user.email,
                        user.name,
                        report_data
                    )
                    
                    sent_count += 1
                    
                    # Update progress
                    if sent_count % 10 == 0:
                        self.update_state(
                            state='PROGRESS',
                            meta={'current': sent_count, 'total': total_users, 'status': f'Sent {sent_count} reports'}
                        )
            
            except Exception as e:
                logger.error(f"Error sending daily report to user {user.id}: {str(e)}")
                continue
        
        logger.info(f"Sent {sent_count} daily analytics reports")
        return {'status': 'completed', 'sent_count': sent_count}
        
    except Exception as e:
        logger.error(f"Error in daily analytics reports: {str(e)}")
        raise

@celery.task(bind=True)
def send_weekly_analytics_reports(self):
    """Send weekly analytics reports to users"""
    try:
        logger.info("Starting weekly analytics reports")
        
        # Get users who subscribed to weekly reports
        users = User.query.filter(
            User.email_notifications == True,
            User.email_frequency.in_(['weekly', 'daily'])
        ).all()
        
        sent_count = 0
        
        for user in users:
            try:
                # Generate weekly report data
                report_data = generate_weekly_report_data(user.id)
                
                # Send email
                email_service.send_weekly_analytics_report(
                    user.email,
                    user.name,
                    report_data
                )
                
                sent_count += 1
            
            except Exception as e:
                logger.error(f"Error sending weekly report to user {user.id}: {str(e)}")
                continue
        
        logger.info(f"Sent {sent_count} weekly analytics reports")
        return {'status': 'completed', 'sent_count': sent_count}
        
    except Exception as e:
        logger.error(f"Error in weekly analytics reports: {str(e)}")
        raise

@celery.task
def send_live_session_reminders():
    """Send reminders for upcoming live sessions"""
    try:
        logger.info("Checking for live session reminders")
        
        now = datetime.utcnow()
        
        # Send 1 hour reminders
        one_hour_from_now = now + timedelta(hours=1)
        upcoming_sessions = LiveSession.query.filter(
            LiveSession.scheduled_start.between(now, one_hour_from_now),
            LiveSession.is_active == True
        ).all()
        
        for session in upcoming_sessions:
            # Get all enrolled users
            enrolled_users = get_enrolled_users(session.id)
            
            for user in enrolled_users:
                if user.email_notifications:
                    email_service.send_live_session_reminder(
                        user.email,
                        user.name,
                        session,
                        reminder_type='starting_soon'
                    )
        
        # Send daily reminders for sessions today
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        
        today_sessions = LiveSession.query.filter(
            LiveSession.scheduled_start.between(today_start, today_end),
            LiveSession.is_active == True
        ).all()
        
        for session in today_sessions:
            enrolled_users = get_enrolled_users(session.id)
            
            for user in enrolled_users:
                if user.email_notifications and user.email_frequency in ['daily', 'weekly']:
                    email_service.send_live_session_reminder(
                        user.email,
                        user.name,
                        session,
                        reminder_type='daily'
                    )
        
        logger.info(f"Sent reminders for {len(upcoming_sessions + today_sessions)} sessions")
        
    except Exception as e:
        logger.error(f"Error sending live session reminders: {str(e)}")

@celery.task
def send_forum_notifications():
    """Send forum activity notifications"""
    try:
        logger.info("Checking for forum notifications")
        
        # Check for new posts in subscribed threads
        recent_time = datetime.utcnow() - timedelta(hours=1)
        recent_posts = ForumPost.query.filter(
            ForumPost.created_at >= recent_time
        ).all()
        
        for post in recent_posts:
            # Get users subscribed to this thread
            thread = ForumThread.query.get(post.thread_id)
            subscribed_users = get_thread_subscribers(thread.id)
            
            for user in subscribed_users:
                if user.id != post.user_id and user.email_notifications:
                    email_service.send_forum_notification(
                        user.email,
                        user.name,
                        thread,
                        post,
                        notification_type='new_reply'
                    )
        
        # Check for new threads in subscribed categories
        recent_threads = ForumThread.query.filter(
            ForumThread.created_at >= recent_time
        ).all()
        
        for thread in recent_threads:
            category_subscribers = get_category_subscribers(thread.category_id)
            
            for user in category_subscribers:
                if user.id != thread.user_id and user.email_notifications:
                    email_service.send_forum_notification(
                        user.email,
                        user.name,
                        thread,
                        None,
                        notification_type='new_thread'
                    )
        
        logger.info(f"Processed {len(recent_posts + recent_threads)} forum notifications")
        
    except Exception as e:
        logger.error(f"Error sending forum notifications: {str(e)}")

@celery.task
def send_achievement_notifications():
    """Send notifications for newly unlocked achievements"""
    try:
        logger.info("Checking for new achievements")
        
        # Get recent achievements (last hour)
        recent_time = datetime.utcnow() - timedelta(hours=1)
        recent_achievements = UserAchievement.query.filter(
            UserAchievement.unlocked_at >= recent_time,
            UserAchievement.notified == False
        ).all()
        
        for user_achievement in recent_achievements:
            user = User.query.get(user_achievement.user_id)
            achievement = Achievement.query.get(user_achievement.achievement_id)
            
            if user and user.email_notifications:
                email_service.send_achievement_notification(
                    user.email,
                    user.name,
                    achievement
                )
                
                # Mark as notified
                user_achievement.notified = True
        
        db.session.commit()
        logger.info(f"Sent {len(recent_achievements)} achievement notifications")
        
    except Exception as e:
        logger.error(f"Error sending achievement notifications: {str(e)}")
        db.session.rollback()

@celery.task
def send_welcome_email(user_id):
    """Send welcome email to new users"""
    try:
        user = User.query.get(user_id)
        if user:
            email_service.send_welcome_email(user.email, user.name)
            logger.info(f"Sent welcome email to user {user_id}")
        
    except Exception as e:
        logger.error(f"Error sending welcome email to user {user_id}: {str(e)}")

@celery.task
def send_password_reset_email(user_id, reset_token):
    """Send password reset email"""
    try:
        user = User.query.get(user_id)
        if user:
            email_service.send_password_reset_email(
                user.email,
                user.name,
                reset_token
            )
            logger.info(f"Sent password reset email to user {user_id}")
        
    except Exception as e:
        logger.error(f"Error sending password reset email to user {user_id}: {str(e)}")

@celery.task
def send_email_verification(user_id, verification_token):
    """Send email verification"""
    try:
        user = User.query.get(user_id)
        if user:
            email_service.send_email_verification(
                user.email,
                user.name,
                verification_token
            )
            logger.info(f"Sent verification email to user {user_id}")
        
    except Exception as e:
        logger.error(f"Error sending verification email to user {user_id}: {str(e)}")

# Helper functions
def get_enrolled_users(session_id):
    """Get users enrolled in a live session"""
    # TODO: Implement enrollment logic
    return User.query.limit(10).all()  # Placeholder

def get_thread_subscribers(thread_id):
    """Get users subscribed to a thread"""
    # TODO: Implement thread subscription logic
    return User.query.limit(5).all()  # Placeholder

def get_category_subscribers(category_id):
    """Get users subscribed to a category"""
    # TODO: Implement category subscription logic
    return User.query.limit(5).all()  # Placeholder

def generate_daily_report_data(user_id):
    """Generate daily report data for a user"""
    # TODO: Implement daily report generation
    return {
        'period': 'Today',
        'total_users': 0,
        'active_users': 0,
        'completion_rate': 0,
        'engagement_score': 0
    }

def generate_weekly_report_data(user_id):
    """Generate weekly report data for a user"""
    # TODO: Implement weekly report generation
    return {
        'period': 'This Week',
        'total_users': 0,
        'active_users': 0,
        'completion_rate': 0,
        'engagement_score': 0
    }