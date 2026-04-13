from flask import Blueprint, render_template
from flask_login import login_required, current_user
from models.course import Course
from models.progress import Progress

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/")
@login_required
def dashboard():
    courses = Course.query.all()
    progress = Progress.query.filter_by(user_id=current_user.id).all()

    return render_template(
        "student/dashboard.html",
        courses=courses,
        progress=progress,
        user=current_user
    )
