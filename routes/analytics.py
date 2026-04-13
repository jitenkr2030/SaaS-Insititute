from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, send_file
from flask_login import login_required, current_user
from services.analytics_service import AnalyticsService
from models.analytics import LearningAnalytics, UserActivity, CourseAnalytics, SystemAnalytics
from models.user import User
from models.course import Course
from models.enrollment import Enrollment
from extensions import db
from functools import wraps
import json
from datetime import datetime, timedelta
import io
import csv

analytics = Blueprint('analytics', __name__, url_prefix='/analytics')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('You need admin privileges to access this page.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def instructor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role not in ['admin', 'instructor']:
            flash('You need instructor privileges to access this page.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@analytics.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Main analytics dashboard for admins"""
    # Get system analytics
    system_analytics = AnalyticsService.get_system_analytics()
    
    # Get recent activities
    recent_activities = UserActivity.query.order_by(
        UserActivity.created_at.desc()
    ).limit(20).all()
    
    # Get top courses
    top_courses = db.session.query(
        Course.title,
        Course.id,
        db.func.count(Enrollment.id).label('enrollment_count')
    ).join(
        Enrollment, Course.id == Enrollment.course_id
    ).group_by(
        Course.id
    ).order_by(
        db.func.count(Enrollment.id).desc()
    ).limit(10).all()
    
    return render_template('analytics/dashboard.html',
                         system_analytics=system_analytics,
                         recent_activities=recent_activities,
                         top_courses=top_courses)

@analytics.route('/course/<int:course_id>')
@login_required
@instructor_required
def course_analytics(course_id):
    """Course-specific analytics"""
    course = Course.query.get_or_404(course_id)
    
    # Check if user has access to this course
    if current_user.role == 'instructor' and course.instructor_id != current_user.id:
        flash('You can only view analytics for your own courses.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    # Get course analytics
    analytics_data = AnalyticsService.get_course_analytics(course_id)
    
    # Get enrolled students
    enrolled_students = db.session.query(
        User.username,
        User.email,
        Enrollment.enrolled_at,
        Enrollment.completed_at,
        Enrollment.status
    ).join(
        Enrollment, User.id == Enrollment.user_id
    ).filter(
        Enrollment.course_id == course_id
    ).all()
    
    return render_template('analytics/course.html',
                         course=course,
                         analytics=analytics_data,
                         enrolled_students=enrolled_students)

@analytics.route('/student/<int:user_id>')
@login_required
def student_analytics(user_id):
    """Student-specific analytics"""
    # Students can only view their own analytics
    if current_user.role == 'student' and current_user.id != user_id:
        flash('You can only view your own analytics.', 'danger')
        return redirect(url_for('auth.dashboard'))
    
    # Instructors and admins can view student analytics
    if current_user.role in ['admin', 'instructor']:
        student = User.query.get_or_404(user_id)
    else:
        student = current_user
    
    # Get student's learning progress
    learning_progress = AnalyticsService.get_user_learning_progress(user_id)
    
    # Get student's enrolled courses
    enrolled_courses = db.session.query(
        Course.title,
        Course.id,
        Enrollment.enrolled_at,
        Enrollment.completed_at,
        Enrollment.status,
        Enrollment.progress
    ).join(
        Enrollment, Course.id == Enrollment.course_id
    ).filter(
        Enrollment.user_id == user_id
    ).all()
    
    # Get recent activities
    recent_activities = UserActivity.query.filter_by(
        user_id=user_id
    ).order_by(
        UserActivity.created_at.desc()
    ).limit(20).all()
    
    return render_template('analytics/student.html',
                         student=student,
                         learning_progress=learning_progress,
                         enrolled_courses=enrolled_courses,
                         recent_activities=recent_activities)

@analytics.route('/reports')
@login_required
@admin_required
def reports():
    """Analytics reports page"""
    return render_template('analytics/reports.html')

@analytics.route('/api/track-activity', methods=['POST'])
@login_required
def track_activity():
    """API endpoint to track user activity"""
    try:
        data = request.get_json()
        activity_type = data.get('activity_type')
        activity_data = data.get('activity_data', {})
        
        if not activity_type:
            return jsonify({'error': 'Activity type is required'}), 400
        
        # Track the activity
        activity = AnalyticsService.track_user_activity(
            user_id=current_user.id,
            activity_type=activity_type,
            activity_data=activity_data,
            request=request
        )
        
        # Update learning analytics if this is a learning activity
        if activity_type in ['lesson_view', 'video_watch', 'quiz_complete', 'assignment_submit']:
            course_id = activity_data.get('course_id')
            lesson_id = activity_data.get('lesson_id')
            
            if course_id:
                # Update or create learning analytics
                metrics = {}
                
                if activity_type == 'lesson_view':
                    metrics['time_spent'] = activity_data.get('time_spent', 0)
                elif activity_type == 'quiz_complete':
                    metrics['quiz_attempts'] = 1
                    metrics['quiz_average_score'] = activity_data.get('score', 0)
                elif activity_type == 'assignment_submit':
                    metrics['assignment_submissions'] = 1
                
                AnalyticsService.update_learning_analytics(
                    user_id=current_user.id,
                    course_id=course_id,
                    lesson_id=lesson_id,
                    **metrics
                )
        
        return jsonify({'success': True, 'activity_id': activity.id})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@analytics.route('/api/learning-progress/<int:user_id>')
@login_required
def api_learning_progress(user_id):
    """API endpoint to get user learning progress"""
    # Students can only view their own progress
    if current_user.role == 'student' and current_user.id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    course_id = request.args.get('course_id')
    progress = AnalyticsService.get_user_learning_progress(user_id, course_id)
    
    return jsonify(progress)

@analytics.route('/api/course-analytics/<int:course_id>')
@login_required
@instructor_required
def api_course_analytics(course_id):
    """API endpoint to get course analytics"""
    course = Course.query.get_or_404(course_id)
    
    # Check if user has access to this course
    if current_user.role == 'instructor' and course.instructor_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    period = request.args.get('period', 'daily')
    days = int(request.args.get('days', 30))
    
    analytics = AnalyticsService.get_course_analytics(course_id, period, days)
    return jsonify(analytics)

@analytics.route('/api/system-analytics')
@login_required
@admin_required
def api_system_analytics():
    """API endpoint to get system analytics"""
    period = request.args.get('period', 'daily')
    days = int(request.args.get('days', 30))
    
    analytics = AnalyticsService.get_system_analytics(period, days)
    return jsonify(analytics)

@analytics.route('/export/course/<int:course_id>')
@login_required
@instructor_required
def export_course_analytics(course_id):
    """Export course analytics as CSV"""
    course = Course.query.get_or_404(course_id)
    
    # Check if user has access to this course
    if current_user.role == 'instructor' and course.instructor_id != current_user.id:
        flash('You can only export analytics for your own courses.', 'danger')
        return redirect(url_for('analytics.course_analytics', course_id=course_id))
    
    # Generate course report
    report = AnalyticsService.generate_course_report(course_id)
    
    if not report:
        flash('Course not found.', 'danger')
        return redirect(url_for('analytics.course_analytics', course_id=course_id))
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(['Course Analytics Report'])
    writer.writerow(['Course:', report['course_info']['title']])
    writer.writerow(['Instructor:', report['course_info']['instructor']])
    writer.writerow(['Generated:', report['generated_at']])
    writer.writerow([])
    
    # Write enrollment metrics
    writer.writerow(['Enrollment Metrics'])
    writer.writerow(['Total Enrollments', report['analytics']['enrollment_metrics']['total_enrollments']])
    writer.writerow(['Active Enrollments', report['analytics']['enrollment_metrics']['active_enrollments']])
    writer.writerow(['Completion Rate (%)', report['analytics']['enrollment_metrics']['completion_rate']])
    writer.writerow(['Dropoff Rate (%)', report['analytics']['enrollment_metrics']['dropoff_rate']])
    writer.writerow([])
    
    # Write revenue metrics
    writer.writerow(['Revenue Metrics'])
    writer.writerow(['Total Revenue ($)', report['analytics']['revenue_metrics']['total_revenue']])
    writer.writerow(['Average Revenue per Student ($)', report['analytics']['revenue_metrics']['average_revenue_per_student']])
    writer.writerow([])
    
    # Write top performers
    writer.writerow(['Top Performers'])
    writer.writerow(['Username', 'Email', 'Avg Engagement Score', 'Avg Completion Rate (%)', 'Total Time Spent (seconds)'])
    for performer in report['top_performers']:
        writer.writerow([
            performer['username'],
            performer['email'],
            performer['avg_engagement_score'],
            performer['avg_completion_rate'],
            performer['total_time_spent']
        ])
    writer.writerow([])
    
    # Write at-risk students
    writer.writerow(['At-Risk Students'])
    writer.writerow(['Username', 'Email', 'Avg Engagement Score', 'Avg Completion Rate (%)', 'Days Since Last Activity', 'Risk Level'])
    for student in report['at_risk_students']:
        writer.writerow([
            student['username'],
            student['email'],
            student['avg_engagement_score'],
            student['avg_completion_rate'],
            student['days_since_last_activity'],
            student['risk_level']
        ])
    
    # Create file
    output.seek(0)
    
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'course_analytics_{course_id}_{datetime.now().strftime("%Y%m%d")}.csv'
    )

@analytics.route('/engagement')
@login_required
@admin_required
def engagement():
    """User engagement analytics"""
    # Get engagement data
    engagement_data = db.session.query(
        User.username,
        User.email,
        db.func.count(UserActivity.id).label('total_activities'),
        db.func.avg(LearningAnalytics.engagement_score).label('avg_engagement'),
        db.func.max(UserActivity.created_at).label('last_activity')
    ).outerjoin(
        UserActivity, User.id == UserActivity.user_id
    ).outerjoin(
        LearningAnalytics, User.id == LearningAnalytics.user_id
    ).group_by(
        User.id
    ).order_by(
        db.func.avg(LearningAnalytics.engagement_score).desc()
    ).all()
    
    return render_template('analytics/engagement.html', engagement_data=engagement_data)

@analytics.route('/revenue')
@login_required
@admin_required
def revenue():
    """Revenue analytics"""
    # Get revenue data by month
    revenue_data = db.session.query(
        db.func.date_trunc('month', Payment.created_at).label('month'),
        db.func.sum(Payment.amount).label('total_revenue'),
        db.func.count(Payment.id).label('transaction_count')
    ).filter(
        Payment.status == 'completed'
    ).group_by(
        db.func.date_trunc('month', Payment.created_at)
    ).order_by(
        db.func.date_trunc('month', Payment.created_at).desc()
    ).limit(12).all()
    
    # Get revenue by course
    course_revenue = db.session.query(
        Course.title,
        db.func.sum(Payment.amount).label('total_revenue'),
        db.func.count(Payment.id).label('transaction_count')
    ).join(
        Payment, Course.id == Payment.course_id
    ).filter(
        Payment.status == 'completed'
    ).group_by(
        Course.id
    ).order_by(
        db.func.sum(Payment.amount).desc()
    ).limit(10).all()
    
    return render_template('analytics/revenue.html', 
                         revenue_data=revenue_data,
                         course_revenue=course_revenue)