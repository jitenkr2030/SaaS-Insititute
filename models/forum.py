from datetime import datetime, timedelta
from extensions import db
from models.user import User
from models.course import Course

class ForumCategory(db.Model):
    __tablename__ = 'forum_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    color = db.Column(db.String(7), default='#007bff')  # Hex color
    icon = db.Column(db.String(50), default='comments')
    
    # Category settings
    is_private = db.Column(db.Boolean, default=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))  # If course-specific
    sort_order = db.Column(db.Integer, default=0)
    
    # Permissions
    can_post = db.Column(db.Boolean, default=True)
    can_reply = db.Column(db.Boolean, default=True)
    require_moderation = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    course = db.relationship('Course', backref='forum_categories')
    forums = db.relationship('Forum', backref='category', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'color': self.color,
            'icon': self.icon,
            'is_private': self.is_private,
            'course_id': self.course_id,
            'sort_order': self.sort_order,
            'can_post': self.can_post,
            'can_reply': self.can_reply,
            'require_moderation': self.require_moderation,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'forum_count': len(self.forums)
        }

class Forum(db.Model):
    __tablename__ = 'forums'
    
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('forum_categories.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # Forum settings
    is_locked = db.Column(db.Boolean, default=False)
    is_pinned = db.Column(db.Boolean, default=False)
    is_announcement = db.Column(db.Boolean, default=False)
    
    # Statistics
    thread_count = db.Column(db.Integer, default=0)
    post_count = db.Column(db.Integer, default=0)
    last_post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    threads = db.relationship('ForumThread', backref='forum', cascade='all, delete-orphan')
    last_post = db.relationship('ForumPost', foreign_keys=[last_post_id])
    
    def to_dict(self):
        return {
            'id': self.id,
            'category_id': self.category_id,
            'title': self.title,
            'description': self.description,
            'is_locked': self.is_locked,
            'is_pinned': self.is_pinned,
            'is_announcement': self.is_announcement,
            'thread_count': self.thread_count,
            'post_count': self.post_count,
            'last_post_id': self.last_post_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class ForumThread(db.Model):
    __tablename__ = 'forum_threads'
    
    id = db.Column(db.Integer, primary_key=True)
    forum_id = db.Column(db.Integer, db.ForeignKey('forums.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Thread details
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    
    # Thread status
    is_locked = db.Column(db.Boolean, default=False)
    is_pinned = db.Column(db.Boolean, default=False)
    is_solved = db.Column(db.Boolean, default=False)
    
    # Statistics
    view_count = db.Column(db.Integer, default=0)
    reply_count = db.Column(db.Integer, default=0)
    last_post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'))
    
    # Tags
    tags = db.Column(db.String(500))  # Comma-separated tags
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='forum_threads')
    posts = db.relationship('ForumPost', backref='thread', cascade='all, delete-orphan')
    last_post = db.relationship('ForumPost', foreign_keys=[last_post_id])
    
    def to_dict(self):
        return {
            'id': self.id,
            'forum_id': self.forum_id,
            'user_id': self.user_id,
            'title': self.title,
            'content': self.content,
            'is_locked': self.is_locked,
            'is_pinned': self.is_pinned,
            'is_solved': self.is_solved,
            'view_count': self.view_count,
            'reply_count': self.reply_count,
            'last_post_id': self.last_post_id,
            'tags': self.tags.split(',') if self.tags else [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None
        }
    
    @property
    def tags_list(self):
        return self.tags.split(',') if self.tags else []
    
    @tags_list.setter
    def tags_list(self, value):
        self.tags = ','.join(value) if value else None

class ForumPost(db.Model):
    __tablename__ = 'forum_posts'
    
    id = db.Column(db.Integer, primary_key=True)
    thread_id = db.Column(db.Integer, db.ForeignKey('forum_threads.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Post content
    content = db.Column(db.Text, nullable=False)
    
    # Post status
    is_answer = db.Column(db.Boolean, default=False)  # Marked as best answer
    is_deleted = db.Column(db.Boolean, default=False)
    is_edited = db.Column(db.Boolean, default=False)
    
    # Moderation
    is_approved = db.Column(db.Boolean, default=True)
    moderated_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    moderation_reason = db.Column(db.String(200))
    
    # Reply information
    parent_post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'))  # For nested replies
    reply_count = db.Column(db.Integer, default=0)
    
    # Attachments
    attachments = db.Column(db.Text)  # JSON array of attachment info
    
    # Reactions
    like_count = db.Column(db.Integer, default=0)
    dislike_count = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', foreign_keys=[user_id], backref='forum_posts')
    moderated_by = db.relationship('User', foreign_keys=[moderated_by_id])
    parent_post = db.relationship('ForumPost', remote_side=[id], backref='replies')
    
    def to_dict(self):
        return {
            'id': self.id,
            'thread_id': self.thread_id,
            'user_id': self.user_id,
            'content': self.content,
            'is_answer': self.is_answer,
            'is_deleted': self.is_deleted,
            'is_edited': self.is_edited,
            'is_approved': self.is_approved,
            'moderated_by_id': self.moderated_by_id,
            'moderation_reason': self.moderation_reason,
            'parent_post_id': self.parent_post_id,
            'reply_count': self.reply_count,
            'attachments': json.loads(self.attachments) if self.attachments else [],
            'like_count': self.like_count,
            'dislike_count': self.dislike_count,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class ForumReaction(db.Model):
    __tablename__ = 'forum_reactions'
    
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Reaction type
    reaction_type = db.Column(db.String(20), nullable=False)  # like, dislike, heart, laugh, etc.
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    post = db.relationship('ForumPost', backref='reactions')
    user = db.relationship('User', backref='forum_reactions')
    
    # Unique constraint
    __table_args__ = (db.UniqueConstraint('post_id', 'user_id', 'reaction_type'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'post_id': self.post_id,
            'user_id': self.user_id,
            'reaction_type': self.reaction_type,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class ForumSubscription(db.Model):
    __tablename__ = 'forum_subscriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Subscription target
    thread_id = db.Column(db.Integer, db.ForeignKey('forum_threads.id'))
    forum_id = db.Column(db.Integer, db.ForeignKey('forums.id'))
    category_id = db.Column(db.Integer, db.ForeignKey('forum_categories.id'))
    
    # Notification settings
    notification_type = db.Column(db.String(20), default='all')  # all, replies, mentions
    email_notifications = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='forum_subscriptions')
    thread = db.relationship('ForumThread', backref='subscribers')
    forum = db.relationship('Forum', backref='subscribers')
    category = db.relationship('ForumCategory', backref='subscribers')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'thread_id': self.thread_id,
            'forum_id': self.forum_id,
            'category_id': self.category_id,
            'notification_type': self.notification_type,
            'email_notifications': self.email_notifications,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }