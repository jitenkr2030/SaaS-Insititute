"""
Analytics Service - Data processing and analytics for the dashboard
"""

from datetime import datetime, timedelta
from typing import Dict, List, Any
import pandas as pd
from sqlalchemy import func, and_
from app.models.analytics import LearningAnalytics, ActivityAnalytics, CourseAnalytics
from app.models.user import User
from app.models.course import Course, Enrollment
from app import db

class AnalyticsService:
    """Service for processing and providing analytics data"""
    
    def get_key_metrics(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Get key metrics for the dashboard"""
        
        # Total users
        total_users = User.query.count()
        
        # Active users (users with activity in the date range)
        active_users = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).distinct(ActivityAnalytics.user_id).count()
        
        # Total courses
        total_courses = Course.query.count()
        
        # Average completion rate
        completion_data = db.session.query(
            func.avg(Enrollment.progress).label('avg_progress')
        ).filter(Enrollment.progress > 0).first()
        
        completion_rate = int(completion_data.avg_progress) if completion_data.avg_progress else 0
        
        # Engagement score (weighted average of activities)
        engagement_score = self._calculate_engagement_score(start_date, end_date)
        
        # Revenue (placeholder - would come from payment data)
        revenue = 0  # TODO: Implement revenue calculation
        
        return {
            'total_users': total_users,
            'active_users': active_users,
            'total_courses': total_courses,
            'completion_rate': completion_rate,
            'engagement_score': round(engagement_score, 1),
            'revenue': revenue
        }
    
    def get_engagement_over_time(self, start_date: datetime, end_date: datetime) -> Dict[str, List]:
        """Get engagement data over time"""
        
        # Group activity by day
        daily_activity = db.session.query(
            func.date(ActivityAnalytics.timestamp).label('date'),
            func.count(ActivityAnalytics.id).label('count')
        ).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).group_by(func.date(ActivityAnalytics.timestamp)).all()
        
        # Fill in missing dates
        date_range = pd.date_range(start=start_date.date(), end=end_date.date())
        activity_dict = {str(date.date()): count for date, count in daily_activity}
        
        labels = []
        data = []
        
        for date in date_range:
            date_str = str(date.date())
            labels.append(date.strftime('%m/%d'))
            data.append(activity_dict.get(date_str, 0))
        
        return {
            'labels': labels,
            'data': data
        }
    
    def get_course_distribution(self) -> Dict[str, List]:
        """Get course distribution by category"""
        
        course_dist = db.session.query(
            Course.category,
            func.count(Course.id).label('count')
        ).group_by(Course.category).all()
        
        labels = [item.category for item in course_dist]
        data = [item.count for item in course_dist]
        
        return {
            'labels': labels,
            'data': data
        }
    
    def get_learning_progress(self, start_date: datetime, end_date: datetime) -> Dict[str, List]:
        """Get learning progress data"""
        
        # Get enrollments within date range
        progress_data = db.session.query(
            Course.title,
            func.count(Enrollment.id).label('total'),
            func.sum(func.case([(Enrollment.progress >= 100, 1)], else_=0)).label('completed'),
            func.sum(func.case([(Enrollment.progress > 0, Enrollment.progress)], else_=0)).label('total_progress')
        ).join(Enrollment).filter(
            Enrollment.enrolled_at.between(start_date, end_date)
        ).group_by(Course.title).limit(10).all()
        
        labels = []
        completed = []
        in_progress = []
        
        for title, total, completed_count, total_progress in progress_data:
            if total > 0:
                labels.append(title[:30] + '...' if len(title) > 30 else title)
                completed.append(completed_count)
                in_progress.append(total - completed_count)
        
        return {
            'labels': labels,
            'completed': completed,
            'in_progress': in_progress
        }
    
    def get_device_usage(self, start_date: datetime, end_date: datetime) -> Dict[str, List]:
        """Get device usage statistics"""
        
        device_data = db.session.query(
            ActivityAnalytics.device_type,
            func.count(ActivityAnalytics.id).label('count')
        ).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).group_by(ActivityAnalytics.device_type).all()
        
        labels = []
        data = []
        
        for device_type, count in device_data:
            if device_type:
                labels.append(device_type.title())
                data.append(count)
        
        return {
            'labels': labels,
            'data': data
        }
    
    def get_engagement_heatmap(self, start_date: datetime, end_date: datetime) -> List[List[int]]:
        """Generate engagement heatmap data (days vs hours)"""
        
        # Get activity by hour and day of week
        activity_by_hour = db.session.query(
            func.extract('dow', ActivityAnalytics.timestamp).label('day_of_week'),
            func.extract('hour', ActivityAnalytics.timestamp).label('hour'),
            func.count(ActivityAnalytics.id).label('count')
        ).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).group_by(
            func.extract('dow', ActivityAnalytics.timestamp),
            func.extract('hour', ActivityAnalytics.timestamp)
        ).all()
        
        # Initialize 7x24 grid (days x hours)
        heatmap_data = [[0] * 7 for _ in range(6)]  # 6 time slots, 7 days
        
        # Map hour to time slot
        hour_to_slot = {
            range(6, 10): 0,   # 6AM-9AM
            range(10, 14): 1,  # 9AM-12PM
            range(14, 18): 2,  # 12PM-3PM
            range(18, 22): 3,  # 3PM-6PM
            range(22, 24): 4,  # 6PM-9PM
            range(0, 6): 5     # 9PM-6AM
        }
        
        for day_of_week, hour, count in activity_by_hour:
            hour_int = int(hour)
            day_int = int(day_of_week)
            
            # Find time slot
            slot = None
            for hour_range, slot_idx in hour_to_slot.items():
                if hour_int in hour_range:
                    slot = slot_idx
                    break
            
            if slot is not None and 0 <= day_int < 7:
                heatmap_data[slot][day_int] = int(count)
        
        return heatmap_data
    
    def get_recent_activities(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent user activities"""
        
        activities = ActivityAnalytics.query.order_by(
            ActivityAnalytics.timestamp.desc()
        ).limit(limit).all()
        
        result = []
        for activity in activities:
            user = User.query.get(activity.user_id)
            result.append({
                'user': user.name if user else 'Unknown',
                'action': activity.activity_type,
                'timestamp': activity.timestamp.strftime('%Y-%m-%d %H:%M')
            })
        
        return result
    
    def get_top_performers(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get top performing users"""
        
        # Get users with highest completion rates and engagement
        performers = db.session.query(
            User.name,
            func.sum(Enrollment.progress).label('total_progress'),
            func.count(Enrollment.id).label('course_count')
        ).join(Enrollment).group_by(User.id).order_by(
            func.sum(Enrollment.progress).desc()
        ).limit(limit).all()
        
        result = []
        for name, progress, course_count in performers:
            # Calculate points (simplified scoring)
            points = int(progress * 10 + course_count * 100)
            result.append({
                'name': name,
                'points': points
            })
        
        return result
    
    def get_real_time_data(self) -> Dict[str, Any]:
        """Get real-time analytics data"""
        
        now = datetime.utcnow()
        hour_ago = now - timedelta(hours=1)
        
        # Active users in last hour
        active_users = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp >= hour_ago
        ).distinct(ActivityAnalytics.user_id).count()
        
        # Recent activities
        recent_activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp >= hour_ago
        ).count()
        
        # Popular courses right now
        popular_courses = db.session.query(
            Course.title,
            func.count(ActivityAnalytics.id).label('activity_count')
        ).join(ActivityAnalytics).filter(
            ActivityAnalytics.timestamp >= hour_ago
        ).group_by(Course.id).order_by(
            func.count(ActivityAnalytics.id).desc()
        ).limit(5).all()
        
        return {
            'active_users_now': active_users,
            'activities_last_hour': recent_activities,
            'popular_courses': [
                {'title': title, 'count': count}
                for title, count in popular_courses
            ],
            'timestamp': now.isoformat()
        }
    
    def get_user_analytics(self, user_id: int) -> Dict[str, Any]:
        """Get analytics for a specific user"""
        
        # Learning progress
        enrollments = Enrollment.query.filter_by(user_id=user_id).all()
        
        total_courses = len(enrollments)
        completed_courses = len([e for e in enrollments if e.progress >= 100])
        avg_progress = sum(e.progress for e in enrollments) / total_courses if total_courses > 0 else 0
        
        # Activity patterns
        activities = ActivityAnalytics.query.filter_by(user_id=user_id).all()
        
        # Learning streak
        streak = self._calculate_learning_streak(user_id)
        
        return {
            'total_courses': total_courses,
            'completed_courses': completed_courses,
            'avg_progress': round(avg_progress, 1),
            'learning_streak': streak,
            'total_activities': len(activities),
            'last_activity': activities[-1].timestamp.isoformat() if activities else None
        }
    
    def get_course_analytics(self, course_id: int) -> Dict[str, Any]:
        """Get analytics for a specific course"""
        
        course = Course.query.get(course_id)
        if not course:
            return {}
        
        enrollments = Enrollment.query.filter_by(course_id=course_id).all()
        
        total_enrollments = len(enrollments)
        completed = len([e for e in enrollments if e.progress >= 100])
        avg_progress = sum(e.progress for e in enrollments) / total_enrollments if total_enrollments > 0 else 0
        
        # Recent activity
        recent_activity = ActivityAnalytics.query.filter_by(
            course_id=course_id
        ).order_by(ActivityAnalytics.timestamp.desc()).limit(10).all()
        
        return {
            'course_title': course.title,
            'total_enrollments': total_enrollments,
            'completed': completed,
            'completion_rate': round((completed / total_enrollments * 100) if total_enrollments > 0 else 0, 1),
            'avg_progress': round(avg_progress, 1),
            'recent_activity_count': len(recent_activity)
        }
    
    def get_goals_analytics(self, user_id: int) -> Dict[str, Any]:
        """Get learning goals and achievements analytics"""
        
        # TODO: Implement goals analytics when goals model is available
        return {
            'goals_completed': 0,
            'goals_in_progress': 0,
            'achievement_count': 0,
            'next_milestone': None
        }
    
    def get_export_data(self, start_date: datetime, end_date: datetime) -> Dict[str, List[Dict]]:
        """Get data for export"""
        
        # User engagement data
        user_engagement = db.session.query(
            User.name,
            User.email,
            func.count(ActivityAnalytics.id).label('activity_count'),
            func.max(ActivityAnalytics.timestamp).label('last_activity')
        ).join(ActivityAnalytics).filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).group_by(User.id).all()
        
        # Course analytics
        course_analytics = db.session.query(
            Course.title,
            Course.category,
            func.count(Enrollment.id).label('enrollment_count'),
            func.avg(Enrollment.progress).label('avg_progress')
        ).join(Enrollment).group_by(Course.id).all()
        
        # Learning progress
        learning_progress = db.session.query(
            User.name,
            Course.title,
            Enrollment.progress,
            Enrollment.enrolled_at,
            Enrollment.completed_at
        ).join(User).join(Course).filter(
            Enrollment.enrolled_at.between(start_date, end_date)
        ).all()
        
        return {
            'user_engagement': [
                {
                    'name': row.name,
                    'email': row.email,
                    'activity_count': row.activity_count,
                    'last_activity': row.last_activity.isoformat() if row.last_activity else None
                }
                for row in user_engagement
            ],
            'course_analytics': [
                {
                    'title': row.title,
                    'category': row.category,
                    'enrollment_count': row.enrollment_count,
                    'avg_progress': float(row.avg_progress) if row.avg_progress else 0
                }
                for row in course_analytics
            ],
            'learning_progress': [
                {
                    'user_name': row.name,
                    'course_title': row.title,
                    'progress': row.progress,
                    'enrolled_at': row.enrolled_at.isoformat() if row.enrolled_at else None,
                    'completed_at': row.completed_at.isoformat() if row.completed_at else None
                }
                for row in learning_progress
            ]
        }
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get system performance metrics"""
        
        # TODO: Implement performance metrics
        return {
            'page_load_time': 0,
            'api_response_time': 0,
            'error_rate': 0,
            'uptime': 100
        }
    
    def get_completion_rates(self) -> Dict[str, Any]:
        """Get course completion rates"""
        
        completion_data = db.session.query(
            Course.category,
            func.count(Enrollment.id).label('total'),
            func.sum(func.case([(Enrollment.progress >= 100, 1)], else_=0)).label('completed')
        ).join(Course).join(Enrollment).group_by(Course.category).all()
        
        result = {}
        for category, total, completed in completion_data:
            result[category] = {
                'total': total,
                'completed': completed,
                'rate': (completed / total * 100) if total > 0 else 0
            }
        
        return result
    
    def _calculate_engagement_score(self, start_date: datetime, end_date: datetime) -> float:
        """Calculate overall engagement score"""
        
        # Get different types of activities
        activities = ActivityAnalytics.query.filter(
            ActivityAnalytics.timestamp.between(start_date, end_date)
        ).all()
        
        if not activities:
            return 0.0
        
        # Weight different activities
        weights = {
            'login': 1,
            'course_view': 2,
            'lesson_complete': 5,
            'quiz_attempt': 3,
            'forum_post': 4,
            'achievement': 6
        }
        
        total_score = 0
        for activity in activities:
            weight = weights.get(activity.activity_type, 1)
            total_score += weight
        
        # Normalize by number of active users and days
        active_users = len(set(a.user_id for a in activities))
        days = (end_date - start_date).days + 1
        
        if active_users == 0:
            return 0.0
        
        # Score per user per day
        base_score = total_score / (active_users * days)
        
        # Scale to 0-100 range
        return min(base_score * 10, 100)
    
    def _calculate_learning_streak(self, user_id: int) -> int:
        """Calculate learning streak for a user"""
        
        # Get daily activity
        daily_activity = db.session.query(
            func.date(ActivityAnalytics.timestamp).label('date')
        ).filter_by(user_id=user_id).order_by(
            func.date(ActivityAnalytics.timestamp).desc()
        ).distinct().all()
        
        if not daily_activity:
            return 0
        
        streak = 1
        current_date = datetime.utcnow().date()
        
        for i, (date,) in enumerate(daily_activity):
            if i == 0:
                # Check if most recent activity is today or yesterday
                if date not in [current_date, current_date - timedelta(days=1)]:
                    return 0
            else:
                # Check consecutive days
                expected_date = daily_activity[i-1][0] - timedelta(days=1)
                if date == expected_date:
                    streak += 1
                else:
                    break
        
        return streak

# Create singleton instance
analytics_service = AnalyticsService()