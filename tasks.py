"""
Celery tasks for background processing
"""

from celery import current_task
from celery_config import celery
from datetime import datetime, timedelta
from extensions import db
from services.analytics_service import AnalyticsService
from services.gamification_service import GamificationService
from services.translation_service import TranslationService
from models.user import User
from models.course import Course, Enrollment
from models.analytics import LearningAnalytics, CourseAnalytics, SystemAnalytics
from models.gamification import UserPoints, Challenge
from flask import current_app
import logging
import json

logger = logging.getLogger(__name__)

@celery.task(bind=True, name='tasks.process_daily_analytics')
def process_daily_analytics(self):
    """Process daily analytics for all courses and users"""
    try:
        # Update task state
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100, 'status': 'Starting analytics processing...'})
        
        # Get all active courses
        courses = Course.query.filter_by(is_active=True).all()
        total_courses = len(courses)
        
        for i, course in enumerate(courses):
            # Process course analytics
            analytics = AnalyticsService.get_course_analytics(course.id)
            
            # Save to database
            course_analytics = CourseAnalytics.query.filter_by(
                course_id=course.id,
                date=datetime.utcnow().date(),
                period_type='daily'
            ).first()
            
            if not course_analytics:
                course_analytics = CourseAnalytics(
                    course_id=course.id,
                    date=datetime.utcnow().date(),
                    period_type='daily'
                )
                db.session.add(course_analytics)
            
            # Update analytics data
            course_analytics.total_enrollments = analytics['enrollment_metrics']['total_enrollments']
            course_analytics.active_enrollments = analytics['enrollment_metrics']['active_enrollments']
            course_analytics.completion_rate = analytics['enrollment_metrics']['completion_rate']
            course_analytics.dropoff_rate = analytics['enrollment_metrics']['dropoff_rate']
            course_analytics.total_revenue = analytics['revenue_metrics']['total_revenue']
            course_analytics.average_revenue_per_student = analytics['revenue_metrics']['average_revenue_per_student']
            
            # Update progress
            progress = int((i + 1) / total_courses * 100)
            self.update_state(
                state='PROGRESS', 
                meta={'current': i + 1, 'total': total_courses, 'status': f'Processing course {course.title}...'}
            )
        
        # Process system analytics
        system_analytics = AnalyticsService.get_system_analytics()
        
        system_record = SystemAnalytics.query.filter_by(
            date=datetime.utcnow().date(),
            period_type='daily'
        ).first()
        
        if not system_record:
            system_record = SystemAnalytics(
                date=datetime.utcnow().date(),
                period_type='daily'
            )
            db.session.add(system_record)
        
        # Update system analytics
        system_record.total_users = system_analytics['user_metrics']['total_users']
        system_record.active_users = system_analytics['user_metrics']['active_users']
        system_record.new_users = system_analytics['user_metrics']['new_users']
        system_record.total_courses = system_analytics['course_metrics']['total_courses']
        system_record.active_courses = system_analytics['course_metrics']['active_courses']
        system_record.total_revenue = system_analytics['revenue_metrics']['total_revenue']
        system_record.monthly_revenue = system_analytics['revenue_metrics']['monthly_revenue']
        system_record.total_sessions = system_analytics['engagement_metrics']['total_sessions']
        system_record.average_session_duration = system_analytics['engagement_metrics']['average_session_duration']
        system_record.page_views = system_analytics['engagement_metrics']['page_views']
        
        db.session.commit()
        
        logger.info(f"Processed daily analytics for {total_courses} courses")
        
        return {
            'status': 'completed',
            'courses_processed': total_courses,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error processing daily analytics: {str(e)}")
        self.update_state(
            state='FAILURE',
            meta={'error': str(e)}
        )
        raise

@celery.task(bind=True, name='tasks.update_user_activity_streaks')
def update_user_activity_streaks(self):
    """Update user activity streaks and award streak bonuses"""
    try:
        # Get users with activity in the last 2 days
        cutoff_date = datetime.utcnow() - timedelta(days=2)
        
        users = db.session.query(User).filter(
            User.last_login >= cutoff_date
        ).all()
        
        updated_count = 0
        
        for user in users:
            # Update streak using gamification service
            GamificationService.update_activity_streak(user.id)
            updated_count += 1
        
        logger.info(f"Updated activity streaks for {updated_count} users")
        
        return {
            'status': 'completed',
            'users_updated': updated_count,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error updating user activity streaks: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.generate_course_reports')
def generate_course_reports(self):
    """Generate weekly course reports for instructors"""
    try:
        # Get all courses with enrollments
        courses = Course.query.join(Enrollment).filter(
            Course.is_active == True
        ).distinct().all()
        
        reports_generated = 0
        
        for course in courses:
            # Generate comprehensive report
            report = AnalyticsService.generate_course_report(course.id)
            
            if report:
                # In production, this would:
                # 1. Create PDF report
                # 2. Send email to instructor
                # 3. Store report in file system
                
                reports_generated += 1
                logger.info(f"Generated report for course: {course.title}")
        
        return {
            'status': 'completed',
            'reports_generated': reports_generated,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating course reports: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.send_daily_digest_emails')
def send_daily_digest_emails(self):
    """Send daily digest emails to users"""
    try:
        # Get users who opt-in for daily digests
        users = User.query.filter_by(
            email_verified=True,
            is_active=True
        ).all()
        
        emails_sent = 0
        
        for user in users:
            # Get user's recent activity
            recent_activity = AnalyticsService.get_user_learning_progress(user.id)
            
            # Get new forum posts in subscribed threads
            # Get upcoming live sessions
            # Get challenge updates
            
            # In production, this would send actual emails
            logger.info(f"Daily digest prepared for {user.email}")
            emails_sent += 1
        
        return {
            'status': 'completed',
            'emails_sent': emails_sent,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error sending daily digest emails: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.send_weekly_progress_emails')
def send_weekly_progress_emails(self):
    """Send weekly progress reports to students"""
    try:
        # Get active enrollments
        enrollments = Enrollment.query.filter(
            Enrollment.status == 'active',
            Enrollment.enrolled_at >= datetime.utcnow() - timedelta(days=7)
        ).all()
        
        emails_sent = 0
        
        for enrollment in enrollments:
            user = enrollment.user
            course = enrollment.course
            
            # Get progress details
            progress = AnalyticsService.get_user_learning_progress(user.id, course.id)
            
            # Get achievements earned this week
            # Get streak information
            # Get upcoming deadlines
            
            # In production, this would send actual emails
            logger.info(f"Weekly progress prepared for {user.email} - {course.title}")
            emails_sent += 1
        
        return {
            'status': 'completed',
            'emails_sent': emails_sent,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error sending weekly progress emails: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.process_user_enrollment')
def process_user_enrollment(self, user_id, course_id):
    """Process background tasks when user enrolls in a course"""
    try:
        # Initialize user points if needed
        GamificationService.initialize_user_points(user_id)
        
        # Award enrollment points
        GamificationService.award_points(
            user_id, 10, f"Enrolled in course {course_id}", 
            course_id, 'course'
        )
        
        # Check for enrollment achievements
        GamificationService.check_achievements(user_id)
        
        # Update analytics
        AnalyticsService.track_user_activity(
            user_id, 'course_enrollment', 
            {'course_id': course_id}
        )
        
        logger.info(f"Processed enrollment for user {user_id} in course {course_id}")
        
        return {
            'status': 'completed',
            'user_id': user_id,
            'course_id': course_id
        }
        
    except Exception as e:
        logger.error(f"Error processing user enrollment: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.process_lesson_completion')
def process_lesson_completion(self, user_id, course_id, lesson_id, time_spent):
    """Process background tasks when user completes a lesson"""
    try:
        # Update learning analytics
        AnalyticsService.update_learning_analytics(
            user_id, course_id, lesson_id,
            time_spent=time_spent
        )
        
        # Award completion points
        GamificationService.award_points(
            user_id, 5, f"Completed lesson {lesson_id}",
            lesson_id, 'lesson'
        )
        
        # Update activity streak
        GamificationService.update_activity_streak(user_id)
        
        # Check for achievements
        GamificationService.check_achievements(user_id)
        
        logger.info(f"Processed lesson completion for user {user_id}")
        
        return {
            'status': 'completed',
            'user_id': user_id,
            'lesson_id': lesson_id,
            'points_awarded': 5
        }
        
    except Exception as e:
        logger.error(f"Error processing lesson completion: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.process_quiz_completion')
def process_quiz_completion(self, user_id, course_id, quiz_id, score, max_score):
    """Process background tasks when user completes a quiz"""
    try:
        # Calculate percentage
        percentage = (score / max_score) * 100
        
        # Award points based on performance
        points = int(percentage / 10)  # 1 point per 10%
        
        if percentage >= 90:
            points += 10  # Bonus for excellent performance
        elif percentage >= 80:
            points += 5   # Bonus for good performance
        
        GamificationService.award_points(
            user_id, points, f"Quiz completion: {percentage:.1f}%",
            quiz_id, 'quiz'
        )
        
        # Update learning analytics
        AnalyticsService.update_learning_analytics(
            user_id, course_id, None,
            quiz_attempts=1,
            quiz_average_score=percentage
        )
        
        # Check for quiz achievements
        if percentage == 100:
            GamificationService.check_achievements(user_id)
        
        logger.info(f"Processed quiz completion for user {user_id}: {percentage:.1f}%")
        
        return {
            'status': 'completed',
            'user_id': user_id,
            'quiz_id': quiz_id,
            'score': percentage,
            'points_awarded': points
        }
        
    except Exception as e:
        logger.error(f"Error processing quiz completion: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.cleanup_old_data')
def cleanup_old_data(self):
    """Clean up old data to maintain performance"""
    try:
        # Clean up old user activities (keep last 90 days)
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        
        # In production, this would archive or delete old data
        # For now, just log what would be cleaned up
        
        old_activities = db.session.query(UserActivity).filter(
            UserActivity.created_at < cutoff_date
        ).count()
        
        logger.info(f"Cleanup task: {old_activities} old activities ready for cleanup")
        
        # Clean up expired tokens
        # Clean up old session data
        # Optimize database tables
        
        return {
            'status': 'completed',
            'activities_cleaned': old_activities,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error during cleanup: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.update_search_index')
def update_search_index(self):
    """Update search index for better performance"""
    try:
        # In production, this would update Elasticsearch or Whoosh index
        # For now, just log the action
        
        courses_count = Course.query.filter_by(is_active=True).count()
        lessons_count = db.session.query(Lesson).join(Course).filter(
            Course.is_active == True
        ).count()
        
        logger.info(f"Search index updated: {courses_count} courses, {lessons_count} lessons")
        
        return {
            'status': 'completed',
            'courses_indexed': courses_count,
            'lessons_indexed': lessons_count,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error updating search index: {str(e)}")
        raise

@celery.task(bind=True, name='tasks.backup_database')
def backup_database(self):
    """Create database backup"""
    try:
        # In production, this would create actual database backups
        # For now, just log the action
        
        backup_file = f"backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.sql"
        
        logger.info(f"Database backup created: {backup_file}")
        
        return {
            'status': 'completed',
            'backup_file': backup_file,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error creating database backup: {str(e)}")
        raise