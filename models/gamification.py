from datetime import datetime, timedelta
from extensions import db
from models.user import User
from models.course import Course

class Achievement(db.Model):
    __tablename__ = 'achievements'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    icon = db.Column(db.String(50))  # Font Awesome icon class
    badge_color = db.Column(db.String(20), default='primary')  # Bootstrap color class
    
    # Achievement type and criteria
    achievement_type = db.Column(db.String(50), nullable=False)  # course_completion, quiz_score, streak, etc.
    criteria = db.Column(db.Text)  # JSON criteria for earning this achievement
    
    # Points and rewards
    points = db.Column(db.Integer, default=0)
    badge_url = db.Column(db.String(500))
    certificate_template = db.Column(db.String(200))
    
    # Visibility
    is_hidden = db.Column(db.Boolean, default=False)  # Hidden until earned
    is_active = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user_achievements = db.relationship('UserAchievement', backref='achievement', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'icon': self.icon,
            'badge_color': self.badge_color,
            'achievement_type': self.achievement_type,
            'criteria': self.criteria,
            'points': self.points,
            'badge_url': self.badge_url,
            'certificate_template': self.certificate_template,
            'is_hidden': self.is_hidden,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'earned_count': len(self.user_achievements)
        }

class UserAchievement(db.Model):
    __tablename__ = 'user_achievements'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    achievement_id = db.Column(db.Integer, db.ForeignKey('achievements.id'), nullable=False)
    
    # Earned details
    earned_at = db.Column(db.DateTime, default=datetime.utcnow)
    progress_data = db.Column(db.Text)  # JSON data about how it was earned
    
    # Sharing
    is_shared = db.Column(db.Boolean, default=False)
    shared_at = db.Column(db.DateTime)
    
    # Relationships
    user = db.relationship('User', backref='achievements')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'achievement_id': self.achievement_id,
            'earned_at': self.earned_at.isoformat() if self.earned_at else None,
            'progress_data': self.progress_data,
            'is_shared': self.is_shared,
            'shared_at': self.shared_at.isoformat() if self.shared_at else None
        }

class Leaderboard(db.Model):
    __tablename__ = 'leaderboards'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    # Leaderboard type
    leaderboard_type = db.Column(db.String(50), nullable=False)  # points, streak, courses_completed, etc.
    scope = db.Column(db.String(20), default='global')  # global, course, category
    
    # Associated entity (if not global)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    
    # Time period
    period_type = db.Column(db.String(20), default='all_time')  # all_time, monthly, weekly, daily
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    
    # Settings
    is_active = db.Column(db.Boolean, default=True)
    max_entries = db.Column(db.Integer, default=100)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    course = db.relationship('Course', backref='leaderboards')
    entries = db.relationship('LeaderboardEntry', backref='leaderboard', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'leaderboard_type': self.leaderboard_type,
            'scope': self.scope,
            'course_id': self.course_id,
            'period_type': self.period_type,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': self.is_active,
            'max_entries': self.max_entries,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'entry_count': len(self.entries)
        }

class LeaderboardEntry(db.Model):
    __tablename__ = 'leaderboard_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    leaderboard_id = db.Column(db.Integer, db.ForeignKey('leaderboards.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Score and ranking
    score = db.Column(db.Integer, default=0)
    rank = db.Column(db.Integer)
    previous_rank = db.Column(db.Integer)
    
    # Additional data
    metadata = db.Column(db.Text)  # JSON data for additional info
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='leaderboard_entries')
    
    def to_dict(self):
        return {
            'id': self.id,
            'leaderboard_id': self.leaderboard_id,
            'user_id': self.user_id,
            'score': self.score,
            'rank': self.rank,
            'previous_rank': self.previous_rank,
            'metadata': self.metadata,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class UserPoints(db.Model):
    __tablename__ = 'user_points'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Point details
    points = db.Column(db.Integer, default=0)
    total_earned = db.Column(db.Integer, default=0)
    total_spent = db.Column(db.Integer, default=0)
    
    # Level and experience
    level = db.Column(db.Integer, default=1)
    experience_points = db.Column(db.Integer, default=0)
    experience_to_next_level = db.Column(db.Integer, default=100)
    
    # Streaks
    current_streak = db.Column(db.Integer, default=0)  # Current consecutive days
    longest_streak = db.Column(db.Integer, default=0)  # Longest streak achieved
    last_activity_date = db.Column(db.Date)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='points_data')
    transactions = db.relationship('PointsTransaction', backref='user_points', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'points': self.points,
            'total_earned': self.total_earned,
            'total_spent': self.total_spent,
            'level': self.level,
            'experience_points': self.experience_points,
            'experience_to_next_level': self.experience_to_next_level,
            'current_streak': self.current_streak,
            'longest_streak': self.longest_streak,
            'last_activity_date': self.last_activity_date.isoformat() if self.last_activity_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def add_points(self, points, reason, reference_id=None, reference_type=None):
        """Add points to user account"""
        transaction = PointsTransaction(
            user_id=self.user_id,
            points=points,
            transaction_type='earned',
            reason=reason,
            reference_id=reference_id,
            reference_type=reference_type
        )
        
        self.points += points
        self.total_earned += points
        self.experience_points += points
        
        # Check for level up
        self._check_level_up()
        
        db.session.add(transaction)
        db.session.commit()
    
    def spend_points(self, points, reason, reference_id=None, reference_type=None):
        """Spend points from user account"""
        if self.points < points:
            return False
        
        transaction = PointsTransaction(
            user_id=self.user_id,
            points=-points,
            transaction_type='spent',
            reason=reason,
            reference_id=reference_id,
            reference_type=reference_type
        )
        
        self.points -= points
        self.total_spent += points
        
        db.session.add(transaction)
        db.session.commit()
        return True
    
    def _check_level_up(self):
        """Check if user has leveled up"""
        while self.experience_points >= self.experience_to_next_level:
            self.experience_points -= self.experience_to_next_level
            self.level += 1
            self.experience_to_next_level = self._calculate_experience_for_next_level()
    
    def _calculate_experience_for_next_level(self):
        """Calculate experience needed for next level"""
        return int(100 * (1.2 ** (self.level - 1)))

class PointsTransaction(db.Model):
    __tablename__ = 'points_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Transaction details
    points = db.Column(db.Integer, nullable=False)  # Can be negative for spending
    transaction_type = db.Column(db.String(20), nullable=False)  # earned, spent, admin_adjustment
    reason = db.Column(db.String(200), nullable=False)
    
    # Reference to what caused the transaction
    reference_id = db.Column(db.Integer)  # e.g., course_id, achievement_id
    reference_type = db.Column(db.String(50))  # e.g., course, achievement, quiz
    
    # Admin override
    admin_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    admin = db.relationship('User', foreign_keys=[admin_id])
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'points': self.points,
            'transaction_type': self.transaction_type,
            'reason': self.reason,
            'reference_id': self.reference_id,
            'reference_type': self.reference_type,
            'admin_id': self.admin_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Challenge(db.Model):
    __tablename__ = 'challenges'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # Challenge type and duration
    challenge_type = db.Column(db.String(50), nullable=False)  # daily, weekly, monthly, custom
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    
    # Challenge criteria
    criteria = db.Column(db.Text, nullable=False)  # JSON criteria
    
    # Rewards
    points_reward = db.Column(db.Integer, default=0)
    badge_reward = db.Column(db.String(200))  # Badge or achievement ID
    
    # Participation
    max_participants = db.Column(db.Integer)
    is_active = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    participants = db.relationship('ChallengeParticipant', backref='challenge', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'challenge_type': self.challenge_type,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'criteria': self.criteria,
            'points_reward': self.points_reward,
            'badge_reward': self.badge_reward,
            'max_participants': self.max_participants,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'participant_count': len(self.participants)
        }

class ChallengeParticipant(db.Model):
    __tablename__ = 'challenge_participants'
    
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Progress
    progress = db.Column(db.Integer, default=0)  # Current progress toward goal
    goal = db.Column(db.Integer, default=0)  # Target goal
    
    # Status
    status = db.Column(db.String(20), default='active')  # active, completed, failed
    
    # Completion details
    completed_at = db.Column(db.DateTime)
    reward_claimed = db.Column(db.Boolean, default=False)
    
    # Timestamps
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='challenge_participations')
    
    def to_dict(self):
        return {
            'id': self.id,
            'challenge_id': self.challenge_id,
            'user_id': self.user_id,
            'progress': self.progress,
            'goal': self.goal,
            'status': self.status,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'reward_claimed': self.reward_claimed,
            'joined_at': self.joined_at.isoformat() if self.joined_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }