from datetime import datetime, timedelta
from typing import List, Dict, Optional
from sqlalchemy import func, and_, or_, desc
from models.forum import ForumCategory, Forum, ForumThread, ForumPost, ForumReaction, ForumSubscription
from models.user import User
from models.course import Course
from extensions import db
import json
import re

class ForumService:
    """Service for managing discussion forums"""
    
    @staticmethod
    def create_category(name: str, description: str = None, course_id: int = None, **kwargs) -> ForumCategory:
        """Create a new forum category"""
        category = ForumCategory(
            name=name,
            description=description,
            course_id=course_id,
            color=kwargs.get('color', '#007bff'),
            icon=kwargs.get('icon', 'comments'),
            is_private=kwargs.get('is_private', False),
            can_post=kwargs.get('can_post', True),
            can_reply=kwargs.get('can_reply', True),
            require_moderation=kwargs.get('require_moderation', False)
        )
        
        db.session.add(category)
        db.session.commit()
        
        return category
    
    @staticmethod
    def create_forum(category_id: int, title: str, description: str = None, **kwargs) -> Forum:
        """Create a new forum"""
        forum = Forum(
            category_id=category_id,
            title=title,
            description=description,
            is_pinned=kwargs.get('is_pinned', False),
            is_announcement=kwargs.get('is_announcement', False)
        )
        
        db.session.add(forum)
        db.session.commit()
        
        return forum
    
    @staticmethod
    def create_thread(forum_id: int, user_id: int, title: str, content: str, 
                     tags: List[str] = None, **kwargs) -> ForumThread:
        """Create a new forum thread"""
        thread = ForumThread(
            forum_id=forum_id,
            user_id=user_id,
            title=title,
            content=content,
            tags=','.join(tags) if tags else None,
            is_pinned=kwargs.get('is_pinned', False)
        )
        
        db.session.add(thread)
        
        # Update forum statistics
        forum = Forum.query.get(forum_id)
        forum.thread_count += 1
        
        db.session.commit()
        
        # Create initial post
        ForumService.create_post(thread.id, user_id, content)
        
        # Auto-subscribe thread creator
        ForumService.subscribe_to_thread(thread.id, user_id)
        
        return thread
    
    @staticmethod
    def create_post(thread_id: int, user_id: int, content: str, 
                   parent_post_id: int = None, **kwargs) -> ForumPost:
        """Create a new forum post"""
        post = ForumPost(
            thread_id=thread_id,
            user_id=user_id,
            content=content,
            parent_post_id=parent_post_id
        )
        
        db.session.add(post)
        
        # Update thread statistics
        thread = ForumThread.query.get(thread_id)
        thread.reply_count += 1
        thread.last_activity = datetime.utcnow()
        thread.last_post_id = post.id
        
        # Update forum statistics
        forum = Forum.query.get(thread.forum_id)
        forum.post_count += 1
        forum.last_post_id = post.id
        
        # Update parent post reply count if this is a reply
        if parent_post_id:
            parent_post = ForumPost.query.get(parent_post_id)
            if parent_post:
                parent_post.reply_count += 1
        
        db.session.commit()
        
        # Notify subscribers
        ForumService._notify_thread_subscribers(thread, post, user_id)
        
        return post
    
    @staticmethod
    def get_categories(course_id: int = None) -> List[ForumCategory]:
        """Get forum categories"""
        query = ForumCategory.query
        
        if course_id:
            query = query.filter_by(course_id=course_id)
        else:
            query = query.filter(ForumCategory.course_id.is_(None))
        
        return query.order_by(ForumCategory.sort_order, ForumCategory.name).all()
    
    @staticmethod
    def get_forums(category_id: int = None, include_stats: bool = True) -> List[Dict]:
        """Get forums with optional statistics"""
        query = Forum.query
        
        if category_id:
            query = query.filter_by(category_id=category_id)
        
        forums = query.order_by(
            Forum.is_pinned.desc(),
            Forum.is_announcement.desc(),
            Forum.updated_at.desc()
        ).all()
        
        if not include_stats:
            return [forum.to_dict() for forum in forums]
        
        # Add statistics
        result = []
        for forum in forums:
            forum_data = forum.to_dict()
            
            # Get latest post info
            if forum.last_post:
                forum_data['last_post'] = {
                    'id': forum.last_post.id,
                    'user': forum.last_post.user.username,
                    'created_at': forum.last_post.created_at.isoformat(),
                    'thread_title': forum.last_post.thread.title
                }
            
            # Get recent activity
            recent_threads = db.session.query(ForumThread).filter_by(
                forum_id=forum.id
            ).order_by(desc(ForumThread.last_activity)).limit(3).all()
            
            forum_data['recent_threads'] = [thread.to_dict() for thread in recent_threads]
            result.append(forum_data)
        
        return result
    
    @staticmethod
    def get_threads(forum_id: int, page: int = 1, per_page: int = 20, 
                   sort_by: str = 'last_activity') -> Dict:
        """Get threads in a forum with pagination"""
        query = ForumThread.query.filter_by(forum_id=forum_id)
        
        # Apply sorting
        if sort_by == 'last_activity':
            query = query.order_by(
                ForumThread.is_pinned.desc(),
                desc(ForumThread.last_activity)
            )
        elif sort_by == 'created':
            query = query.order_by(
                ForumThread.is_pinned.desc(),
                desc(ForumThread.created_at)
            )
        elif sort_by == 'replies':
            query = query.order_by(
                ForumThread.is_pinned.desc(),
                desc(ForumThread.reply_count)
            )
        elif sort_by == 'views':
            query = query.order_by(
                ForumThread.is_pinned.desc(),
                desc(ForumThread.view_count)
            )
        
        # Paginate
        pagination = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Add last post info
        threads_data = []
        for thread in pagination.items:
            thread_data = thread.to_dict()
            
            if thread.last_post:
                thread_data['last_post'] = {
                    'id': thread.last_post.id,
                    'user': thread.last_post.user.username,
                    'created_at': thread.last_post.created_at.isoformat()
                }
            
            threads_data.append(thread_data)
        
        return {
            'threads': threads_data,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_prev': pagination.has_prev,
                'has_next': pagination.has_next
            }
        }
    
    @staticmethod
    def get_thread_posts(thread_id: int, page: int = 1, per_page: int = 20) -> Dict:
        """Get posts in a thread with pagination"""
        # Increment view count
        thread = ForumThread.query.get(thread_id)
        if thread:
            thread.view_count += 1
            db.session.commit()
        
        # Get posts (top-level posts only)
        query = ForumPost.query.filter_by(
            thread_id=thread_id,
            parent_post_id=None,
            is_deleted=False
        ).order_by(ForumPost.created_at.asc())
        
        pagination = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        posts_data = []
        for post in pagination.items:
            post_data = post.to_dict()
            
            # Get replies for this post
            replies = ForumPost.query.filter_by(
                parent_post_id=post.id,
                is_deleted=False
            ).order_by(ForumPost.created_at.asc()).all()
            
            post_data['replies'] = [reply.to_dict() for reply in replies]
            
            # Get user's reaction if logged in
            # post_data['user_reaction'] = ForumService._get_user_reaction(post.id, user_id)
            
            posts_data.append(post_data)
        
        return {
            'posts': posts_data,
            'thread': thread.to_dict() if thread else None,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_prev': pagination.has_prev,
                'has_next': pagination.has_next
            }
        }
    
    @staticmethod
    def search_forums(query: str, category_id: int = None, course_id: int = None) -> List[Dict]:
        """Search forums and threads"""
        search_filter = or_(
            Forum.title.ilike(f'%{query}%'),
            Forum.description.ilike(f'%{query}%'),
            ForumThread.title.ilike(f'%{query}%'),
            ForumThread.content.ilike(f'%{query}%'),
            ForumPost.content.ilike(f'%{query}%')
        )
        
        db_query = db.session.query(ForumThread).join(Forum).join(ForumCategory)
        
        if category_id:
            db_query = db_query.filter(Forum.category_id == category_id)
        
        if course_id:
            db_query = db_query.filter(ForumCategory.course_id == course_id)
        
        threads = db_query.filter(search_filter).order_by(
            desc(ForumThread.last_activity)
        ).limit(50).all()
        
        results = []
        for thread in threads:
            results.append({
                'type': 'thread',
                'id': thread.id,
                'title': thread.title,
                'content': thread.content[:200] + '...' if len(thread.content) > 200 else thread.content,
                'forum': thread.forum.title,
                'category': thread.forum.category.name,
                'user': thread.user.username,
                'created_at': thread.created_at.isoformat(),
                'reply_count': thread.reply_count,
                'view_count': thread.view_count
            })
        
        return results
    
    @staticmethod
    def toggle_reaction(post_id: int, user_id: int, reaction_type: str) -> Dict:
        """Toggle a reaction on a post"""
        post = ForumPost.query.get_or_404(post_id)
        
        # Check if reaction already exists
        existing_reaction = ForumReaction.query.filter_by(
            post_id=post_id,
            user_id=user_id,
            reaction_type=reaction_type
        ).first()
        
        if existing_reaction:
            # Remove reaction
            db.session.delete(existing_reaction)
            
            # Update post counts
            if reaction_type == 'like':
                post.like_count -= 1
            elif reaction_type == 'dislike':
                post.dislike_count -= 1
        else:
            # Remove any existing reaction from this user on this post
            ForumReaction.query.filter_by(
                post_id=post_id,
                user_id=user_id
            ).delete()
            
            # Add new reaction
            reaction = ForumReaction(
                post_id=post_id,
                user_id=user_id,
                reaction_type=reaction_type
            )
            db.session.add(reaction)
            
            # Update post counts
            if reaction_type == 'like':
                post.like_count += 1
            elif reaction_type == 'dislike':
                post.dislike_count += 1
        
        db.session.commit()
        
        return {
            'like_count': post.like_count,
            'dislike_count': post.dislike_count,
            'user_reaction': reaction_type if not existing_reaction else None
        }
    
    @staticmethod
    def mark_as_answer(post_id: int, user_id: int) -> bool:
        """Mark a post as the best answer"""
        post = ForumPost.query.get_or_404(post_id)
        thread = post.thread
        
        # Check if user is thread author or has moderation rights
        if thread.user_id != user_id:
            # Check if user is moderator or admin
            user = User.query.get(user_id)
            if user.role not in ['admin', 'moderator']:
                return False
        
        # Remove previous answer if exists
        ForumPost.query.filter_by(
            thread_id=thread.id,
            is_answer=True
        ).update({'is_answer': False})
        
        # Mark new answer
        post.is_answer = True
        thread.is_solved = True
        
        db.session.commit()
        return True
    
    @staticmethod
    def subscribe_to_thread(thread_id: int, user_id: int, notification_type: str = 'all'):
        """Subscribe to a thread"""
        # Remove existing subscription
        ForumSubscription.query.filter_by(
            user_id=user_id,
            thread_id=thread_id
        ).delete()
        
        # Add new subscription
        subscription = ForumSubscription(
            user_id=user_id,
            thread_id=thread_id,
            notification_type=notification_type
        )
        
        db.session.add(subscription)
        db.session.commit()
    
    @staticmethod
    def unsubscribe_from_thread(thread_id: int, user_id: int):
        """Unsubscribe from a thread"""
        ForumSubscription.query.filter_by(
            user_id=user_id,
            thread_id=thread_id
        ).delete()
        db.session.commit()
    
    @staticmethod
    def get_user_subscriptions(user_id: int) -> List[Dict]:
        """Get user's forum subscriptions"""
        subscriptions = ForumSubscription.query.filter_by(user_id=user_id).all()
        
        result = []
        for sub in subscriptions:
            if sub.thread_id:
                thread = ForumThread.query.get(sub.thread_id)
                if thread:
                    result.append({
                        'type': 'thread',
                        'id': thread.id,
                        'title': thread.title,
                        'forum': thread.forum.title,
                        'last_activity': thread.last_activity.isoformat(),
                        'unread_count': ForumService._get_unread_count(thread.id, user_id)
                    })
        
        return result
    
    @staticmethod
    def _notify_thread_subscribers(thread: ForumThread, post: ForumPost, author_id: int):
        """Notify subscribers of new post"""
        subscribers = ForumSubscription.query.filter_by(
            thread_id=thread.id
        ).filter(ForumSubscription.user_id != author_id).all()
        
        for subscription in subscribers:
            # In production, this would send email/push notifications
            print(f"Notifying user {subscription.user_id} about new post in thread {thread.title}")
    
    @staticmethod
    def _get_unread_count(thread_id: int, user_id: int) -> int:
        """Get unread post count for a user in a thread"""
        # This would track last read time per user/thread
        # For now, return 0
        return 0
    
    @staticmethod
    def get_popular_tags(limit: int = 20) -> List[Dict]:
        """Get popular tags across all threads"""
        # This is a simplified version - in production you'd use proper tag counting
        threads = ForumThread.query.filter(ForumThread.tags.isnot(None)).all()
        
        tag_counts = {}
        for thread in threads:
            if thread.tags:
                tags = thread.tags.split(',')
                for tag in tags:
                    tag = tag.strip()
                    if tag:
                        tag_counts[tag] = tag_counts.get(tag, 0) + 1
        
        # Sort by count and return top tags
        sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        
        return [{'tag': tag, 'count': count} for tag, count in sorted_tags]