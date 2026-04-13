from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_
from models.analytics import LearningAnalytics, UserActivity, CourseAnalytics, SystemAnalytics
from models.user import User
from models.course import Course, Enrollment, LessonProgress
from models.payment import Payment
from extensions import db
import json

class AnalyticsService:
    
    @staticmethod
    def track_user_activity(user_id, activity_type, activity_data=None, request=None):
        """Track user activity for analytics"""
        activity = UserActivity(
            user_id=user_id,
            activity_type=activity_type,
            activity_data=json.dumps(activity_data) if activity_data else None,
            ip_address=request.remote_addr if request else None,
            user_agent=request.headers.get('User-Agent') if request else None,
            session_id=request.session.get('session_id') if request else None
        )
        
        db.session.add(activity)
        db.session.commit()
        
        return activity
    
    @staticmethod
    def update_learning_analytics(user_id, course_id, lesson_id=None, **metrics):
        """Update learning analytics for a user"""
        today = datetime.utcnow().date()
        
        # Find existing analytics record or create new one
        analytics = LearningAnalytics.query.filter_by(
            user_id=user_id,
            course_id=course_id,
            lesson_id=lesson_id,
            date=today
        ).first()
        
        if not analytics:
            analytics = LearningAnalytics(
                user_id=user_id,
                course_id=course_id,
                lesson_id=lesson_id,
                date=today
            )
            db.session.add(analytics)
        
        # Update metrics
        for key, value in metrics.items():
            if hasattr(analytics, key):
                setattr(analytics, key, value)
        
        # Calculate engagement score based on activity
        analytics.engagement_score = AnalyticsService._calculate_engagement_score(analytics)
        
        db.session.commit()
        return analytics
    
    @staticmethod
    def _calculate_engagement_score(analytics):
        """Calculate engagement score based on various factors"""
        score = 0
        
        # Time spent (max 30 points)
        if analytics.time_spent > 3600:  # More than 1 hour
            score += 30
        elif analytics.time_spent > 1800:  # 30 minutes to 1 hour
            score += 20
        elif analytics.time_spent > 600:  # 10 to 30 minutes
            score += 10
        
        # Completion rate (max 25 points)
        score += min(analytics.completion_rate * 0.25, 25)
        
        # Quiz performance (max 25 points)
        if analytics.quiz_attempts > 0:
            score += min(analytics.quiz_average_score * 0.05, 25)
        
        # Assignment submissions (max 20 points)
        score += min(analytics.assignment_submissions * 4, 20)
        
        return min(score, 100)
    
    @staticmethod
    def get_user_learning_progress(user_id, course_id=None):
        """Get learning progress analytics for a user"""
        query = LearningAnalytics.query.filter_by(user_id=user_id)
        
        if course_id:
            query = query.filter_by(course_id=course_id)
        
        analytics = query.order_by(LearningAnalytics.date.desc()).all()
        
        # Calculate aggregates
        total_time = sum(a.time_spent for a in analytics)
        avg_completion = sum(a.completion_rate for a in analytics) / len(analytics) if analytics else 0
        avg_engagement = sum(a.engagement_score for a in analytics) / len(analytics) if analytics else 0
        
        return {
            'analytics': [a.to_dict() for a in analytics],
            'summary': {
                'total_time_spent': total_time,
                'average_completion_rate': avg_completion,
                'average_engagement_score': avg_engagement,
                'total_sessions': len(analytics)
            }
        }
    
    @staticmethod
    def get_course_analytics(course_id, period='daily', days=30):
        """Get comprehensive analytics for a course"""
        start_date = datetime.utcnow().date() - timedelta(days=days)
        
        # Get enrollment data
        total_enrollments = Enrollment.query.filter_by(course_id=course_id).count()
        active_enrollments = db.session.query(Enrollment).filter(
            and_(
                Enrollment.course_id == course_id,
                or_(
                    Enrollment.completed_at == None,
                    Enrollment.completed_at > datetime.utcnow() - timedelta(days=30)
                )
            )
        ).count()
        
        # Get completion data
        completed_enrollments = Enrollment.query.filter_by(
            course_id=course_id,
            status='completed'
        ).count()
        
        completion_rate = (completed_enrollments / total_enrollments * 100) if total_enrollments > 0 else 0
        
        # Get revenue data
        payments = Payment.query.filter_by(course_id=course_id, status='completed').all()
        total_revenue = sum(p.amount for p in payments)
        avg_revenue_per_student = total_revenue / total_enrollments if total_enrollments > 0 else 0
        
        # Get learning analytics
        learning_data = LearningAnalytics.query.filter_by(course_id=course_id).all()
        
        avg_lesson_completion = 0
        avg_quiz_score = 0
        avg_time_to_complete = 0
        
        if learning_data:
            avg_lesson_completion = sum(a.completion_rate for a in learning_data) / len(learning_data)
            quiz_scores = [a.quiz_average_score for a in learning_data if a.quiz_average_score > 0]
            avg_quiz_score = sum(quiz_scores) / len(quiz_scores) if quiz_scores else 0
        
        # Calculate average time to complete
        completed_enrollments_with_time = Enrollment.query.filter(
            and_(
                Enrollment.course_id == course_id,
                Enrollment.completed_at != None,
                Enrollment.created_at != None
            )
        ).all()
        
        if completed_enrollments_with_time:
            completion_times = [
                (e.completed_at - e.created_at).days 
                for e in completed_enrollments_with_time
            ]
            avg_time_to_complete = sum(completion_times) / len(completion_times)
        
        return {
            'enrollment_metrics': {
                'total_enrollments': total_enrollments,
                'active_enrollments': active_enrollments,
                'completion_rate': completion_rate,
                'dropoff_rate': 100 - completion_rate
            },
            'revenue_metrics': {
                'total_revenue': total_revenue,
                'average_revenue_per_student': avg_revenue_per_student
            },
            'engagement_metrics': {
                'average_lesson_completion': avg_lesson_completion,
                'average_quiz_score': avg_quiz_score,
                'average_time_to_complete': avg_time_to_complete
            },
            'daily_analytics': [a.to_dict() for a in CourseAnalytics.query.filter_by(
                course_id=course_id,
                period_type=period
            ).order_by(CourseAnalytics.date.desc()).limit(days).all()]
        }
    
    @staticmethod
    def get_system_analytics(period='daily', days=30):
        """Get system-wide analytics"""
        start_date = datetime.utcnow().date() - timedelta(days=days)
        
        # User metrics
        total_users = User.query.count()
        active_users = db.session.query(User).filter(
            User.last_login >= start_date
        ).count()
        new_users = db.session.query(User).filter(
            User.created_at >= start_date
        ).count()
        
        # Course metrics
        total_courses = Course.query.count()
        active_courses = db.session.query(Course).filter(
            Course.is_active == True
        ).count()
        
        # Revenue metrics
        payments = Payment.query.filter(
            and_(
                Payment.status == 'completed',
                Payment.created_at >= start_date
            )
        ).all()
        
        total_revenue = sum(p.amount for p in Payment.query.filter_by(status='completed').all())
        monthly_revenue = sum(p.amount for p in payments)
        
        # Activity metrics
        total_sessions = UserActivity.query.filter(
            UserActivity.created_at >= start_date
        ).count()
        
        page_views = UserActivity.query.filter(
            and_(
                UserActivity.created_at >= start_date,
                UserActivity.activity_type.in_(['lesson_view', 'course_view', 'page_view'])
            )
        ).count()
        
        # Calculate average session duration
        sessions = UserActivity.query.filter(
            UserActivity.created_at >= start_date
        ).all()
        
        avg_session_duration = 0
        if sessions:
            # Group by user and date to estimate session duration
            session_data = {}
            for session in sessions:
                key = f"{session.user_id}_{session.created_at.date()}"
                if key not in session_data:
                    session_data[key] = {'first': session.created_at, 'last': session.created_at}
                else:
                    session_data[key]['last'] = session.created_at
            
            durations = [
                (data['last'] - data['first']).total_seconds()
                for data in session_data.values()
            ]
            avg_session_duration = sum(durations) / len(durations) if durations else 0
        
        return {
            'user_metrics': {
                'total_users': total_users,
                'active_users': active_users,
                'new_users': new_users
            },
            'course_metrics': {
                'total_courses': total_courses,
                'active_courses': active_courses
            },
            'revenue_metrics': {
                'total_revenue': total_revenue,
                'monthly_revenue': monthly_revenue
            },
            'engagement_metrics': {
                'total_sessions': total_sessions,
                'average_session_duration': avg_session_duration,
                'page_views': page_views
            }
        }
    
    @staticmethod
    def generate_course_report(course_id, format='json'):
        """Generate comprehensive course report"""
        analytics = AnalyticsService.get_course_analytics(course_id)
        course = Course.query.get(course_id)
        
        if not course:
            return None
        
        report = {
            'course_info': {
                'id': course.id,
                'title': course.title,
                'instructor': course.instructor.username if course.instructor else 'N/A',
                'category': course.category,
                'price': course.price,
                'created_at': course.created_at.isoformat() if course.created_at else None
            },
            'analytics': analytics,
            'top_performers': AnalyticsService._get_top_performers(course_id),
            'at_risk_students': AnalyticsService._get_at_risk_students(course_id),
            'generated_at': datetime.utcnow().isoformat()
        }
        
        return report
    
    @staticmethod
    def _get_top_performers(course_id, limit=10):
        """Get top performing students in a course"""
        # This is a simplified version - in production you'd want more sophisticated logic
        analytics = db.session.query(
            LearningAnalytics.user_id,
            func.avg(LearningAnalytics.engagement_score).label('avg_engagement'),
            func.avg(LearningAnalytics.completion_rate).label('avg_completion'),
            func.sum(LearningAnalytics.time_spent).label('total_time')
        ).filter_by(
            course_id=course_id
        ).group_by(
            LearningAnalytics.user_id
        ).order_by(
            func.avg(LearningAnalytics.engagement_score).desc()
        ).limit(limit).all()
        
        performers = []
        for analytic in analytics:
            user = User.query.get(analytic.user_id)
            if user:
                performers.append({
                    'user_id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'avg_engagement_score': float(analytic.avg_engagement),
                    'avg_completion_rate': float(analytic.avg_completion),
                    'total_time_spent': int(analytic.total_time)
                })
        
        return performers
    
    @staticmethod
    def _get_at_risk_students(course_id, limit=10):
        """Get students at risk of dropping out"""
        # Students with low engagement or completion rates
        analytics = db.session.query(
            LearningAnalytics.user_id,
            func.avg(LearningAnalytics.engagement_score).label('avg_engagement'),
            func.avg(LearningAnalytics.completion_rate).label('avg_completion'),
            func.max(LearningAnalytics.date).label('last_activity')
        ).filter_by(
            course_id=course_id
        ).group_by(
            LearningAnalytics.user_id
        ).having(
            or_(
                func.avg(LearningAnalytics.engagement_score) < 30,
                func.avg(LearningAnalytics.completion_rate) < 25
            )
        ).order_by(
            func.avg(LearningAnalytics.engagement_score).asc()
        ).limit(limit).all()
        
        at_risk = []
        for analytic in analytics:
            user = User.query.get(analytic.user_id)
            if user:
                days_since_activity = (datetime.utcnow().date() - analytic.last_activity).days
                at_risk.append({
                    'user_id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'avg_engagement_score': float(analytic.avg_engagement),
                    'avg_completion_rate': float(analytic.avg_completion),
                    'days_since_last_activity': days_since_activity,
                    'risk_level': 'high' if days_since_activity > 7 else 'medium'
                })
        
        return at_risk