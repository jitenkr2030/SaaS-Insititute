"""
Analytics Routes - Interactive analytics dashboard
"""

from flask import Blueprint, render_template, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import io
import base64
from app.services.analytics_service import analytics_service
from app.models.analytics import LearningAnalytics, ActivityAnalytics, CourseAnalytics
from app import db

analytics_bp = Blueprint('analytics', __name__, url_prefix='/analytics')

@analytics_bp.route('/')
@login_required
def dashboard():
    """Main analytics dashboard"""
    # Get date range from query params
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    
    if request.args.get('start_date'):
        start_date = datetime.fromisoformat(request.args.get('start_date'))
    if request.args.get('end_date'):
        end_date = datetime.fromisoformat(request.args.get('end_date'))
    
    # Get key metrics
    metrics = analytics_service.get_key_metrics(start_date, end_date)
    
    # Get engagement data
    engagement_data = analytics_service.get_engagement_over_time(start_date, end_date)
    
    # Get course distribution
    course_data = analytics_service.get_course_distribution()
    
    # Get learning progress
    progress_data = analytics_service.get_learning_progress(start_date, end_date)
    
    # Get device usage
    device_data = analytics_service.get_device_usage(start_date, end_date)
    
    # Get heatmap data
    heatmap_data = analytics_service.get_engagement_heatmap(start_date, end_date)
    
    # Get recent activities
    recent_activities = analytics_service.get_recent_activities(limit=20)
    
    # Get top performers
    top_performers = analytics_service.get_top_performers(limit=10)
    
    return render_template('analytics/dashboard.html',
                         start_date=start_date.date().isoformat(),
                         end_date=end_date.date().isoformat(),
                         **metrics,
                         engagement_labels=engagement_data['labels'],
                         engagement_data=engagement_data['data'],
                         course_labels=course_data['labels'],
                         course_data=course_data['data'],
                         progress_labels=progress_data['labels'],
                         completed_data=progress_data['completed'],
                         inprogress_data=progress_data['in_progress'],
                         device_labels=device_data['labels'],
                         device_data=device_data['data'],
                         heatmap_data=heatmap_data,
                         recent_activities=recent_activities,
                         top_performers=top_performers)

@analytics_bp.route('/export')
@login_required
def export_analytics():
    """Export analytics data"""
    format_type = request.args.get('format', 'csv')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.fromisoformat(start_date)
    else:
        start_date = datetime.utcnow() - timedelta(days=30)
    
    if end_date:
        end_date = datetime.fromisoformat(end_date)
    else:
        end_date = datetime.utcnow()
    
    # Get analytics data
    data = analytics_service.get_export_data(start_date, end_date)
    
    if format_type == 'csv':
        return export_as_csv(data)
    elif format_type == 'pdf':
        return export_as_pdf(data)
    else:
        return jsonify({'error': 'Unsupported format'}), 400

def export_as_csv(data):
    """Export data as CSV"""
    output = io.StringIO()
    
    # User engagement data
    if 'user_engagement' in data:
        df = pd.DataFrame(data['user_engagement'])
        output.write("User Engagement\n")
        df.to_csv(output, index=False)
        output.write("\n\n")
    
    # Course analytics
    if 'course_analytics' in data:
        df = pd.DataFrame(data['course_analytics'])
        output.write("Course Analytics\n")
        df.to_csv(output, index=False)
        output.write("\n\n")
    
    # Learning progress
    if 'learning_progress' in data:
        df = pd.DataFrame(data['learning_progress'])
        output.write("Learning Progress\n")
        df.to_csv(output, index=False)
    
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'analytics_export_{datetime.now().strftime("%Y%m%d")}.csv'
    )

def export_as_pdf(data):
    """Export data as PDF report"""
    # This would require a PDF library like ReportLab
    # For now, return a placeholder
    return jsonify({'message': 'PDF export not implemented yet'}), 501

@analytics_bp.route('/real-time')
@login_required
def real_time_analytics():
    """Real-time analytics data"""
    data = analytics_service.get_real_time_data()
    return jsonify(data)

@analytics_bp.route('/user/<int:user_id>')
@login_required
def user_analytics(user_id):
    """Analytics for a specific user"""
    # Check permission
    if current_user.id != user_id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = analytics_service.get_user_analytics(user_id)
    return jsonify(data)

@analytics_bp.route('/course/<int:course_id>')
@login_required
def course_analytics(course_id):
    """Analytics for a specific course"""
    data = analytics_service.get_course_analytics(course_id)
    return jsonify(data)

@analytics_bp.route('/goals')
@login_required
def goals_analytics():
    """Learning goals and achievements analytics"""
    data = analytics_service.get_goals_analytics(current_user.id)
    return render_template('analytics/goals.html', data=data)

@analytics_bp.route('/api/engagement')
@login_required
def api_engagement():
    """API endpoint for engagement data"""
    days = request.args.get('days', 30, type=int)
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)
    
    data = analytics_service.get_engagement_over_time(start_date, end_date)
    return jsonify(data)

@analytics_bp.route('/api/performance')
@login_required
def api_performance():
    """API endpoint for performance data"""
    data = analytics_service.get_performance_metrics()
    return jsonify(data)

@analytics_bp.route('/api/completion-rates')
@login_required
def api_completion_rates():
    """API endpoint for course completion rates"""
    data = analytics_service.get_completion_rates()
    return jsonify(data)