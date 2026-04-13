from flask import Blueprint, request, redirect
from flask_login import login_required, current_user
from extensions import db
from models.progress import Progress

progress_bp = Blueprint("progress", __name__)

@progress_bp.route("/complete/<int:lesson_id>")
@login_required
def complete_lesson(lesson_id):
    p = Progress(user_id=current_user.id, lesson_id=lesson_id, completed=True)
    db.session.add(p)
    db.session.commit()
    return redirect("/dashboard")
