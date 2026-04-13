"""
Gamification Tasks - Background processing for gamification features
"""

from celery import current_task
from app.celery_config import celery
from app.models.gamification import Achievement, UserAchievement, PointsTransaction, Challenge, UserChallenge
from app.models.user import User
from app.models.analytics import ActivityAnalytics
from app import db
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

@celery.task
def calculate_learning_streaks():
    """Calculate learning streaks for all users"""
    try:
        logger.info("Calculating learning streaks for all users")
        
        users = User.query.all()
        updated_count = 0
        
        for user in users:
            streak = calculate_user_streak(user.id)
            
            if streak != user.learning_streak:
                user.learning_streak = streak
                user.streak_last_updated = datetime.utcnow()
                updated_count += 1
                
                # Check for streak achievements
                check_streak_achievements.delay(user.id, streak)
        
        db.session.commit()
        logger.info(f"Updated streaks for {updated_count} users")
        return {'updated_count': updated_count}
        
    except Exception as e:
        logger.error(f"Error calculating learning streaks: {str(e)}")
        db.session.rollback()

@celery.task
def calculate_user_streak(user_id):
    """Calculate learning streak for a specific user"""
    try:
        # Get daily activities for the last 30 days
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        
        daily_activities = db.session.query(
            func.date(ActivityAnalytics.timestamp).label('date')
        ).filter(
            ActivityAnalytics.user_id == user_id,
            ActivityAnalytics.timestamp >= start_date
        ).distinct().all()
        
        if not daily_activities:
            return 0
        
        # Convert to set of dates
        activity_dates = {date for date, in daily_activities}
        
        # Calculate streak from today backwards
        streak = 0
        current_date = end_date.date()
        
        while current_date in activity_dates or current_date == end_date.date():
            if current_date in activity_dates:
                streak += 1
                current_date -= timedelta(days=1)
            else:
                # Allow one missed day for streak maintenance
                if streak > 0:
                    streak += 1
                    current_date -= timedelta(days=1)
                    if current_date not in activity_dates:
                        break
                else:
                    break
        
        return streak
        
    except Exception as e:
        logger.error(f"Error calculating streak for user {user_id}: {str(e)}")
        return 0

@celery.task
def check_streak_achievements(user_id, streak):
    """Check and award streak-based achievements"""
    try:
        # Get streak achievements
        streak_achievements = Achievement.query.filter(
            Achievement.type == 'streak',
            Achievement.is_active == True
        ).all()
        
        for achievement in streak_achievements:
            # Check if user meets the criteria
            if streak >= achievement.requirement_value:
                # Check if user already has this achievement
                existing = UserAchievement.query.filter_by(
                    user_id=user_id,
                    achievement_id=achievement.id
                ).first()
                
                if not existing:
                    # Award achievement
                    award_achievement.delay(user_id, achievement.id)
        
    except Exception as e:
        logger.error(f"Error checking streak achievements for user {user_id}: {str(e)}")

@celery.task
def award_achievement(user_id, achievement_id):
    """Award an achievement to a user"""
    try:
        # Check if already awarded
        existing = UserAchievement.query.filter_by(
            user_id=user_id,
            achievement_id=achievement_id
        ).first()
        
        if existing:
            return {'status': 'already_awarded'}
        
        # Get achievement details
        achievement = Achievement.query.get(achievement_id)
        user = User.query.get(user_id)
        
        if not achievement or not user:
            return {'status': 'not_found'}
        
        # Create user achievement record
        user_achievement = UserAchievement(
            user_id=user_id,
            achievement_id=achievement_id,
            unlocked_at=datetime.utcnow(),
            notified=False
        )
        
        db.session.add(user_achievement)
        
        # Award points
        if achievement.points > 0:
            add_points.delay(user_id, achievement.points, f'achievement_{achievement.name}')
        
        # Update user stats
        user.total_achievements = (user.total_achievements or 0) + 1
        user.total_points = (user.total_points or 0) + achievement.points
        
        db.session.commit()
        
        # Send notification
        send_achievement_notification.delay(user_id, achievement_id)
        
        logger.info(f"Awarded achievement {achievement.name} to user {user_id}")
        return {'status': 'awarded', 'achievement': achievement.name}
        
    except Exception as e:
        logger.error(f"Error awarding achievement {achievement_id} to user {user_id}: {str(e)}")
        db.session.rollback()

@celery.task
def add_points(user_id, points, reason):
    """Add points to a user's account"""
    try:
        user = User.query.get(user_id)
        if not user:
            return {'status': 'user_not_found'}
        
        # Create points transaction
        transaction = PointsTransaction(
            user_id=user_id,
            points=points,
            transaction_type='earned',
            reason=reason,
            created_at=datetime.utcnow()
        )
        
        db.session.add(transaction)
        
        # Update user points
        user.total_points = (user.total_points or 0) + points
        
        db.session.commit()
        
        # Check for point-based achievements
        check_point_achievements.delay(user_id, user.total_points)
        
        logger.info(f"Added {points} points to user {user_id} for {reason}")
        return {'status': 'success', 'new_total': user.total_points}
        
    except Exception as e:
        logger.error(f"Error adding points to user {user_id}: {str(e)}")
        db.session.rollback()

@celery.task
def check_point_achievements(user_id, total_points):
    """Check and award point-based achievements"""
    try:
        point_achievements = Achievement.query.filter(
            Achievement.type == 'points',
            Achievement.is_active == True
        ).all()
        
        for achievement in point_achievements:
            if total_points >= achievement.requirement_value:
                existing = UserAchievement.query.filter_by(
                    user_id=user_id,
                    achievement_id=achievement.id
                ).first()
                
                if not existing:
                    award_achievement.delay(user_id, achievement.id)
        
    except Exception as e:
        logger.error(f"Error checking point achievements for user {user_id}: {str(e)}")

@celery.task
def update_leaderboards():
    """Update leaderboard rankings"""
    try:
        logger.info("Updating leaderboards")
        
        # Update global leaderboard
        users = User.query.filter(User.total_points > 0).order_by(User.total_points.desc()).all()
        
        for rank, user in enumerate(users, 1):
            user.global_rank = rank
        
        # Update other leaderboard types
        # TODO: Implement weekly, monthly, and category leaderboards
        
        db.session.commit()
        logger.info(f"Updated leaderboards for {len(users)} users")
        return {'updated_users': len(users)}
        
    except Exception as e:
        logger.error(f"Error updating leaderboards: {str(e)}")
        db.session.rollback()

@celery.task
def process_challenges():
    """Process active challenges and award completions"""
    try:
        logger.info("Processing challenges")
        
        # Get active challenges
        active_challenges = Challenge.query.filter(
            Challenge.is_active == True,
            Challenge.end_date >= datetime.utcnow()
        ).all()
        
        processed_count = 0
        
        for challenge in active_challenges:
            # Get users participating in this challenge
            participants = UserChallenge.query.filter_by(
                challenge_id=challenge.id
            ).all()
            
            for participant in participants:
                # Check if user has completed the challenge
                if check_challenge_completion(participant.user_id, challenge):
                    # Award challenge completion
                    complete_challenge.delay(participant.user_id, challenge.id)
                    processed_count += 1
        
        logger.info(f"Processed {processed_count} challenge completions")
        return {'processed_count': processed_count}
        
    except Exception as e:
        logger.error(f"Error processing challenges: {str(e)}")

@celery.task
def complete_challenge(user_id, challenge_id):
    """Mark a challenge as completed for a user"""
    try:
        user_challenge = UserChallenge.query.filter_by(
            user_id=user_id,
            challenge_id=challenge_id
        ).first()
        
        if not user_challenge or user_challenge.completed:
            return {'status': 'not_found_or_already_completed'}
        
        challenge = Challenge.query.get(challenge_id)
        user = User.query.get(user_id)
        
        # Mark as completed
        user_challenge.completed = True
        user_challenge.completed_at = datetime.utcnow()
        
        # Award points
        if challenge.points > 0:
            add_points.delay(user_id, challenge.points, f'challenge_{challenge.name}')
        
        # Award bonus points if completed early
        if datetime.utcnow() < challenge.end_date - timedelta(days=1):
            bonus_points = int(challenge.points * 0.2)  # 20% bonus
            add_points.delay(user_id, bonus_points, f'challenge_bonus_{challenge.name}')
        
        db.session.commit()
        
        logger.info(f"User {user_id} completed challenge {challenge.name}")
        return {'status': 'completed'}
        
    except Exception as e:
        logger.error(f"Error completing challenge {challenge_id} for user {user_id}: {str(e)}")
        db.session.rollback()

@celery.task
def check_challenge_completion(user_id, challenge):
    """Check if a user has completed a challenge"""
    try:
        # This would contain the logic to check if a user meets the challenge criteria
        # For now, it's a placeholder
        
        if challenge.type == 'login_streak':
            # Check login streak
            user = User.query.get(user_id)
            return user.learning_streak >= challenge.requirement_value
        
        elif challenge.type == 'course_completion':
            # Check course completions
            # TODO: Implement course completion check
            return False
        
        elif challenge.type == 'points_earned':
            # Check points earned in challenge period
            # TODO: Implement points period check
            return False
        
        return False
        
    except Exception as e:
        logger.error(f"Error checking challenge completion for user {user_id}: {str(e)}")
        return False

@celery.task
def reset_daily_challenges():
    """Reset daily challenges and create new ones"""
    try:
        logger.info("Resetting daily challenges")
        
        # Deactivate yesterday's daily challenges
        yesterday = datetime.utcnow() - timedelta(days=1)
        old_challenges = Challenge.query.filter(
            Challenge.type == 'daily',
            Challenge.end_date < yesterday
        ).all()
        
        for challenge in old_challenges:
            challenge.is_active = False
        
        # Create new daily challenges
        # TODO: Implement daily challenge generation
        
        db.session.commit()
        logger.info("Reset daily challenges completed")
        
    except Exception as e:
        logger.error(f"Error resetting daily challenges: {str(e)}")
        db.session.rollback()

@celery.task
def send_achievement_notification(user_id, achievement_id):
    """Send achievement notification email"""
    try:
        from app.tasks.emails import send_achievement_notifications
        # This would trigger the email notification
        # The actual email sending is handled by the emails tasks
        logger.info(f"Triggered achievement notification for user {user_id}, achievement {achievement_id}")
        
    except Exception as e:
        logger.error(f"Error sending achievement notification: {str(e)}")