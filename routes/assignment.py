from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, current_app
from flask_login import login_required, current_user
from extensions import db
from models.assignment import Assignment, AssignmentSubmission, FileUpload
from models.lesson import Lesson
from forms import AssignmentForm, AssignmentSubmissionForm, AssignmentGradingForm
from werkzeug.utils import secure_filename
import os
import uuid
from datetime import datetime

assignment_bp = Blueprint("assignment", __name__, url_prefix="/assignment")

ALLOWED_EXTENSIONS = {
    'pdf', 'doc', 'docx', 'txt', 'jpg', 'jpeg', 'png', 'gif', 
    'zip', 'rar', 'py', 'js', 'html', 'css', 'md'
}

def allowed_file(filename, allowed_types):
    if not filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in allowed_types

def save_uploaded_file(file, upload_type='assignment'):
    if file and file.filename:
        # Generate unique filename
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        
        # Create upload directory
        upload_dir = os.path.join('static', 'uploads', upload_type)
        os.makedirs(upload_dir, exist_ok=True)
        
        # Save file
        file_path = os.path.join(upload_dir, unique_filename)
        file.save(file_path)
        
        # Save to database
        file_upload = FileUpload(
            user_id=current_user.id,
            original_filename=filename,
            stored_filename=unique_filename,
            file_path=file_path,
            file_size=len(file.read()) if hasattr(file, 'read') else 0,
            upload_type=upload_type
        )
        db.session.add(file_upload)
        db.session.commit()
        
        return file_upload
    return None

@assignment_bp.route("/create/<int:lesson_id>", methods=["GET", "POST"])
@login_required
def create_assignment(lesson_id):
    lesson = Lesson.query.get_or_404(lesson_id)
    form = AssignmentForm()
    
    if form.validate_on_submit():
        assignment = Assignment(
            title=form.title.data,
            description=form.description.data,
            lesson_id=lesson_id,
            due_date=form.due_date.data,
            max_score=form.max_score.data,
            max_file_size=form.max_file_size.data * 1024 * 1024,  # Convert MB to bytes
            allowed_file_types=form.allowed_file_types.data
        )
        db.session.add(assignment)
        db.session.commit()
        
        flash("Assignment created successfully!", "success")
        return redirect(url_for("learn.lesson_detail", id=lesson_id))
    
    return render_template("assignment/create.html", form=form, lesson=lesson)

@assignment_bp.route("/<int:assignment_id>")
@login_required
def view_assignment(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    # Check if user has submitted
    submission = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id,
        user_id=current_user.id
    ).first()
    
    return render_template("assignment/view.html", 
                         assignment=assignment, 
                         submission=submission)

@assignment_bp.route("/submit/<int:assignment_id>", methods=["GET", "POST"])
@login_required
def submit_assignment(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    # Check if already submitted
    existing_submission = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id,
        user_id=current_user.id
    ).first()
    
    if existing_submission and existing_submission.status == 'graded':
        flash("This assignment has already been graded.", "info")
        return redirect(url_for("assignment.view_assignment", assignment_id=assignment_id))
    
    form = AssignmentSubmissionForm()
    
    if form.validate_on_submit():
        # Handle file upload
        file_upload = None
        if form.file.data:
            allowed_types = [t.strip() for t in assignment.allowed_file_types.split(',')]
            
            if not allowed_file(form.file.data.filename, allowed_types):
                flash(f"File type not allowed. Allowed types: {assignment.allowed_file_types}", "error")
                return render_template("assignment/submit.html", form=form, assignment=assignment)
            
            if form.file.data and len(form.file.data.read()) > assignment.max_file_size:
                flash(f"File too large. Maximum size: {assignment.max_file_size // (1024*1024)}MB", "error")
                return render_template("assignment/submit.html", form=form, assignment=assignment)
            
            # Reset file pointer
            form.file.data.seek(0)
            file_upload = save_uploaded_file(form.file.data, 'assignment')
        
        # Create or update submission
        if existing_submission:
            submission = existing_submission
            submission.content = form.content.data
            submission.file_path = file_upload.file_path if file_upload else submission.file_path
            submission.file_name = file_upload.original_filename if file_upload else submission.file_name
            submission.file_size = file_upload.file_size if file_upload else submission.file_size
            submission.submitted_at = datetime.utcnow()
            submission.status = 'submitted'
        else:
            submission = AssignmentSubmission(
                assignment_id=assignment_id,
                user_id=current_user.id,
                content=form.content.data,
                file_path=file_upload.file_path if file_upload else None,
                file_name=file_upload.original_filename if file_upload else None,
                file_size=file_upload.file_size if file_upload else None,
                status='submitted'
            )
            db.session.add(submission)
        
        db.session.commit()
        
        flash("Assignment submitted successfully!", "success")
        return redirect(url_for("assignment.view_assignment", assignment_id=assignment_id))
    
    # Pre-fill form if editing existing submission
    if existing_submission:
        form.content.data = existing_submission.content
    
    return render_template("assignment/submit.html", form=form, assignment=assignment)

@assignment_bp.route("/grade/<int:submission_id>", methods=["GET", "POST"])
@login_required
def grade_submission(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    # Check if user is instructor or admin
    if current_user.role not in ['admin', 'instructor']:
        flash("Access denied.", "error")
        return redirect(url_for("student.dashboard"))
    
    form = AssignmentGradingForm()
    
    if form.validate_on_submit():
        submission.score = form.score.data
        submission.feedback = form.feedback.data
        submission.status = 'graded'
        submission.graded_at = datetime.utcnow()
        submission.graded_by = current_user.id
        
        db.session.commit()
        
        flash("Assignment graded successfully!", "success")
        return redirect(url_for("assignment.view_submission", submission_id=submission_id))
    
    # Pre-fill form
    if submission.score is not None:
        form.score.data = submission.score
    form.feedback.data = submission.feedback or ''
    
    return render_template("assignment/grade.html", form=form, submission=submission)

@assignment_bp.route("/submission/<int:submission_id>")
@login_required
def view_submission(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    # Check access permissions
    if (submission.user_id != current_user.id and 
        current_user.role not in ['admin', 'instructor']):
        flash("Access denied.", "error")
        return redirect(url_for("student.dashboard"))
    
    return render_template("assignment/submission.html", submission=submission)

@assignment_bp.route("/download/<int:submission_id>")
@login_required
def download_submission(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    # Check access permissions
    if (submission.user_id != current_user.id and 
        current_user.role not in ['admin', 'instructor']):
        flash("Access denied.", "error")
        return redirect(url_for("student.dashboard"))
    
    if submission.file_path and os.path.exists(submission.file_path):
        return send_file(submission.file_path, 
                        as_attachment=True, 
                        download_name=submission.file_name)
    else:
        flash("File not found.", "error")
        return redirect(url_for("assignment.view_submission", submission_id=submission_id))

@assignment_bp.route("/manage/<int:lesson_id>")
@login_required
def manage_assignments(lesson_id):
    lesson = Lesson.query.get_or_404(lesson_id)
    assignments = Assignment.query.filter_by(lesson_id=lesson_id).all()
    
    # Check if user is instructor or admin
    if current_user.role not in ['admin', 'instructor']:
        flash("Access denied.", "error")
        return redirect(url_for("student.dashboard"))
    
    return render_template("assignment/manage.html", lesson=lesson, assignments=assignments)