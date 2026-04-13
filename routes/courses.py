from flask import Blueprint, render_template
from models.course import Course
from models.module import Module
from models.lesson import Lesson

course_bp = Blueprint("courses", __name__)  # ✅ changed name

@course_bp.route("/course/<int:id>")
def course_detail(id):
    course = Course.query.get(id)
    modules = Module.query.filter_by(course_id=id).all()
    return render_template("course.html", course=course, modules=modules)

@course_bp.route("/lesson/<int:id>")
def lesson_detail(id):
    lesson = Lesson.query.get(id)
    return render_template("lesson.html", lesson=lesson)
