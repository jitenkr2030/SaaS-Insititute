from datetime import datetime, timedelta, date
from typing import List, Dict, Optional
from sqlalchemy import func, and_, or_, desc
from models.gamification import (
    Achievement, UserAchievement, Leaderboard, LeaderboardEntry,
    UserPoints, PointsTransaction, Challenge, ChallengeParticipant
)
from models.user import User
from models.course import Course, Enrollment
from models.quiz import QuizAttempt
from extensions import db
import json

class GamificationService:
    """Service for managing gamification features"""
    
    @staticmethod
    def initialize_user_points(user_id: int) -> UserPoints:
        """Initialize points for a new user"""
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points:
            user_points = UserPoints(
                user_id=user_id,
                points=0,
                level=1,
                experience_to_next_level=100
            )
            db.session.add(user_points)
            db.session.commit()
        
        return user_points
    
    @staticmethod
    def award_points(user_id: int, points: int, reason: str, 
                    reference_id: int = None, reference_type: str = None) -> bool:
        """Award points to a user"""
        if points <= 0:
            return False
        
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points:
            user_points = GamificationService.initialize_user_points(user_id)
        
        try:
            user_points.add_points(points, reason, reference_id, reference_type)
            
            # Update leaderboards
            GamificationService._update_leaderboards(user_id)
            
            # Check for achievements
            GamificationService.check_achievements(user_id)
            
            return True
            
        except Exception as e:
            db.session.rollback()
            print(f"Error awarding points: {str(e)}")
            return False
    
    @staticmethod
    def spend_points(user_id: int, points: int, reason: str,
                    reference_id: int = None, reference_type: str = None) -> bool:
        """Spend points from a user account"""
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points or user_points.points < points:
            return False
        
        try:
            success = user_points.spend_points(points, reason, reference_id, reference_type)
            
            # Update leaderboards
            if success:
                GamificationService._update_leaderboards(user_id)
            
            return success
            
        except Exception as e:
            db.session.rollback()
            print(f"Error spending points: {str(e)}")
            return False
    
    @staticmethod
    def update_activity_streak(user_id: int):
        """Update user's activity streak"""
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points:
            user_points = GamificationService.initialize_user_points(user_id)
        
        today = date.today()
        
        if user_points.last_activity_date:
            days_since_last = (today - user_points.last_activity_date).days
            
            if days_since_last == 1:
                # Continued streak
                user_points.current_streak += 1
                user_points.longest_streak = max(user_points.longest_streak, user_points.current_streak)
                
                # Award streak bonus points
                streak_bonus = min(user_points.current_streak * 5, 50)  # Max 50 points per day
                GamificationService.award_points(
                    user_id, streak_bonus, f"Daily streak bonus: {user_points.current_streak} days"
                )
                
            elif days_since_last > 1:
                # Streak broken
                user_points.current_streak = 1
        
        else:
            # First activity
            user_points.current_streak = 1
            user_points.longest_streak = 1
        
        user_points.last_activity_date = today
        db.session.commit()
        
        # Check for streak achievements
        GamificationService._check_streak_achievements(user_id)
    
    @staticmethod
    def create_achievement(name: str, description: str, achievement_type: str,
                          criteria: Dict, points: int = 0, **kwargs) -> Achievement:
        """Create a new achievement"""
        achievement = Achievement(
            name=name,
            description=description,
            achievement_type=achievement_type,
            criteria=json.dumps(criteria),
            points=points,
            icon=kwargs.get('icon', 'trophy'),
            badge_color=kwargs.get('badge_color', 'primary'),
            is_hidden=kwargs.get('is_hidden', False)
        )
        
        db.session.add(achievement)
        db.session.commit()
        
        return achievement
    
    @staticmethod
    def check_achievements(user_id: int):
        """Check and award achievements for a user"""
        user = User.query.get(user_id)
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        
        if not user_points:
            return
        
        # Get all active achievements the user hasn't earned
        earned_achievement_ids = [ua.achievement_id for ua in user.achievements]
        
        available_achievements = Achievement.query.filter(
            Achievement.is_active == True,
            ~Achievement.id.in_(earned_achievement_ids)
        ).all()
        
        for achievement in available_achievements:
            if GamificationService._check_achievement_criteria(user, achievement):
                # Award achievement
                user_achievement = UserAchievement(
                    user_id=user_id,
                    achievement_id=achievement.id,
                    progress_data=json.dumps({
                        'earned_at': datetime.utcnow().isoformat(),
                        'user_level': user_points.level,
                        'user_points': user_points.points
                    })
                )
                
                db.session.add(user_achievement)
                
                # Award achievement points
                if achievement.points > 0:
                    GamificationService.award_points(
                        user_id, achievement.points,
                        f"Achievement unlocked: {achievement.name}",
                        achievement.id, 'achievement'
                    )
        
        db.session.commit()
    
    @staticmethod
    def _check_achievement_criteria(user: User, achievement: Achievement) -> bool:
        """Check if user meets achievement criteria"""
        try:
            criteria = json.loads(achievement.criteria)
            achievement_type = achievement.achievement_type
            
            if achievement_type == 'course_completion':
                # Check number of completed courses
                required_count = criteria.get('course_count', 1)
                completed_count = Enrollment.query.filter_by(
                    user_id=user.id,
                    status='completed'
                ).count()
                
                return completed_count >= required_count
            
            elif achievement_type == 'quiz_perfect_score':
                # Check perfect quiz scores
                required_count = criteria.get('perfect_count', 1)
                perfect_count = QuizAttempt.query.filter_by(
                    user_id=user.id,
                    score=100
                ).count()
                
                return perfect_count >= required_count
            
            elif achievement_type == 'points_milestone':
                # Check points milestone
                required_points = criteria.get('points', 1000)
                user_points = UserPoints.query.filter_by(user_id=user.id).first()
                
                return user_points and user_points.total_earned >= required_points
            
            elif achievement_type == 'level_milestone':
                # Check level milestone
                required_level = criteria.get('level', 10)
                user_points = UserPoints.query.filter_by(user_id=user.id).first()
                
                return user_points and user_points.level >= required_level
            
            elif achievement_type == 'streak_achievement':
                # Check streak achievement
                required_streak = criteria.get('streak_days', 7)
                user_points = UserPoints.query.filter_by(user_id=user.id).first()
                
                return user_points and user_points.longest_streak >= required_streak
            
            elif achievement_type == 'enrollment_spree':
                # Check course enrollment spree
                required_enrollments = criteria.get('enrollment_count', 5)
                time_days = criteria.get('time_days', 30)
                
                cutoff_date = datetime.utcnow() - timedelta(days=time_days)
                enrollment_count = Enrollment.query.filter(
                    Enrollment.user_id == user.id,
                    Enrollment.enrolled_at >= cutoff_date
                ).count()
                
                return enrollment_count >= required_enrollments
            
        except Exception as e:
            print(f"Error checking achievement criteria: {str(e)}")
        
        return False
    
    @staticmethod
    def _check_streak_achievements(user_id: int):
        """Check for streak-specific achievements"""
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points:
            return
        
        streak_milestones = [3, 7, 14, 30, 60, 100, 365]
        
        for milestone in streak_milestones:
            if user_points.current_streak == milestone:
                # Check if achievement exists
                achievement = Achievement.query.filter_by(
                    achievement_type='streak_achievement'
                ).filter(
                    Achievement.criteria.like(f'%"streak_days": {milestone}%')
                ).first()
                
                if achievement:
                    # Award achievement if not already earned
                    existing = UserAchievement.query.filter_by(
                        user_id=user_id,
                        achievement_id=achievement.id
                    ).first()
                    
                    if not existing:
                        user_achievement = UserAchievement(
                            user_id=user_id,
                            achievement_id=achievement.id,
                            progress_data=json.dumps({
                                'earned_at': datetime.utcnow().isoformat(),
                                'streak_achieved': milestone
                            })
                        )
                        
                        db.session.add(user_achievement)
                        
                        # Award bonus points for streak milestone
                        bonus_points = milestone * 10
                        GamificationService.award_points(
                            user_id, bonus_points,
                            f"Streak milestone: {milestone} days",
                            achievement.id, 'achievement'
                        )
        
        db.session.commit()
    
    @staticmethod
    def create_leaderboard(name: str, leaderboard_type: str, **kwargs) -> Leaderboard:
        """Create a new leaderboard"""
        leaderboard = Leaderboard(
            name=name,
            description=kwargs.get('description', ''),
            leaderboard_type=leaderboard_type,
            scope=kwargs.get('scope', 'global'),
            course_id=kwargs.get('course_id'),
            period_type=kwargs.get('period_type', 'all_time'),
            start_date=kwargs.get('start_date'),
            end_date=kwargs.get('end_date'),
            max_entries=kwargs.get('max_entries', 100)
        )
        
        db.session.add(leaderboard)
        db.session.commit()
        
        # Populate initial entries
        GamificationService._populate_leaderboard(leaderboard.id)
        
        return leaderboard
    
    @staticmethod
    def _populate_leaderboard(leaderboard_id: int):
        """Populate leaderboard with current data"""
        leaderboard = Leaderboard.query.get(leaderboard_id)
        if not leaderboard:
            return
        
        # Clear existing entries
        LeaderboardEntry.query.filter_by(leaderboard_id=leaderboard_id).delete()
        
        # Get users based on leaderboard type
        if leaderboard.leaderboard_type == 'points':
            # Get users by total points
            users_data = db.session.query(
                UserPoints.user_id,
                UserPoints.points
            ).order_by(desc(UserPoints.points)).limit(leaderboard.max_entries).all()
            
        elif leaderboard.leaderboard_type == 'level':
            # Get users by level, then experience
            users_data = db.session.query(
                UserPoints.user_id,
                UserPoints.level,
                UserPoints.experience_points
            ).order_by(
                desc(UserPoints.level),
                desc(UserPoints.experience_points)
            ).limit(leaderboard.max_entries).all()
            
        elif leaderboard.leaderboard_type == 'streak':
            # Get users by current streak
            users_data = db.session.query(
                UserPoints.user_id,
                UserPoints.current_streak
            ).order_by(desc(UserPoints.current_streak)).limit(leaderboard.max_entries).all()
            
        else:
            return
        
        # Create entries
        for rank, user_data in enumerate(users_data, 1):
            if leaderboard.leaderboard_type == 'points':
                score = user_data.points
            elif leaderboard.leaderboard_type == 'level':
                score = user_data.level * 1000 + user_data.experience_points
            else:  # streak
                score = user_data.current_streak
            
            entry = LeaderboardEntry(
                leaderboard_id=leaderboard_id,
                user_id=user_data.user_id,
                score=score,
                rank=rank
            )
            
            db.session.add(entry)
        
        db.session.commit()
    
    @staticmethod
    def _update_leaderboards(user_id: int):
        """Update user's position in all relevant leaderboards"""
        leaderboards = Leaderboard.query.filter_by(is_active=True).all()
        
        for leaderboard in leaderboards:
            # Check if user should be in this leaderboard
            if leaderboard.scope == 'course' and leaderboard.course_id:
                # Check if user is enrolled in this course
                enrollment = Enrollment.query.filter_by(
                    user_id=user_id,
                    course_id=leaderboard.course_id
                ).first()
                
                if not enrollment:
                    continue
            
            # Update or create entry
            entry = LeaderboardEntry.query.filter_by(
                leaderboard_id=leaderboard.id,
                user_id=user_id
            ).first()
            
            if not entry:
                # Create new entry if user qualifies
                user_points = UserPoints.query.filter_by(user_id=user_id).first()
                if not user_points:
                    continue
                
                if leaderboard.leaderboard_type == 'points':
                    score = user_points.points
                elif leaderboard.leaderboard_type == 'level':
                    score = user_points.level * 1000 + user_points.experience_points
                elif leaderboard.leaderboard_type == 'streak':
                    score = user_points.current_streak
                else:
                    continue
                
                entry = LeaderboardEntry(
                    leaderboard_id=leaderboard.id,
                    user_id=user_id,
                    score=score
                )
                
                db.session.add(entry)
            
            else:
                # Update existing entry score
                user_points = UserPoints.query.filter_by(user_id=user_id).first()
                if not user_points:
                    continue
                
                if leaderboard.leaderboard_type == 'points':
                    entry.score = user_points.points
                elif leaderboard.leaderboard_type == 'level':
                    entry.score = user_points.level * 1000 + user_points.experience_points
                elif leaderboard.leaderboard_type == 'streak':
                    entry.score = user_points.current_streak
        
        db.session.commit()
        
        # Recalculate ranks for affected leaderboards
        for leaderboard in leaderboards:
            GamificationService._recalculate_leaderboard_ranks(leaderboard.id)
    
    @staticmethod
    def _recalculate_leaderboard_ranks(leaderboard_id: int):
        """Recalculate ranks for a leaderboard"""
        entries = LeaderboardEntry.query.filter_by(
            leaderboard_id=leaderboard_id
        ).order_by(desc(LeaderboardEntry.score)).all()
        
        for rank, entry in enumerate(entries, 1):
            entry.previous_rank = entry.rank
            entry.rank = rank
        
        db.session.commit()
    
    @staticmethod
    def get_leaderboard(leaderboard_id: int, limit: int = 50) -> List[Dict]:
        """Get leaderboard entries"""
        entries = db.session.query(
            LeaderboardEntry,
            User
        ).join(
            User, LeaderboardEntry.user_id == User.id
        ).filter(
            LeaderboardEntry.leaderboard_id == leaderboard_id
        ).order_by(
            LeaderboardEntry.rank
        ).limit(limit).all()
        
        result = []
        for entry, user in entries:
            entry_data = entry.to_dict()
            entry_data['user'] = {
                'id': user.id,
                'username': user.username,
                'name': user.name,
                'profile_picture': user.profile_picture
            }
            result.append(entry_data)
        
        return result
    
    @staticmethod
    def create_challenge(title: str, description: str, challenge_type: str,
                        start_date: datetime, end_date: datetime,
                        criteria: Dict, **kwargs) -> Challenge:
        """Create a new challenge"""
        challenge = Challenge(
            title=title,
            description=description,
            challenge_type=challenge_type,
            start_date=start_date,
            end_date=end_date,
            criteria=json.dumps(criteria),
            points_reward=kwargs.get('points_reward', 0),
            badge_reward=kwargs.get('badge_reward'),
            max_participants=kwargs.get('max_participants')
        )
        
        db.session.add(challenge)
        db.session.commit()
        
        return challenge
    
    @staticmethod
    def join_challenge(challenge_id: int, user_id: int) -> bool:
        """Join a challenge"""
        challenge = Challenge.query.get(challenge_id)
        if not challenge or not challenge.is_active:
            return False
        
        # Check if already joined
        existing = ChallengeParticipant.query.filter_by(
            challenge_id=challenge_id,
            user_id=user_id
        ).first()
        
        if existing:
            return False
        
        # Check max participants
        if challenge.max_participants:
            current_count = ChallengeParticipant.query.filter_by(
                challenge_id=challenge_id
            ).count()
            
            if current_count >= challenge.max_participants:
                return False
        
        # Create participation
        criteria = json.loads(challenge.criteria)
        goal = criteria.get('goal', 1)
        
        participation = ChallengeParticipant(
            challenge_id=challenge_id,
            user_id=user_id,
            goal=goal
        )
        
        db.session.add(participation)
        db.session.commit()
        
        return True
    
    @staticmethod
    def update_challenge_progress(challenge_id: int, user_id: int, progress: int):
        """Update user's progress in a challenge"""
        participation = ChallengeParticipant.query.filter_by(
            challenge_id=challenge_id,
            user_id=user_id,
            status='active'
        ).first()
        
        if not participation:
            return
        
        participation.progress = max(participation.progress, progress)
        
        # Check if completed
        if participation.progress >= participation.goal and participation.status != 'completed':
            participation.status = 'completed'
            participation.completed_at = datetime.utcnow()
            
            # Award reward
            challenge = participation.challenge
            if challenge.points_reward > 0:
                GamificationService.award_points(
                    user_id, challenge.points_reward,
                    f"Challenge completed: {challenge.title}",
                    challenge.id, 'challenge'
                )
        
        db.session.commit()
    
    @staticmethod
    def get_user_achievements(user_id: int) -> List[Dict]:
        """Get user's achievements"""
        achievements = db.session.query(
            UserAchievement,
            Achievement
        ).join(
            Achievement, UserAchievement.achievement_id == Achievement.id
        ).filter(
            UserAchievement.user_id == user_id
        ).order_by(
            UserAchievement.earned_at.desc()
        ).all()
        
        result = []
        for user_achievement, achievement in achievements:
            achievement_data = achievement.to_dict()
            achievement_data['earned_at'] = user_achievement.earned_at.isoformat()
            achievement_data['is_shared'] = user_achievement.is_shared
            result.append(achievement_data)
        
        return result
    
    @staticmethod
    def get_user_stats(user_id: int) -> Dict:
        """Get comprehensive user gamification stats"""
        user_points = UserPoints.query.filter_by(user_id=user_id).first()
        if not user_points:
            return {}
        
        # Get achievement count
        achievement_count = UserAchievement.query.filter_by(user_id=user_id).count()
        
        # Get challenge completions
        challenge_count = ChallengeParticipant.query.filter_by(
            user_id=user_id,
            status='completed'
        ).count()
        
        # Get leaderboard positions
        leaderboard_positions = db.session.query(
            Leaderboard.name,
            LeaderboardEntry.rank
        ).join(
            LeaderboardEntry, Leaderboard.id == LeaderboardEntry.leaderboard_id
        ).filter(
            LeaderboardEntry.user_id == user_id,
            Leaderboard.is_active == True
        ).all()
        
        return {
            'points': user_points.to_dict(),
            'achievement_count': achievement_count,
            'challenge_count': challenge_count,
            'leaderboard_positions': [
                {'leaderboard': name, 'rank': rank}
                for name, rank in leaderboard_positions
            ]
        }