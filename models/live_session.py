from datetime import datetime, timedelta
from extensions import db
from models.user import User
from models.course import Course

class LiveSession(db.Model):
    __tablename__ = 'live_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # Session details
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    instructor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Schedule
    scheduled_start = db.Column(db.DateTime, nullable=False)
    scheduled_end = db.Column(db.DateTime, nullable=False)
    actual_start = db.Column(db.DateTime)
    actual_end = db.Column(db.DateTime)
    
    # Session settings
    max_participants = db.Column(db.Integer, default=50)
    is_recorded = db.Column(db.Boolean, default=False)
    recording_url = db.Column(db.String(500))
    allow_chat = db.Column(db.Boolean, default=True)
    allow_screen_share = db.Column(db.Boolean, default=True)
    require_moderation = db.Column(db.Boolean, default=False)
    
    # Session status
    status = db.Column(db.String(20), default='scheduled')  # scheduled, live, ended, cancelled
    
    # Meeting details
    meeting_id = db.Column(db.String(100), unique=True, nullable=False)
    meeting_url = db.Column(db.String(500), nullable=False)
    host_join_url = db.Column(db.String(500))
    password = db.Column(db.String(50))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    course = db.relationship('Course', backref='live_sessions')
    instructor = db.relationship('User', backref='hosted_sessions')
    participants = db.relationship('LiveSessionParticipant', backref='session', cascade='all, delete-orphan')
    recordings = db.relationship('LiveSessionRecording', backref='session', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'course_id': self.course_id,
            'instructor_id': self.instructor_id,
            'scheduled_start': self.scheduled_start.isoformat() if self.scheduled_start else None,
            'scheduled_end': self.scheduled_end.isoformat() if self.scheduled_end else None,
            'actual_start': self.actual_start.isoformat() if self.actual_start else None,
            'actual_end': self.actual_end.isoformat() if self.actual_end else None,
            'max_participants': self.max_participants,
            'is_recorded': self.is_recorded,
            'recording_url': self.recording_url,
            'allow_chat': self.allow_chat,
            'allow_screen_share': self.allow_screen_share,
            'require_moderation': self.require_moderation,
            'status': self.status,
            'meeting_id': self.meeting_id,
            'meeting_url': self.meeting_url,
            'host_join_url': self.host_join_url,
            'password': self.password,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'participant_count': len(self.participants)
        }
    
    @property
    def is_live(self):
        return self.status == 'live'
    
    @property
    def is_scheduled(self):
        return self.status == 'scheduled' and self.scheduled_start > datetime.utcnow()
    
    @property
    def duration_minutes(self):
        if self.actual_start and self.actual_end:
            return int((self.actual_end - self.actual_start).total_seconds() / 60)
        elif self.scheduled_start and self.scheduled_end:
            return int((self.scheduled_end - self.scheduled_start).total_seconds() / 60)
        return 0

class LiveSessionParticipant(db.Model):
    __tablename__ = 'live_session_participants'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('live_sessions.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Participation details
    join_time = db.Column(db.DateTime, nullable=False)
    leave_time = db.Column(db.DateTime)
    duration_seconds = db.Column(db.Integer, default=0)
    
    # Participant role
    role = db.Column(db.String(20), default='participant')  # host, co-host, participant, audience
    
    # Status
    status = db.Column(db.String(20), default='joined')  # joined, left, kicked
    
    # Media settings
    audio_enabled = db.Column(db.Boolean, default=True)
    video_enabled = db.Column(db.Boolean, default=True)
    screen_sharing = db.Column(db.Boolean, default=False)
    
    # Quality metrics
    connection_quality = db.Column(db.String(10), default='good')  # excellent, good, poor, bad
    bandwidth_kbps = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='live_session_participations')
    
    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'user_id': self.user_id,
            'join_time': self.join_time.isoformat() if self.join_time else None,
            'leave_time': self.leave_time.isoformat() if self.leave_time else None,
            'duration_seconds': self.duration_seconds,
            'role': self.role,
            'status': self.status,
            'audio_enabled': self.audio_enabled,
            'video_enabled': self.video_enabled,
            'screen_sharing': self.screen_sharing,
            'connection_quality': self.connection_quality,
            'bandwidth_kbps': self.bandwidth_kbps,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class LiveSessionRecording(db.Model):
    __tablename__ = 'live_session_recordings'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('live_sessions.id'), nullable=False)
    
    # Recording details
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    file_path = db.Column(db.String(500), nullable=False)
    file_size_mb = db.Column(db.Float)
    duration_seconds = db.Column(db.Integer)
    
    # Recording settings
    record_audio = db.Column(db.Boolean, default=True)
    record_video = db.Column(db.Boolean, default=True)
    record_chat = db.Column(db.Boolean, default=True)
    record_screen_share = db.Column(db.Boolean, default=True)
    
    # Processing status
    status = db.Column(db.String(20), default='processing')  # processing, ready, failed, deleted
    
    # Access control
    is_public = db.Column(db.Boolean, default=False)
    access_password = db.Column(db.String(50))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'title': self.title,
            'description': self.description,
            'file_path': self.file_path,
            'file_size_mb': self.file_size_mb,
            'duration_seconds': self.duration_seconds,
            'record_audio': self.record_audio,
            'record_video': self.record_video,
            'record_chat': self.record_chat,
            'record_screen_share': self.record_screen_share,
            'status': self.status,
            'is_public': self.is_public,
            'access_password': self.access_password,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None
        }

class LiveSessionChat(db.Model):
    __tablename__ = 'live_session_chats'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('live_sessions.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Message details
    message = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(20), default='text')  # text, emoji, file, system
    
    # Message metadata
    is_private = db.Column(db.Boolean, default=False)
    target_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reply_to_id = db.Column(db.Integer, db.ForeignKey('live_session_chats.id'))
    
    # Moderation
    is_deleted = db.Column(db.Boolean, default=False)
    moderated_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    moderation_reason = db.Column(db.String(200))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', foreign_keys=[user_id], backref='live_chat_messages')
    target_user = db.relationship('User', foreign_keys=[target_user_id])
    moderated_by = db.relationship('User', foreign_keys=[moderated_by_id])
    replies = db.relationship('LiveSessionChat', backref=db.backref('reply_to', remote_side=[id]))
    
    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'user_id': self.user_id,
            'message': self.message,
            'message_type': self.message_type,
            'is_private': self.is_private,
            'target_user_id': self.target_user_id,
            'reply_to_id': self.reply_to_id,
            'is_deleted': self.is_deleted,
            'moderated_by_id': self.moderated_by_id,
            'moderation_reason': self.moderation_reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }