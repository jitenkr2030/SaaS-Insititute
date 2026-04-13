from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from extensions import db
from models.quiz import Quiz, Question, QuestionChoice, QuizAttempt, Answer
from models.lesson import Lesson
from forms import QuizForm, QuestionForm, QuestionChoiceForm, QuizAnswerForm
from datetime import datetime, timedelta

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")

@quiz_bp.route("/create/<int:lesson_id>", methods=["GET", "POST"])
@login_required
def create_quiz(lesson_id):
    lesson = Lesson.query.get_or_404(lesson_id)
    form = QuizForm()
    
    if form.validate_on_submit():
        quiz = Quiz(
            title=form.title.data,
            description=form.description.data,
            lesson_id=lesson_id,
            time_limit=form.time_limit.data,
            max_attempts=form.max_attempts.data,
            passing_score=form.passing_score.data
        )
        db.session.add(quiz)
        db.session.commit()
        
        flash("Quiz created successfully! Now add questions.", "success")
        return redirect(url_for("quiz.manage_questions", quiz_id=quiz.id))
    
    return render_template("quiz/create.html", form=form, lesson=lesson)

@quiz_bp.route("/<int:quiz_id>")
@login_required
def view_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    
    # Check if user has attempts remaining
    user_attempts = QuizAttempt.query.filter_by(
        quiz_id=quiz_id, 
        user_id=current_user.id
    ).count()
    
    can_attempt = user_attempts < quiz.max_attempts
    
    # Get best attempt
    best_attempt = QuizAttempt.query.filter_by(
        quiz_id=quiz_id, 
        user_id=current_user.id
    ).order_by(QuizAttempt.percentage.desc()).first()
    
    return render_template("quiz/view.html", 
                         quiz=quiz, 
                         can_attempt=can_attempt,
                         user_attempts=user_attempts,
                         best_attempt=best_attempt)

@quiz_bp.route("/take/<int:quiz_id>", methods=["GET", "POST"])
@login_required
def take_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    
    # Check if user has attempts remaining
    user_attempts = QuizAttempt.query.filter_by(
        quiz_id=quiz_id, 
        user_id=current_user.id
    ).count()
    
    if user_attempts >= quiz.max_attempts:
        flash("You have no attempts remaining for this quiz.", "error")
        return redirect(url_for("quiz.view_quiz", quiz_id=quiz_id))
    
    # Create new attempt
    attempt = QuizAttempt(
        quiz_id=quiz_id,
        user_id=current_user.id,
        max_score=sum(q.points for q in quiz.questions)
    )
    db.session.add(attempt)
    db.session.commit()
    
    if request.method == "POST":
        # Process answers
        total_points = 0
        earned_points = 0
        
        for question in quiz.questions:
            total_points += question.points
            
            if question.question_type in ['multiple_choice', 'true_false']:
                choice_id = request.form.get(f"question_{question.id}")
                if choice_id:
                    choice = QuestionChoice.query.get(int(choice_id))
                    if choice and choice.is_correct:
                        earned_points += question.points
                    
                    answer = Answer(
                        attempt_id=attempt.id,
                        question_id=question.id,
                        user_id=current_user.id,
                        selected_choice_id=int(choice_id) if choice else None,
                        is_correct=choice.is_correct if choice else False,
                        points_earned=question.points if choice and choice.is_correct else 0
                    )
                    db.session.add(answer)
                    
            elif question.question_type in ['short_answer', 'essay']:
                text_answer = request.form.get(f"question_{question.id}")
                # For now, auto-grade short answers as incorrect (manual grading needed)
                is_correct = False
                points_earned = 0
                
                answer = Answer(
                    attempt_id=attempt.id,
                    question_id=question.id,
                    user_id=current_user.id,
                    text_answer=text_answer,
                    is_correct=is_correct,
                    points_earned=points_earned
                )
                db.session.add(answer)
        
        # Complete the attempt
        attempt.score = earned_points
        attempt.percentage = (earned_points / total_points * 100) if total_points > 0 else 0
        attempt.passed = attempt.percentage >= quiz.passing_score
        attempt.completed_at = datetime.utcnow()
        attempt.time_taken = int((datetime.utcnow() - attempt.started_at).total_seconds())
        
        db.session.commit()
        
        flash(f"Quiz completed! Your score: {earned_points}/{total_points} ({attempt.percentage:.1f}%)", 
              "success" if attempt.passed else "info")
        
        return redirect(url_for("quiz.view_results", attempt_id=attempt.id))
    
    return render_template("quiz/take.html", quiz=quiz, attempt=attempt)

@quiz_bp.route("/results/<int:attempt_id>")
@login_required
def view_results(attempt_id):
    attempt = QuizAttempt.query.get_or_404(attempt_id)
    
    if attempt.user_id != current_user.id:
        flash("Access denied.", "error")
        return redirect(url_for("student.dashboard"))
    
    return render_template("quiz/results.html", attempt=attempt)

@quiz_bp.route("/manage/<int:quiz_id>/questions")
@login_required
def manage_questions(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz_id).order_by(Question.order_index).all()
    
    return render_template("quiz/manage_questions.html", quiz=quiz, questions=questions)

@quiz_bp.route("/<int:quiz_id>/add-question", methods=["GET", "POST"])
@login_required
def add_question(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    form = QuestionForm()
    
    if form.validate_on_submit():
        question = Question(
            quiz_id=quiz_id,
            question_text=form.question_text.data,
            question_type=form.question_type.data,
            points=form.points.data,
            order_index=len(quiz.questions)
        )
        db.session.add(question)
        db.session.commit()
        
        if form.question_type.data in ['multiple_choice', 'true_false']:
            flash("Question added! Now add choices.", "success")
            return redirect(url_for("quiz.manage_choices", question_id=question.id))
        else:
            flash("Question added successfully!", "success")
            return redirect(url_for("quiz.manage_questions", quiz_id=quiz_id))
    
    return render_template("quiz/add_question.html", form=form, quiz=quiz)

@quiz_bp.route("/question/<int:question_id>/choices")
@login_required
def manage_choices(question_id):
    question = Question.query.get_or_404(question_id)
    choices = QuestionChoice.query.filter_by(question_id=question_id).order_by(QuestionChoice.order_index).all()
    
    return render_template("quiz/manage_choices.html", question=question, choices=choices)

@quiz_bp.route("/question/<int:question_id>/add-choice", methods=["GET", "POST"])
@login_required
def add_choice(question_id):
    question = Question.query.get_or_404(question_id)
    form = QuestionChoiceForm()
    
    if form.validate_on_submit():
        choice = QuestionChoice(
            question_id=question_id,
            choice_text=form.choice_text.data,
            is_correct=form.is_correct.data,
            order_index=len(question.choices)
        )
        db.session.add(choice)
        db.session.commit()
        
        flash("Choice added successfully!", "success")
        return redirect(url_for("quiz.manage_choices", question_id=question_id))
    
    return render_template("quiz/add_choice.html", form=form, question=question)