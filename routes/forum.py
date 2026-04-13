from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from services.forum_service import ForumService
from models.forum import ForumCategory, Forum, ForumThread, ForumPost, ForumSubscription
from models.course import Course
from models.user import User
from extensions import db
from forms import ForumCategoryForm, ForumForm, ThreadForm, PostForm, SearchForm
from datetime import datetime

forum = Blueprint('forum', __name__, url_prefix='/forum')

@forum.route('/')
def index():
    """Forum home page - show all categories"""
    course_id = request.args.get('course_id', type=int)
    categories = ForumService.get_categories(course_id)
    
    # Get forum statistics
    total_threads = ForumThread.query.count()
    total_posts = ForumPost.query.count()
    total_users = db.session.query(User).join(ForumPost).distinct().count()
    
    # Get latest activity
    latest_posts = db.session.query(ForumPost, ForumThread, User).join(
        ForumThread, ForumPost.thread_id == ForumThread.id
    ).join(
        User, ForumPost.user_id == User.id
    ).order_by(ForumPost.created_at.desc()).limit(10).all()
    
    return render_template('forum/index.html',
                         categories=categories,
                         total_threads=total_threads,
                         total_posts=total_posts,
                         total_users=total_users,
                         latest_posts=latest_posts)

@forum.route('/category/<int:category_id>')
def view_category(category_id):
    """View forums in a category"""
    category = ForumCategory.query.get_or_404(category_id)
    forums = ForumService.get_forums(category_id)
    
    return render_template('forum/category.html',
                         category=category,
                         forums=forums)

@forum.route('/forum/<int:forum_id>')
def view_forum(forum_id):
    """View threads in a forum"""
    forum = Forum.query.get_or_404(forum_id)
    
    page = request.args.get('page', 1, type=int)
    sort_by = request.args.get('sort', 'last_activity')
    
    result = ForumService.get_threads(forum_id, page, sort_by=sort_by)
    
    return render_template('forum/forum.html',
                         forum=forum,
                         threads=result['threads'],
                         pagination=result['pagination'],
                         sort_by=sort_by)

@forum.route('/thread/<int:thread_id>')
def view_thread(thread_id):
    """View a thread and its posts"""
    page = request.args.get('page', 1, type=int)
    result = ForumService.get_thread_posts(thread_id, page)
    
    if not result['thread']:
        flash('Thread not found.', 'danger')
        return redirect(url_for('forum.index'))
    
    # Check if user is subscribed
    is_subscribed = False
    if current_user.is_authenticated:
        subscription = ForumSubscription.query.filter_by(
            user_id=current_user.id,
            thread_id=thread_id
        ).first()
        is_subscribed = subscription is not None
    
    return render_template('forum/thread.html',
                         thread=result['thread'],
                         posts=result['posts'],
                         pagination=result['pagination'],
                         is_subscribed=is_subscribed)

@forum.route('/create-category', methods=['GET', 'POST'])
@login_required
def create_category():
    """Create a new forum category"""
    if current_user.role not in ['admin', 'instructor']:
        flash('Only admins and instructors can create categories.', 'danger')
        return redirect(url_for('forum.index'))
    
    form = ForumCategoryForm()
    
    if form.validate_on_submit():
        try:
            category = ForumService.create_category(
                name=form.name.data,
                description=form.description.data,
                course_id=form.course_id.data if form.course_id.data else None,
                color=form.color.data,
                icon=form.icon.data,
                is_private=form.is_private.data,
                can_post=form.can_post.data,
                can_reply=form.can_reply.data,
                require_moderation=form.require_moderation.data
            )
            
            flash('Category created successfully!', 'success')
            return redirect(url_for('forum.view_category', category_id=category.id))
            
        except Exception as e:
            current_app.logger.error(f"Error creating category: {str(e)}")
            flash('Error creating category. Please try again.', 'danger')
    
    return render_template('forum/create_category.html', form=form)

@forum.route('/create-forum/<int:category_id>', methods=['GET', 'POST'])
@login_required
def create_forum(category_id):
    """Create a new forum in a category"""
    category = ForumCategory.query.get_or_404(category_id)
    
    # Check permissions
    if not category.can_post:
        flash('You cannot create forums in this category.', 'danger')
        return redirect(url_for('forum.view_category', category_id=category_id))
    
    if current_user.role not in ['admin', 'instructor']:
        flash('Only admins and instructors can create forums.', 'danger')
        return redirect(url_for('forum.view_category', category_id=category_id))
    
    form = ForumForm()
    
    if form.validate_on_submit():
        try:
            forum = ForumService.create_forum(
                category_id=category_id,
                title=form.title.data,
                description=form.description.data,
                is_pinned=form.is_pinned.data,
                is_announcement=form.is_announcement.data
            )
            
            flash('Forum created successfully!', 'success')
            return redirect(url_for('forum.view_forum', forum_id=forum.id))
            
        except Exception as e:
            current_app.logger.error(f"Error creating forum: {str(e)}")
            flash('Error creating forum. Please try again.', 'danger')
    
    return render_template('forum/create_forum.html', category=category, form=form)

@forum.route('/create-thread/<int:forum_id>', methods=['GET', 'POST'])
@login_required
def create_thread(forum_id):
    """Create a new thread in a forum"""
    forum = Forum.query.get_or_404(forum_id)
    
    # Check permissions
    if forum.is_locked:
        flash('This forum is locked.', 'danger')
        return redirect(url_for('forum.view_forum', forum_id=forum_id))
    
    category = forum.category
    if not category.can_post:
        flash('You cannot create threads in this forum.', 'danger')
        return redirect(url_for('forum.view_forum', forum_id=forum_id))
    
    form = ThreadForm()
    
    if form.validate_on_submit():
        try:
            tags = [tag.strip() for tag in form.tags.data.split(',') if tag.strip()]
            
            thread = ForumService.create_thread(
                forum_id=forum_id,
                user_id=current_user.id,
                title=form.title.data,
                content=form.content.data,
                tags=tags,
                is_pinned=form.is_pinned.data if current_user.role in ['admin', 'moderator'] else False
            )
            
            flash('Thread created successfully!', 'success')
            return redirect(url_for('forum.view_thread', thread_id=thread.id))
            
        except Exception as e:
            current_app.logger.error(f"Error creating thread: {str(e)}")
            flash('Error creating thread. Please try again.', 'danger')
    
    return render_template('forum/create_thread.html', forum=forum, form=form)

@forum.route('/reply/<int:thread_id>', methods=['POST'])
@login_required
def create_post(thread_id):
    """Create a reply to a thread"""
    thread = ForumThread.query.get_or_404(thread_id)
    
    # Check permissions
    if thread.is_locked:
        return jsonify({'error': 'Thread is locked'}), 403
    
    if not thread.forum.category.can_reply:
        return jsonify({'error': 'You cannot reply in this forum'}), 403
    
    content = request.form.get('content', '').strip()
    parent_post_id = request.form.get('parent_post_id', type=int)
    
    if not content:
        return jsonify({'error': 'Content cannot be empty'}), 400
    
    try:
        post = ForumService.create_post(
            thread_id=thread_id,
            user_id=current_user.id,
            content=content,
            parent_post_id=parent_post_id
        )
        
        return jsonify({
            'success': True,
            'post': post.to_dict(),
            'user': current_user.username
        })
        
    except Exception as e:
        current_app.logger.error(f"Error creating post: {str(e)}")
        return jsonify({'error': 'Error creating post'}), 500

@forum.route('/edit-post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    """Edit a forum post"""
    post = ForumPost.query.get_or_404(post_id)
    
    # Check permissions
    if post.user_id != current_user.id and current_user.role not in ['admin', 'moderator']:
        flash('You can only edit your own posts.', 'danger')
        return redirect(url_for('forum.view_thread', thread_id=post.thread_id))
    
    if post.is_answer:
        flash('Cannot edit a post that is marked as answer.', 'danger')
        return redirect(url_for('forum.view_thread', thread_id=post.thread_id))
    
    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        
        if not content:
            flash('Content cannot be empty.', 'danger')
            return render_template('forum/edit_post.html', post=post, content=content)
        
        try:
            post.content = content
            post.is_edited = True
            post.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('Post updated successfully!', 'success')
            return redirect(url_for('forum.view_thread', thread_id=post.thread_id))
            
        except Exception as e:
            current_app.logger.error(f"Error updating post: {str(e)}")
            flash('Error updating post. Please try again.', 'danger')
    
    return render_template('forum/edit_post.html', post=post, content=post.content)

@forum.route('/delete-post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    """Delete a forum post"""
    post = ForumPost.query.get_or_404(post_id)
    
    # Check permissions
    if post.user_id != current_user.id and current_user.role not in ['admin', 'moderator']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Cannot delete if it has replies (unless admin/moderator)
    if post.replies and current_user.role not in ['admin', 'moderator']:
        return jsonify({'error': 'Cannot delete post with replies'}), 400
    
    try:
        # Soft delete
        post.is_deleted = True
        post.content = '[This post has been deleted]'
        
        # Update thread reply count
        thread = post.thread
        thread.reply_count = max(0, thread.reply_count - 1)
        
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        current_app.logger.error(f"Error deleting post: {str(e)}")
        return jsonify({'error': 'Error deleting post'}), 500

@forum.route('/react/<int:post_id>', methods=['POST'])
@login_required
def toggle_reaction(post_id):
    """Toggle reaction on a post"""
    reaction_type = request.form.get('reaction_type', 'like')
    
    if reaction_type not in ['like', 'dislike']:
        return jsonify({'error': 'Invalid reaction type'}), 400
    
    result = ForumService.toggle_reaction(post_id, current_user.id, reaction_type)
    return jsonify(result)

@forum.route('/mark-answer/<int:post_id>', methods=['POST'])
@login_required
def mark_as_answer(post_id):
    """Mark a post as the best answer"""
    success = ForumService.mark_as_answer(post_id, current_user.id)
    
    if success:
        return jsonify({'success': True})
    else:
        return jsonify({'error': 'Unauthorized'}), 403

@forum.route('/subscribe/<int:thread_id>', methods=['POST'])
@login_required
def subscribe_thread(thread_id):
    """Subscribe to a thread"""
    notification_type = request.form.get('notification_type', 'all')
    ForumService.subscribe_to_thread(thread_id, current_user.id, notification_type)
    return jsonify({'success': True})

@forum.route('/unsubscribe/<int:thread_id>', methods=['POST'])
@login_required
def unsubscribe_thread(thread_id):
    """Unsubscribe from a thread"""
    ForumService.unsubscribe_from_thread(thread_id, current_user.id)
    return jsonify({'success': True})

@forum.route('/search')
def search():
    """Search forums and threads"""
    form = SearchForm()
    query = request.args.get('q', '').strip()
    category_id = request.args.get('category_id', type=int)
    course_id = request.args.get('course_id', type=int)
    
    results = []
    if query:
        results = ForumService.search_forums(query, category_id, course_id)
    
    # Get categories for filter
    categories = ForumService.get_categories(course_id)
    
    return render_template('forum/search.html',
                         form=form,
                         query=query,
                         results=results,
                         categories=categories,
                         selected_category=category_id)

@forum.route('/my-subscriptions')
@login_required
def my_subscriptions():
    """View user's forum subscriptions"""
    subscriptions = ForumService.get_user_subscriptions(current_user.id)
    
    return render_template('forum/subscriptions.html',
                         subscriptions=subscriptions)

@forum.route('/tags')
def popular_tags():
    """View popular tags"""
    tags = ForumService.get_popular_tags(50)
    
    return render_template('forum/tags.html', tags=tags)

@forum.route('/tag/<tag_name>')
def view_by_tag(tag_name):
    """View threads with a specific tag"""
    page = request.args.get('page', 1, type=int)
    
    # Search for threads with this tag
    threads = ForumThread.query.filter(
        ForumThread.tags.like(f'%{tag_name}%')
    ).order_by(desc(ForumThread.last_activity)).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('forum/by_tag.html',
                         tag_name=tag_name,
                         threads=threads)