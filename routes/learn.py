from flask import Blueprint, render_template, redirect
from flask_login import login_required, current_user

from models.module import Module
from models.lesson import Lesson
from models.task import Task
from models.progress import Progress
from extensions import db

learn_bp = Blueprint("learn", __name__, url_prefix="/learn")


# ================= MODULE LIST =================
@learn_bp.route("/")
@login_required
def modules():
    modules = Module.query.order_by(Module.order_index).all()
    return render_template("learn/modules.html", modules=modules)


# ================= MODULE DETAIL =================
@learn_bp.route("/module/<int:id>")
@login_required
def module_detail(id):
    lessons = Lesson.query.filter_by(module_id=id)\
        .order_by(Lesson.order_index).all()

    return render_template("learn/module.html", lessons=lessons, module_id=id)


# ================= LESSON DETAIL =================
@learn_bp.route("/lesson/<int:id>")
@login_required
def lesson_detail(id):

    lesson = Lesson.query.get_or_404(id)
    tasks = Task.query.filter_by(lesson_id=id).all()

    # ================= AUTO PROGRESS UPDATE =================
    progress = Progress.query.filter_by(
        user_id=current_user.id,
        lesson_id=id
    ).first()

    if not progress:
        progress = Progress(
            user_id=current_user.id,
            lesson_id=id,
            completed=False
        )
        db.session.add(progress)
        db.session.commit()

    return render_template(
        "learn/lesson.html",
        lesson=lesson,
        tasks=tasks
    )


# ================= COMPLETE LESSON =================
@learn_bp.route("/lesson/<int:id>/complete")
@login_required
def complete_lesson(id):

    progress = Progress.query.filter_by(
        user_id=current_user.id,
        lesson_id=id
    ).first()

    if progress:
        progress.completed = True
        db.session.commit()

    return redirect(f"/learn/lesson/{id}")
