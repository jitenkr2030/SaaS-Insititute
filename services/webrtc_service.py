import uuid
import json
import secrets
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from models.live_session import LiveSession, LiveSessionParticipant, LiveSessionChat
from models.user import User
from models.course import Course
from extensions import db
import logging

logger = logging.getLogger(__name__)

class WebRTCService:
    """Service for managing WebRTC live sessions"""
    
    @staticmethod
    def create_session(course_id: int, instructor_id: int, title: str, 
                     scheduled_start: datetime, scheduled_end: datetime,
                     **kwargs) -> LiveSession:
        """Create a new live session"""
        
        # Generate unique meeting ID and URLs
        meeting_id = WebRTCService._generate_meeting_id()
        meeting_url = f"/live/join/{meeting_id}"
        host_join_url = f"/live/host/{meeting_id}"
        password = kwargs.get('password') or WebRTCService._generate_password()
        
        session = LiveSession(
            title=title,
            description=kwargs.get('description', ''),
            course_id=course_id,
            instructor_id=instructor_id,
            scheduled_start=scheduled_start,
            scheduled_end=scheduled_end,
            max_participants=kwargs.get('max_participants', 50),
            is_recorded=kwargs.get('is_recorded', False),
            allow_chat=kwargs.get('allow_chat', True),
            allow_screen_share=kwargs.get('allow_screen_share', True),
            require_moderation=kwargs.get('require_moderation', False),
            meeting_id=meeting_id,
            meeting_url=meeting_url,
            host_join_url=host_join_url,
            password=password
        )
        
        db.session.add(session)
        db.session.commit()
        
        logger.info(f"Created live session: {meeting_id} for course {course_id}")
        return session
    
    @staticmethod
    def start_session(session_id: int, host_id: int) -> bool:
        """Start a live session"""
        session = LiveSession.query.get(session_id)
        if not session or session.instructor_id != host_id:
            return False
        
        if session.status != 'scheduled':
            return False
        
        session.status = 'live'
        session.actual_start = datetime.utcnow()
        
        # Add host as first participant
        participant = LiveSessionParticipant(
            session_id=session_id,
            user_id=host_id,
            join_time=datetime.utcnow(),
            role='host'
        )
        db.session.add(participant)
        
        db.session.commit()
        
        # Notify waiting participants
        WebRTCService._notify_session_started(session)
        
        logger.info(f"Started live session: {session.meeting_id}")
        return True
    
    @staticmethod
    def end_session(session_id: int, host_id: int) -> bool:
        """End a live session"""
        session = LiveSession.query.get(session_id)
        if not session or session.instructor_id != host_id:
            return False
        
        if session.status != 'live':
            return False
        
        session.status = 'ended'
        session.actual_end = datetime.utcnow()
        
        # Update all participants' leave time
        participants = LiveSessionParticipant.query.filter_by(
            session_id=session_id,
            leave_time=None
        ).all()
        
        for participant in participants:
            participant.leave_time = datetime.utcnow()
            participant.duration_seconds = int(
                (participant.leave_time - participant.join_time).total_seconds()
            )
        
        db.session.commit()
        
        # Process recording if enabled
        if session.is_recorded:
            WebRTCService._process_recording(session)
        
        logger.info(f"Ended live session: {session.meeting_id}")
        return True
    
    @staticmethod
    def join_session(meeting_id: str, user_id: int, password: str = None) -> Dict:
        """Join a live session"""
        session = LiveSession.query.filter_by(meeting_id=meeting_id).first()
        if not session:
            return {'error': 'Session not found'}
        
        # Check session status
        if session.status != 'live':
            return {'error': 'Session is not live'}
        
        # Check password
        if session.password and session.password != password:
            return {'error': 'Invalid password'}
        
        # Check participant limit
        current_participants = LiveSessionParticipant.query.filter_by(
            session_id=session.id,
            leave_time=None
        ).count()
        
        if current_participants >= session.max_participants:
            return {'error': 'Session is full'}
        
        # Check if user is already in session
        existing_participant = LiveSessionParticipant.query.filter_by(
            session_id=session.id,
            user_id=user_id,
            leave_time=None
        ).first()
        
        if existing_participant:
            return {'error': 'Already in session'}
        
        # Add participant
        participant = LiveSessionParticipant(
            session_id=session.id,
            user_id=user_id,
            join_time=datetime.utcnow(),
            role='participant'
        )
        
        db.session.add(participant)
        db.session.commit()
        
        # Generate WebRTC configuration
        webrtc_config = WebRTCService._generate_webrtc_config(session, participant)
        
        logger.info(f"User {user_id} joined session {meeting_id}")
        
        return {
            'success': True,
            'session': session.to_dict(),
            'participant': participant.to_dict(),
            'webrtc_config': webrtc_config
        }
    
    @staticmethod
    def leave_session(meeting_id: str, user_id: int) -> bool:
        """Leave a live session"""
        session = LiveSession.query.filter_by(meeting_id=meeting_id).first()
        if not session:
            return False
        
        participant = LiveSessionParticipant.query.filter_by(
            session_id=session.id,
            user_id=user_id,
            leave_time=None
        ).first()
        
        if not participant:
            return False
        
        participant.leave_time = datetime.utcnow()
        participant.duration_seconds = int(
            (participant.leave_time - participant.join_time).total_seconds()
        )
        
        db.session.commit()
        
        logger.info(f"User {user_id} left session {meeting_id}")
        return True
    
    @staticmethod
    def send_chat_message(session_id: int, user_id: int, message: str, 
                         message_type: str = 'text', target_user_id: int = None) -> Dict:
        """Send a chat message in a live session"""
        session = LiveSession.query.get(session_id)
        if not session or session.status != 'live':
            return {'error': 'Session not found or not live'}
        
        if not session.allow_chat:
            return {'error': 'Chat is disabled'}
        
        chat = LiveSessionChat(
            session_id=session_id,
            user_id=user_id,
            message=message,
            message_type=message_type,
            is_private=bool(target_user_id),
            target_user_id=target_user_id
        )
        
        db.session.add(chat)
        db.session.commit()
        
        # Broadcast message to participants
        WebRTCService._broadcast_chat_message(session, chat)
        
        return {'success': True, 'message': chat.to_dict()}
    
    @staticmethod
    def get_session_participants(session_id: int) -> List[Dict]:
        """Get all participants in a session"""
        participants = LiveSessionParticipant.query.filter_by(
            session_id=session_id,
            leave_time=None
        ).all()
        
        return [p.to_dict() for p in participants]
    
    @staticmethod
    def get_upcoming_sessions(user_id: int, course_id: int = None) -> List[Dict]:
        """Get upcoming live sessions for a user"""
        query = LiveSession.query.filter(
            LiveSession.scheduled_start > datetime.utcnow(),
            LiveSession.status == 'scheduled'
        )
        
        if course_id:
            query = query.filter_by(course_id=course_id)
        
        # Filter by courses user is enrolled in
        if course_id is None:
            # Get user's enrolled courses
            from models.enrollment import Enrollment
            enrolled_courses = db.session.query(Enrollment.course_id).filter_by(
                user_id=user_id
            ).subquery()
            
            query = query.filter(LiveSession.course_id.in_(enrolled_courses))
        
        sessions = query.order_by(LiveSession.scheduled_start.asc()).all()
        return [s.to_dict() for s in sessions]
    
    @staticmethod
    def get_session_history(user_id: int, limit: int = 20) -> List[Dict]:
        """Get user's live session history"""
        sessions = db.session.query(LiveSession).join(
            LiveSessionParticipant
        ).filter(
            LiveSessionParticipant.user_id == user_id
        ).order_by(
            LiveSession.scheduled_start.desc()
        ).limit(limit).all()
        
        return [s.to_dict() for s in sessions]
    
    @staticmethod
    def _generate_meeting_id() -> str:
        """Generate a unique meeting ID"""
        return str(uuid.uuid4())[:8].upper()
    
    @staticmethod
    def _generate_password() -> str:
        """Generate a random password"""
        return secrets.token_urlsafe(8)
    
    @staticmethod
    def _generate_webrtc_config(session: LiveSession, participant: LiveSessionParticipant) -> Dict:
        """Generate WebRTC configuration for a participant"""
        # In production, this would integrate with a WebRTC signaling server
        # For now, we'll return a basic configuration
        
        return {
            'iceServers': [
                {'urls': 'stun:stun.l.google.com:19302'},
                # Add TURN servers here for production
            ],
            'sessionId': session.meeting_id,
            'userId': participant.user_id,
            'role': participant.role,
            'signalingUrl': f'/ws/live/{session.meeting_id}',
            'settings': {
                'audio': True,
                'video': True,
                'screenShare': session.allow_screen_share,
                'chat': session.allow_chat,
                'recording': session.is_recorded
            }
        }
    
    @staticmethod
    def _notify_session_started(session: LiveSession):
        """Notify participants that session has started"""
        # In production, this would send real-time notifications
        # For now, we'll just log it
        logger.info(f"Session {session.meeting_id} started - notifying participants")
    
    @staticmethod
    def _broadcast_chat_message(session: LiveSession, chat: LiveSessionChat):
        """Broadcast chat message to session participants"""
        # In production, this would use WebSockets for real-time delivery
        logger.info(f"Chat message in session {session.meeting_id}: {chat.message[:50]}...")
    
    @staticmethod
    def _process_recording(session: LiveSession):
        """Process session recording"""
        # In production, this would handle video processing and storage
        logger.info(f"Processing recording for session {session.meeting_id}")
        
        # Create a dummy recording entry for demonstration
        from models.live_session import LiveSessionRecording
        
        recording = LiveSessionRecording(
            session_id=session.id,
            title=f"Recording - {session.title}",
            description=f"Live session recording from {session.actual_start}",
            file_path=f"/recordings/{session.meeting_id}.mp4",
            file_size_mb=150.5,  # Dummy size
            duration_seconds=int((session.actual_end - session.actual_start).total_seconds()),
            status='ready'
        )
        
        db.session.add(recording)
        db.session.commit()

class LiveSessionService:
    """High-level service for live session management"""
    
    @staticmethod
    def schedule_session(course_id: int, instructor_id: int, **kwargs) -> LiveSession:
        """Schedule a new live session"""
        return WebRTCService.create_session(course_id, instructor_id, **kwargs)
    
    @staticmethod
    def get_session_details(session_id: int, user_id: int) -> Optional[Dict]:
        """Get session details for a user"""
        session = LiveSession.query.get(session_id)
        if not session:
            return None
        
        # Check access permissions
        if not LiveSessionService._can_access_session(session, user_id):
            return None
        
        session_data = session.to_dict()
        session_data['can_join'] = LiveSessionService._can_join_session(session, user_id)
        session_data['is_host'] = session.instructor_id == user_id
        
        return session_data
    
    @staticmethod
    def _can_access_session(session: LiveSession, user_id: int) -> bool:
        """Check if user can access session"""
        # Host can always access
        if session.instructor_id == user_id:
            return True
        
        # Check if user is enrolled in the course
        from models.enrollment import Enrollment
        enrollment = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=session.course_id
        ).first()
        
        return enrollment is not None
    
    @staticmethod
    def _can_join_session(session: LiveSession, user_id: int) -> bool:
        """Check if user can join session"""
        if not LiveSessionService._can_access_session(session, user_id):
            return False
        
        # Session must be live
        if session.status != 'live':
            return False
        
        # Check participant limit
        current_participants = LiveSessionParticipant.query.filter_by(
            session_id=session.id,
            leave_time=None
        ).count()
        
        return current_participants < session.max_participants