"""
Analytics Tasks - Background processing for analytics data
"""

from celery import current_task
from app.celery_config import celery
from app.services.analytics_service import analytics_service
from app.models.analytics import LearningAnalytics, ActivityAnalytics, CourseAnalytics
from app.models.user import User
from app.models.course import Course, Enrollment
from app import db
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def process_daily_analytics(self):
    """Process daily analytics data"""
    try:
        logger.info("Starting daily analytics processing")
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100, 'status': 'Starting daily analytics'})
        
        # Process user activity data
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=1)
        
        # Get all users who were active yesterday
        active_users = db.session.query(ActivityAnalytics.user_id).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).distinct().all()
        
        total_users = len(active_users)
        processed = 0
        
        for user_id, in active_users:
            # Process individual user analytics
            process_user_analytics.delay(user_id, start_date, end_date)
            processed += 1
            
            # Update progress
            if processed % 10 == 0:
                self.update_state(
                    state='PROGRESS', 
                    meta={'current': processed, 'total': total_users, 'status': f'Processed {processed} users'}
                )
        
        # Process course analytics
        courses = Course.query.all()
        for course in courses:
            process_course_analytics.delay(course.id, start_date, end_date)
        
        # Generate daily summary
        generate_daily_summary.delay(start_date, end_date)
        
        logger.info(f"Completed daily analytics processing for {total_users} users")
        return {'status': 'completed', 'processed_users': total_users}
        
    except Exception as e:
        logger.error(f"Error in daily analytics processing: {str(e)}")
        self.update_state(
            state='FAILURE',
            meta={'error': str(e)}
        )
        raise

@celery.task
def process_user_analytics(user_id, start_date, end_date):
    """Process analytics for a specific user"""
    try:
        # Get user's activities in the date range
        activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.user_id == user_id,
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).all()
        
        if not activities:
            return
        
        # Calculate metrics
        total_activities = len(activities)
        login_count = len([a for a in activities if a.activity_type == 'login'])
        course_views = len([a for a in activities if a.activity_type == 'course_view'])
        lesson_completions = len([a for a in activities if a.activity_type == 'lesson_complete'])
        
        # Get learning progress
        enrollments = Enrollment.query.filter_by(user_id=user_id).all()
        total_courses = len(enrollments)
        completed_courses = len([e for e in enrollments if e.progress >= 100])
        avg_progress = sum(e.progress for e in enrollments) / total_courses if total_courses > 0 else 0
        
        # Store learning analytics
        analytics = LearningAnalytics(
            user_id=user_id,
            date=start_date.date(),
            total_activities=total_activities,
            login_count=login_count,
            course_views=course_views,
            lesson_completions=lesson_completions,
            total_courses_enrolled=total_courses,
            courses_completed=completed_courses,
            average_progress=avg_progress,
            study_time_minutes=calculate_study_time(activities)
        )
        
        db.session.add(analytics)
        db.session.commit()
        
        logger.info(f"Processed analytics for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error processing user {user_id} analytics: {str(e)}")
        db.session.rollback()

@celery.task
def process_course_analytics(course_id, start_date, end_date):
    """Process analytics for a specific course"""
    try:
        # Get course activities
        activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.course_id == course_id,
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).all()
        
        # Get enrollment data
        enrollments = Enrollment.query.filter_by(course_id=course_id).all()
        total_enrollments = len(enrollments)
        active_enrollments = len([e for e in enrollments if e.last_activity and e.last_activity >= start_date])
        completed_enrollments = len([e for e in enrollments if e.progress >= 100])
        
        # Calculate engagement metrics
        unique_users = len(set(a.user_id for a in activities))
        total_activities = len(activities)
        avg_progress = sum(e.progress for e in enrollments) / total_enrollments if total_enrollments > 0 else 0
        
        # Store course analytics
        analytics = CourseAnalytics(
            course_id=course_id,
            date=start_date.date(),
            total_enrollments=total_enrollments,
            active_enrollments=active_enrollments,
            completed_enrollments=completed_enrollments,
            unique_active_users=unique_users,
            total_activities=total_activities,
            average_progress=avg_progress,
            completion_rate=(completed_enrollments / total_enrollments * 100) if total_enrollments > 0 else 0
        )
        
        db.session.add(analytics)
        db.session.commit()
        
        logger.info(f"Processed analytics for course {course_id}")
        
    except Exception as e:
        logger.error(f"Error processing course {course_id} analytics: {str(e)}")
        db.session.rollback()

@celery.task
def generate_daily_summary(start_date, end_date):
    """Generate daily analytics summary"""
    try:
        # Get summary metrics
        total_users = User.query.count()
        active_users = db.session.query(ActivityAnalytics.user_id).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).distinct().count()
        
        new_users = User.query.filter(
            User.created_at.between(start_date, end_date)
        ).count()
        
        total_courses = Course.query.count()
        total_enrollments = Enrollment.query.filter(
            Enrollment.enrolled_at.between(start_date, end_date)
        ).count()
        
        # Store summary (could be sent to dashboard or reporting system)
        summary = {
            'date': start_date.date().isoformat(),
            'total_users': total_users,
            'active_users': active_users,
            'new_users': new_users,
            'total_courses': total_courses,
            'new_enrollments': total_enrollments,
            'engagement_rate': (active_users / total_users * 100) if total_users > 0 else 0
        }
        
        logger.info(f"Generated daily summary: {summary}")
        return summary
        
    except Exception as e:
        logger.error(f"Error generating daily summary: {str(e)}")

@celery.task(bind=True)
def process_weekly_analytics(self):
    """Process weekly analytics data"""
    try:
        logger.info("Starting weekly analytics processing")
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=7)
        
        # Process weekly aggregations
        weekly_data = analytics_service.get_weekly_aggregations(start_date, end_date)
        
        # Store weekly analytics
        # TODO: Implement weekly analytics storage
        
        logger.info("Completed weekly analytics processing")
        return {'status': 'completed', 'data': weekly_data}
        
    except Exception as e:
        logger.error(f"Error in weekly analytics processing: {str(e)}")
        raise

@celery.task(bind=True)
def process_monthly_analytics(self):
    """Process monthly analytics data"""
    try:
        logger.info("Starting monthly analytics processing")
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        
        # Process monthly aggregations
        monthly_data = analytics_service.get_monthly_aggregations(start_date, end_date)
        
        # Store monthly analytics
        # TODO: Implement monthly analytics storage
        
        logger.info("Completed monthly analytics processing")
        return {'status': 'completed', 'data': monthly_data}
        
    except Exception as e:
        logger.error(f"Error in monthly analytics processing: {str(e)}")
        raise

@celery.task
def update_user_engagement():
    """Update user engagement scores in real-time"""
    try:
        # Get recent activities
        recent_time = datetime.utcnow() - timedelta(hours=1)
        recent_activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp >= recent_time
        ).all()
        
        # Update engagement scores for active users
        user_scores = {}
        for activity in recent_activities:
            if activity.user_id not in user_scores:
                user_scores[activity.user_id] = 0
            user_scores[activity.user_id] += get_activity_weight(activity.activity_type)
        
        # Update user engagement scores in database
        for user_id, score in user_scores.items():
            user = User.query.get(user_id)
            if user:
                user.engagement_score = min(user.engagement_score + score, 100)
        
        db.session.commit()
        logger.info(f"Updated engagement scores for {len(user_scores)} users")
        
    except Exception as e:
        logger.error(f"Error updating user engagement: {str(e)}")
        db.session.rollback()

@celery.task
def update_content_recommendations():
    """Update content recommendations based on user behavior"""
    try:
        # Get all users with activity
        users_with_activity = db.session.query(ActivityAnalytics.user_id).distinct().all()
        
        for user_id, in users_with_activity:
            # Generate recommendations for each user
            recommendations = generate_user_recommendations(user_id)
            
            # Store recommendations (could be in a separate recommendations table)
            # TODO: Implement recommendation storage
        
        logger.info(f"Updated recommendations for {len(users_with_activity)} users")
        
    except Exception as e:
        logger.error(f"Error updating content recommendations: {str(e)}")

def calculate_study_time(activities):
    """Calculate total study time from activities"""
    # Simple calculation - could be enhanced with actual session tracking
    return len(activities) * 5  # Assume 5 minutes per activity

def get_activity_weight(activity_type):
    """Get weight for different activity types"""
    weights = {
        'login': 1,
        'course_view': 2,
        'lesson_complete': 5,
        'quiz_attempt': 3,
        'forum_post': 4,
        'achievement': 6
    }
    return weights.get(activity_type, 1)

def generate_user_recommendations(user_id):
    """Generate personalized content recommendations for a user"""
    # TODO: Implement recommendation algorithm
    # This could use collaborative filtering, content-based filtering, or ML models
    return []