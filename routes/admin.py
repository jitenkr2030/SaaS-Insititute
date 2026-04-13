from flask import Blueprint, render_template, request, redirect
from models.user import User
from models.course import Course
from extensions import db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# =====================
# DASHBOARD
# =====================
@admin_bp.route("/")
def admin_home():
    users = User.query.count()
    courses = Course.query.count()
    return render_template("admin/home.html", users=users, courses=courses)


# =====================
# USERS LIST
# =====================
@admin_bp.route("/users")
def users():
    users = User.query.all()
    return render_template("admin/users.html", users=users)


# ADD USER (FIX MISSING ROUTE)
@admin_bp.route("/users/add", methods=["GET", "POST"])
def add_user():
    if request.method == "POST":
        user = User(
            name=request.form["name"],
            email=request.form["email"],
            password=request.form["password"]
        )
        db.session.add(user)
        db.session.commit()
        return redirect("/admin/users")

    return render_template("admin/add_user.html")


@admin_bp.route("/users/delete/<int:id>")
def delete_user(id):
    user = User.query.get(id)
    if user:
        db.session.delete(user)
        db.session.commit()
    return redirect("/admin/users")


# =====================
# COURSES LIST
# =====================
@admin_bp.route("/courses")
def courses():
    courses = Course.query.all()
    return render_template("admin/courses.html", courses=courses)


# ADD COURSE (FIX MISSING ROUTE)
@admin_bp.route("/courses/add", methods=["GET", "POST"])
def add_course():
    if request.method == "POST":
        course = Course(
            title=request.form["title"],
            description=request.form["description"]
        )
        db.session.add(course)
        db.session.commit()
        return redirect("/admin/courses")

    return render_template("admin/add_course.html")


@admin_bp.route("/courses/delete/<int:id>")
def delete_course(id):
    course = Course.query.get(id)
    if course:
        db.session.delete(course)
        db.session.commit()
    return redirect("/admin/courses")
