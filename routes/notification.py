from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from extensions import db, mail
from models.notification import Notification, NotificationTemplate, NotificationPreference
from models.user import User
from models.assignment import AssignmentSubmission
from models.quiz import QuizAttempt
from flask_mail import Message
from datetime import datetime
import json

notification_bp = Blueprint("notification", __name__, url_prefix="/notifications")

def create_notification(user_id, title, message, notification_type='info', action_url=None):
    """Create a notification for a user"""
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        action_url=action_url
    )
    db.session.add(notification)
    db.session.commit()
    return notification

def send_email_notification(user, subject, html_body):
    """Send email notification to user"""
    try:
        msg = Message(
            subject,
            sender=current_app.config['MAIL_DEFAULT_SENDER'],
            recipients=[user.email]
        )
        msg.html = html_body
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False

def notify_assignment_submitted(submission):
    """Notify instructor about new assignment submission"""
    # Find instructors/admins
    instructors = User.query.filter(User.role.in_(['admin', 'instructor'])).all()
    
    for instructor in instructors:
        # Create in-app notification
        create_notification(
            user_id=instructor.id,
            title="New Assignment Submission",
            message=f"{submission.user.name} has submitted '{submission.assignment.title}'",
            notification_type='assignment',
            action_url=url_for('assignment.view_submission', submission_id=submission.id)
        )
        
        # Send email if enabled
        preference = NotificationPreference.query.filter_by(
            user_id=instructor.id,
            notification_type='assignment'
        ).first()
        
        if preference and preference.email_enabled:
            html_body = f"""
            <h2>New Assignment Submission</h2>
            <p>Hi {instructor.name},</p>
            <p>{submission.user.name} has submitted the assignment: <strong>{submission.assignment.title}</strong></p>
            <p>Submitted at: {submission.submitted_at.strftime('%Y-%m-%d %H:%M')}</p>
            <p><a href="{current_app.config['APP_URL']}/assignment/submission/{submission.id}">View Submission</a></p>
            <p>Best regards,<br>SaaS Institute Team</p>
            """
            send_email_notification(instructor, "New Assignment Submission", html_body)

def notify_assignment_graded(submission):
    """Notify student about graded assignment"""
    # Create in-app notification
    create_notification(
        user_id=submission.user_id,
        title="Assignment Graded",
        message=f"Your assignment '{submission.assignment.title}' has been graded. Score: {submission.score}/{submission.assignment.max_score}",
        notification_type='grade',
        action_url=url_for('assignment.view_submission', submission_id=submission.id)
    )
    
    # Send email if enabled
    preference = NotificationPreference.query.filter_by(
        user_id=submission.user_id,
        notification_type='grade'
    ).first()
    
    if preference and preference.email_enabled:
        html_body = f"""
        <h2>Assignment Graded</h2>
        <p>Hi {submission.user.name},</p>
        <p>Your assignment <strong>{submission.assignment.title}</strong> has been graded.</p>
        <p><strong>Score:</strong> {submission.score}/{submission.assignment.max_score}</p>
        {f"<p><strong>Feedback:</strong> {submission.feedback}</p>" if submission.feedback else ""}
        <p><a href="{current_app.config['APP_URL']}/assignment/submission/{submission.id}">View Feedback</a></p>
        <p>Best regards,<br>SaaS Institute Team</p>
        """
        send_email_notification(submission.user, "Assignment Graded", html_body)

def notify_quiz_completed(attempt):
    """Notify user about quiz completion"""
    status = "passed" if attempt.passed else "completed"
    
    # Create in-app notification
    create_notification(
        user_id=attempt.user_id,
        title=f"Quiz {status.title()}",
        message=f"You {status} the quiz '{attempt.quiz.title}' with a score of {attempt.percentage:.1f}%",
        notification_type='quiz',
        action_url=url_for('quiz.view_results', attempt_id=attempt.id)
    )

@notification_bp.route("/")
@login_required
def list_notifications():
    """List all notifications for current user"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    notifications = Notification.query.filter_by(user_id=current_user.id)\
                                   .order_by(Notification.created_at.desc())\
                                   .paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template("notification/list.html", notifications=notifications)

@notification_bp.route("/unread-count")
@login_required
def unread_count():
    """Get unread notification count"""
    count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify({'count': count})

@notification_bp.route("/mark-read/<int:notification_id>")
@login_required
def mark_read(notification_id):
    """Mark notification as read"""
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return jsonify({'error': 'Access denied'}), 403
    
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True})

@notification_bp.route("/mark-all-read")
@login_required
def mark_all_read():
    """Mark all notifications as read"""
    Notification.query.filter_by(user_id=current_user.id, is_read=False)\
                     .update({'is_read': True, 'read_at': datetime.utcnow()})
    db.session.commit()
    
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notification.list_notifications"))

@notification_bp.route("/preferences", methods=["GET", "POST"])
@login_required
def preferences():
    """Manage notification preferences"""
    
    if request.method == "POST":
        notification_types = ['info', 'assignment', 'quiz', 'grade']
        
        for notification_type in notification_types:
            email_enabled = request.form.get(f"email_{notification_type}") == 'on'
            in_app_enabled = request.form.get(f"in_app_{notification_type}") == 'on'
            
            preference = NotificationPreference.query.filter_by(
                user_id=current_user.id,
                notification_type=notification_type
            ).first()
            
            if not preference:
                preference = NotificationPreference(
                    user_id=current_user.id,
                    notification_type=notification_type
                )
                db.session.add(preference)
            
            preference.email_enabled = email_enabled
            preference.in_app_enabled = in_app_enabled
        
        db.session.commit()
        flash("Notification preferences updated!", "success")
        return redirect(url_for("notification.preferences"))
    
    # Get current preferences
    preferences = {}
    notification_types = ['info', 'assignment', 'quiz', 'grade']
    
    for notification_type in notification_types:
        preference = NotificationPreference.query.filter_by(
            user_id=current_user.id,
            notification_type=notification_type
        ).first()
        
        if preference:
            preferences[notification_type] = {
                'email_enabled': preference.email_enabled,
                'in_app_enabled': preference.in_app_enabled
            }
        else:
            # Create default preferences
            preferences[notification_type] = {
                'email_enabled': True,
                'in_app_enabled': True
            }
    
    return render_template("notification/preferences.html", preferences=preferences)

@notification_bp.route("/delete/<int:notification_id>")
@login_required
def delete_notification(notification_id):
    """Delete a notification"""
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        flash("Access denied.", "error")
        return redirect(url_for("notification.list_notifications"))
    
    db.session.delete(notification)
    db.session.commit()
    
    flash("Notification deleted.", "success")
    return redirect(url_for("notification.list_notifications"))