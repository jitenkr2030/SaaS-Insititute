import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from flask import current_app
from extensions import db
from models.user import User
from models.course import Course
from models.lesson import Lesson
import plotly.graph_objs as go
import plotly.utils
import json
import logging

logger = logging.getLogger(__name__)

class AnalyticsService:
    """Comprehensive analytics service for learning data"""
    
    def __init__(self):
        self.cache = {}
    
    def get_user_analytics(self, user_id: int, days: int = 30) -> Dict:
        """Get comprehensive analytics for a user"""
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            # Get user's learning activities
            user = User.query.get(user_id)
            if not user:
                return {'error': 'User not found'}
            
            # Calculate metrics
            total_time = self._get_total_learning_time(user_id, start_date, end_date)
            courses_progress = self._get_courses_progress(user_id)
            completion_rate = self._calculate_completion_rate(user_id)
            engagement_score = self._calculate_engagement_score(user_id, days)
            learning_streak = self._calculate_learning_streak(user_id)
            
            # Generate chart data
            activity_timeline = self._generate_activity_timeline(user_id, days)
            progress_chart = self._generate_progress_chart(user_id)
            
            return {
                'user_id': user_id,
                'period_days': days,
                'total_learning_time': total_time,
                'courses_enrolled': len(courses_progress),
                'courses_completed': sum(1 for c in courses_progress if c.get('progress', 0) >= 100),
                'completion_rate': completion_rate,
                'engagement_score': engagement_score,
                'learning_streak': learning_streak,
                'courses_progress': courses_progress,
                'activity_timeline': activity_timeline,
                'progress_chart': progress_chart,
                'generated_at': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting user analytics: {e}")
            return {'error': str(e)}
    
    def get_course_analytics(self, course_id: int, days: int = 30) -> Dict:
        """Get analytics for a specific course"""
        try:
            course = Course.query.get(course_id)
            if not course:
                return {'error': 'Course not found'}
            
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            # Get enrollment data
            total_enrollments = self._get_course_enrollments(course_id)
            active_learners = self._get_active_learners(course_id, start_date, end_date)
            completion_data = self._get_course_completion_data(course_id)
            average_progress = self._get_average_course_progress(course_id)
            total_time_spent = self._get_total_time_course(course_id, start_date, end_date)
            
            # Generate charts
            enrollment_timeline = self._generate_enrollment_timeline(course_id, days)
            progress_distribution = self._generate_progress_distribution(course_id)
            
            return {
                'course_id': course_id,
                'course_title': course.title,
                'period_days': days,
                'total_enrollments': total_enrollments,
                'active_learners': len(active_learners),
                'completions': completion_data['completed'],
                'completion_rate': completion_data['rate'],
                'average_progress': average_progress,
                'total_time_spent': total_time_spent,
                'enrollment_timeline': enrollment_timeline,
                'progress_distribution': progress_distribution,
                'generated_at': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting course analytics: {e}")
            return {'error': str(e)}
    
    def get_platform_analytics(self, days: int = 30) -> Dict:
        """Get platform-wide analytics"""
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            # User metrics
            total_users = User.query.count()
            new_users = User.query.filter(User.created_at >= start_date).count()
            active_users = self._get_active_users_count(start_date, end_date)
            
            # Course metrics
            total_courses = Course.query.count()
            published_courses = Course.query.filter_by(is_published=True).count()
            
            # Learning metrics
            total_learning_time = self._get_platform_learning_time(start_date, end_date)
            total_sessions = self._get_total_sessions_count(start_date, end_date)
            
            # Generate charts
            user_growth = self._generate_user_growth_chart(days)
            activity_heatmap = self._generate_activity_heatmap(days)
            
            return {
                'period_days': days,
                'user_metrics': {
                    'total_users': total_users,
                    'new_users': new_users,
                    'active_users': active_users,
                    'retention_rate': self._calculate_retention_rate(days)
                },
                'course_metrics': {
                    'total_courses': total_courses,
                    'published_courses': published_courses,
                    'average_enrollments': self._get_average_enrollments_per_course()
                },
                'learning_metrics': {
                    'total_learning_time': total_learning_time,
                    'total_sessions': total_sessions,
                    'average_session_duration': total_learning_time / total_sessions if total_sessions > 0 else 0
                },
                'charts': {
                    'user_growth': user_growth,
                    'activity_heatmap': activity_heatmap
                },
                'generated_at': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting platform analytics: {e}")
            return {'error': str(e)}
    
    def _get_total_learning_time(self, user_id: int, start_date: datetime, end_date: datetime) -> float:
        """Calculate total learning time for user in minutes"""
        # This would typically query a learning_analytics table
        # For now, return mock data
        return np.random.uniform(100, 1000)  # Mock: 100-1000 minutes
    
    def _get_courses_progress(self, user_id: int) -> List[Dict]:
        """Get progress for all user's courses"""
        # Mock data - in real implementation, query user's course progress
        courses = Course.query.limit(5).all()
        return [
            {
                'course_id': course.id,
                'course_title': course.title,
                'progress': np.random.uniform(0, 100),
                'time_spent': np.random.uniform(10, 100),
                'last_accessed': (datetime.utcnow() - timedelta(days=np.random.randint(1, 30))).isoformat()
            }
            for course in courses
        ]
    
    def _calculate_completion_rate(self, user_id: int) -> float:
        """Calculate course completion rate for user"""
        # Mock calculation
        return np.random.uniform(20, 80)  # Mock: 20-80%
    
    def _calculate_engagement_score(self, user_id: int, days: int) -> float:
        """Calculate engagement score (0-100)"""
        # Mock engagement score based on various factors
        base_score = np.random.uniform(40, 90)
        
        # Adjust for recency
        recent_bonus = max(0, (days - 7) * 2)
        
        return min(100, base_score + recent_bonus)
    
    def _calculate_learning_streak(self, user_id: int) -> int:
        """Calculate current learning streak in days"""
        # Mock streak calculation
        return np.random.randint(1, 30)
    
    def _generate_activity_timeline(self, user_id: int, days: int) -> Dict:
        """Generate daily activity timeline data"""
        dates = [(datetime.utcnow() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days, 0, -1)]
        activity = [np.random.randint(0, 120) for _ in range(days)]  # Minutes per day
        
        return {
            'dates': dates,
            'activity_minutes': activity,
            'chart_data': json.dumps(plotly.utils.PlotlyJSONEncoder().encode({
                'data': [{
                    'x': dates,
                    'y': activity,
                    'type': 'scatter',
                    'mode': 'lines+markers',
                    'name': 'Learning Time (minutes)',
                    'line': {'color': '#667eea'}
                }],
                'layout': {
                    'title': 'Daily Learning Activity',
                    'xaxis': {'title': 'Date'},
                    'yaxis': {'title': 'Minutes'}
                }
            }))
        }
    
    def _generate_progress_chart(self, user_id: int) -> Dict:
        """Generate course progress chart data"""
        courses_progress = self._get_courses_progress(user_id)
        
        return {
            'chart_data': json.dumps(plotly.utils.PlotlyJSONEncoder().encode({
                'data': [{
                    'x': [c['course_title'] for c in courses_progress],
                    'y': [c['progress'] for c in courses_progress],
                    'type': 'bar',
                    'name': 'Progress (%)',
                    'marker': {'color': '#10b981'}
                }],
                'layout': {
                    'title': 'Course Progress',
                    'xaxis': {'title': 'Courses'},
                    'yaxis': {'title': 'Progress (%)', 'range': [0, 100]}
                }
            }))
        }
    
    def _get_course_enrollments(self, course_id: int) -> int:
        """Get total enrollments for a course"""
        # Mock implementation
        return np.random.randint(50, 500)
    
    def _get_active_learners(self, course_id: int, start_date: datetime, end_date: datetime) -> List[int]:
        """Get active learners for a course in date range"""
        # Mock implementation
        return list(range(1, np.random.randint(10, 100)))
    
    def _get_course_completion_data(self, course_id: int) -> Dict:
        """Get course completion statistics"""
        total_enrollments = self._get_course_enrollments(course_id)
        completed = int(total_enrollments * np.random.uniform(0.3, 0.8))  # Mock: 30-80% completion
        
        return {
            'completed': completed,
            'rate': (completed / total_enrollments * 100) if total_enrollments > 0 else 0
        }
    
    def _get_average_course_progress(self, course_id: int) -> float:
        """Get average progress for a course"""
        return np.random.uniform(40, 80)  # Mock: 40-80%
    
    def _get_total_time_course(self, course_id: int, start_date: datetime, end_date: datetime) -> float:
        """Get total time spent on course"""
        return np.random.uniform(500, 5000)  # Mock: 500-5000 minutes
    
    def _generate_enrollment_timeline(self, course_id: int, days: int) -> Dict:
        """Generate enrollment timeline data"""
        dates = [(datetime.utcnow() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days, 0, -1)]
        enrollments = [np.random.randint(0, 10) for _ in range(days)]
        
        return {
            'dates': dates,
            'enrollments': enrollments
        }
    
    def _generate_progress_distribution(self, course_id: int) -> Dict:
        """Generate progress distribution data"""
        ranges = ['0-25%', '26-50%', '51-75%', '76-100%']
        counts = [np.random.randint(5, 20) for _ in range(4)]
        
        return {
            'ranges': ranges,
            'counts': counts
        }
    
    def _get_active_users_count(self, start_date: datetime, end_date: datetime) -> int:
        """Get count of active users in date range"""
        # Mock implementation
        return np.random.randint(100, 1000)
    
    def _calculate_retention_rate(self, days: int) -> float:
        """Calculate user retention rate"""
        return np.random.uniform(60, 90)  # Mock: 60-90%
    
    def _get_average_enrollments_per_course(self) -> float:
        """Get average enrollments per course"""
        return np.random.uniform(50, 200)  # Mock: 50-200 enrollments
    
    def _get_platform_learning_time(self, start_date: datetime, end_date: datetime) -> float:
        """Get total platform learning time"""
        return np.random.uniform(5000, 50000)  # Mock: 5000-50000 minutes
    
    def _get_total_sessions_count(self, start_date: datetime, end_date: datetime) -> int:
        """Get total learning sessions count"""
        return np.random.randint(1000, 10000)  # Mock: 1000-10000 sessions
    
    def _generate_user_growth_chart(self, days: int) -> Dict:
        """Generate user growth chart data"""
        dates = [(datetime.utcnow() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days, 0, -1)]
        cumulative_users = [100 + i * np.random.randint(1, 5) for i in range(days)]
        
        return {
            'dates': dates,
            'cumulative_users': cumulative_users
        }
    
    def _generate_activity_heatmap(self, days: int) -> Dict:
        """Generate activity heatmap data"""
        # Simple heatmap data (hour vs day of week)
        hours = list(range(24))
        days_of_week = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        
        # Generate random activity intensity
        heatmap_data = []
        for day_idx in range(7):
            for hour in range(24):
                intensity = np.random.uniform(0, 1)
                # Higher intensity during typical learning hours
                if 9 <= hour <= 21 and day_idx < 5:  # Weekdays, business hours
                    intensity *= 2
                
                heatmap_data.append({
                    'day': days_of_week[day_idx],
                    'hour': hour,
                    'intensity': min(1, intensity)
                })
        
        return {
            'heatmap_data': heatmap_data
        }

# Global analytics service instance
analytics_service = AnalyticsService()