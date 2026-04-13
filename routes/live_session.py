from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from services.webrtc_service import WebRTCService, LiveSessionService
from models.live_session import LiveSession, LiveSessionParticipant, LiveSessionChat
from models.course import Course
from models.enrollment import Enrollment
from extensions import db
from datetime import datetime, timedelta
from forms import LiveSessionForm
import json

live_session = Blueprint('live_session', __name__, url_prefix='/live')

@live_session.route('/schedule/<int:course_id>', methods=['GET', 'POST'])
@login_required
def schedule_session(course_id):
    """Schedule a new live session"""
    course = Course.query.get_or_404(course_id)
    
    # Check if user is instructor or admin
    if current_user.role not in ['admin', 'instructor'] or \
       (current_user.role == 'instructor' and course.instructor_id != current_user.id):
        flash('Only instructors can schedule live sessions.', 'danger')
        return redirect(url_for('course.view_course', course_id=course_id))
    
    form = LiveSessionForm()
    
    if form.validate_on_submit():
        try:
            # Parse datetime
            scheduled_start = datetime.strptime(
                f"{form.start_date.data} {form.start_time.data}",
                '%Y-%m-%d %H:%M'
            )
            
            scheduled_end = scheduled_start + timedelta(minutes=form.duration_minutes.data)
            
            session = LiveSessionService.schedule_session(
                course_id=course_id,
                instructor_id=current_user.id,
                title=form.title.data,
                description=form.description.data,
                scheduled_start=scheduled_start,
                scheduled_end=scheduled_end,
                max_participants=form.max_participants.data,
                is_recorded=form.is_recorded.data,
                allow_chat=form.allow_chat.data,
                allow_screen_share=form.allow_screen_share.data,
                require_moderation=form.require_moderation.data,
                password=form.password.data
            )
            
            flash('Live session scheduled successfully!', 'success')
            return redirect(url_for('live_session.session_details', session_id=session.id))
            
        except Exception as e:
            current_app.logger.error(f"Error scheduling session: {str(e)}")
            flash('Error scheduling session. Please try again.', 'danger')
    
    return render_template('live_session/schedule.html', course=course, form=form)

@live_session.route('/session/<int:session_id>')
@login_required
def session_details(session_id):
    """View live session details"""
    session_data = LiveSessionService.get_session_details(session_id, current_user.id)
    
    if not session_data:
        flash('Session not found or access denied.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    session_obj = LiveSession.query.get(session_id)
    participants = WebRTCService.get_session_participants(session_id)
    
    # Get chat messages
    chat_messages = LiveSessionChat.query.filter_by(
        session_id=session_id,
        is_deleted=False
    ).order_by(LiveSessionChat.created_at.asc()).limit(50).all()
    
    return render_template('live_session/details.html',
                         session=session_obj,
                         session_data=session_data,
                         participants=participants,
                         chat_messages=chat_messages)

@live_session.route('/join/<meeting_id>', methods=['GET', 'POST'])
@login_required
def join_session(meeting_id):
    """Join a live session"""
    if request.method == 'POST':
        password = request.form.get('password', '')
        
        result = WebRTCService.join_session(meeting_id, current_user.id, password)
        
        if 'error' in result:
            flash(result['error'], 'danger')
            return redirect(url_for('live_session.session_details', 
                                   session_id=LiveSession.query.filter_by(meeting_id=meeting_id).first().id))
        
        # Redirect to the live session room
        return redirect(url_for('live_session.session_room', meeting_id=meeting_id))
    
    # Show password entry form if required
    session = LiveSession.query.filter_by(meeting_id=meeting_id).first()
    if not session:
        flash('Session not found.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    if not LiveSessionService._can_access_session(session, current_user.id):
        flash('Access denied.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    return render_template('live_session/join.html', session=session)

@live_session.route('/room/<meeting_id>')
@login_required
def session_room(meeting_id):
    """Live session room with WebRTC"""
    session = LiveSession.query.filter_by(meeting_id=meeting_id).first()
    if not session:
        flash('Session not found.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    # Check if user can join
    if not LiveSessionService._can_join_session(session, current_user.id):
        flash('Cannot join session.', 'danger')
        return redirect(url_for('live_session.session_details', session_id=session.id))
    
    # Get WebRTC configuration
    join_result = WebRTCService.join_session(meeting_id, current_user.id)
    
    if 'error' in join_result:
        flash(join_result['error'], 'danger')
        return redirect(url_for('live_session.session_details', session_id=session.id))
    
    return render_template('live_session/room.html',
                         session=session,
                         webrtc_config=join_result['webrtc_config'],
                         participant=join_result['participant'])

@live_session.route('/host/<meeting_id>')
@login_required
def host_session(meeting_id):
    """Host join page for live session"""
    session = LiveSession.query.filter_by(meeting_id=meeting_id).first()
    if not session or session.instructor_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('course.list_courses'))
    
    # Start session if not already started
    if session.status == 'scheduled':
        WebRTCService.start_session(session.id, current_user.id)
        flash('Session started!', 'success')
    
    return redirect(url_for('live_session.session_room', meeting_id=meeting_id))

@live_session.route('/leave/<meeting_id>', methods=['POST'])
@login_required
def leave_session(meeting_id):
    """Leave a live session"""
    WebRTCService.leave_session(meeting_id, current_user.id)
    return jsonify({'success': True})

@live_session.route('/end/<int:session_id>', methods=['POST'])
@login_required
def end_session(session_id):
    """End a live session (host only)"""
    session = LiveSession.query.get_or_404(session_id)
    
    if session.instructor_id != current_user.id:
        return jsonify({'error': 'Only host can end session'}), 403
    
    success = WebRTCService.end_session(session_id, current_user.id)
    
    if success:
        return jsonify({'success': True})
    else:
        return jsonify({'error': 'Failed to end session'}), 500

@live_session.route('/api/chat/<int:session_id>', methods=['POST'])
@login_required
def send_chat(session_id):
    """Send chat message via API"""
    data = request.get_json()
    message = data.get('message', '')
    target_user_id = data.get('target_user_id')
    
    if not message.strip():
        return jsonify({'error': 'Message cannot be empty'}), 400
    
    result = WebRTCService.send_chat_message(
        session_id, current_user.id, message, 'text', target_user_id
    )
    
    return jsonify(result)

@live_session.route('/api/participants/<int:session_id>')
@login_required
def get_participants(session_id):
    """Get session participants via API"""
    session = LiveSession.query.get(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    # Check access
    if not LiveSessionService._can_access_session(session, current_user.id):
        return jsonify({'error': 'Access denied'}), 403
    
    participants = WebRTCService.get_session_participants(session_id)
    return jsonify({'participants': participants})

@live_session.route('/manage/<int:course_id>')
@login_required
def manage_sessions(course_id):
    """Manage live sessions for a course"""
    course = Course.query.get_or_404(course_id)
    
    # Check permissions
    if current_user.role not in ['admin', 'instructor'] or \
       (current_user.role == 'instructor' and course.instructor_id != current_user.id):
        flash('Access denied.', 'danger')
        return redirect(url_for('course.view_course', course_id=course_id))
    
    # Get sessions for this course
    sessions = LiveSession.query.filter_by(course_id=course_id).order_by(
        LiveSession.scheduled_start.desc()
    ).all()
    
    return render_template('live_session/manage.html', course=course, sessions=sessions)

@live_session.route('/my-sessions')
@login_required
def my_sessions():
    """View user's live sessions"""
    if current_user.role in ['admin', 'instructor']:
        # Get hosted sessions
        hosted_sessions = LiveSession.query.filter_by(
            instructor_id=current_user.id
        ).order_by(LiveSession.scheduled_start.desc()).all()
    else:
        hosted_sessions = []
    
    # Get participated sessions
    participated_sessions = WebRTCService.get_session_history(current_user.id)
    
    # Get upcoming sessions
    upcoming_sessions = WebRTCService.get_upcoming_sessions(current_user.id)
    
    return render_template('live_session/my_sessions.html',
                         hosted_sessions=hosted_sessions,
                         participated_sessions=participated_sessions,
                         upcoming_sessions=upcoming_sessions)

@live_session.route('/edit/<int:session_id>', methods=['GET', 'POST'])
@login_required
def edit_session(session_id):
    """Edit a live session"""
    session = LiveSession.query.get_or_404(session_id)
    
    # Check permissions
    if session.instructor_id != current_user.id and current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('live_session.session_details', session_id=session_id))
    
    # Can only edit scheduled sessions
    if session.status != 'scheduled':
        flash('Cannot edit session that is already live or ended.', 'danger')
        return redirect(url_for('live_session.session_details', session_id=session_id))
    
    form = LiveSessionForm(obj=session)
    
    if form.validate_on_submit():
        try:
            session.title = form.title.data
            session.description = form.description.data
            session.scheduled_start = datetime.strptime(
                f"{form.start_date.data} {form.start_time.data}",
                '%Y-%m-%d %H:%M'
            )
            session.scheduled_end = session.scheduled_start + timedelta(minutes=form.duration_minutes.data)
            session.max_participants = form.max_participants.data
            session.is_recorded = form.is_recorded.data
            session.allow_chat = form.allow_chat.data
            session.allow_screen_share = form.allow_screen_share.data
            session.require_moderation = form.require_moderation.data
            session.password = form.password.data
            
            db.session.commit()
            flash('Session updated successfully!', 'success')
            return redirect(url_for('live_session.session_details', session_id=session_id))
            
        except Exception as e:
            current_app.logger.error(f"Error updating session: {str(e)}")
            flash('Error updating session. Please try again.', 'danger')
    
    # Pre-populate form fields
    form.start_date.data = session.scheduled_start.date()
    form.start_time.data = session.scheduled_start.time()
    form.duration_minutes.data = session.duration_minutes
    
    return render_template('live_session/edit.html', session=session, form=form)

@live_session.route('/delete/<int:session_id>', methods=['POST'])
@login_required
def delete_session(session_id):
    """Delete a live session"""
    session = LiveSession.query.get_or_404(session_id)
    
    # Check permissions
    if session.instructor_id != current_user.id and current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    
    # Can only delete scheduled sessions
    if session.status not in ['scheduled']:
        return jsonify({'error': 'Cannot delete session that is already live or ended'}), 400
    
    try:
        db.session.delete(session)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        current_app.logger.error(f"Error deleting session: {str(e)}")
        return jsonify({'error': 'Failed to delete session'}), 500