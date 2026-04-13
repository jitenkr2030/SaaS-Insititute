from flask import Blueprint, render_template
from flask_login import login_required
from models.course import Course

dash_bp = Blueprint("dashboard", __name__)

@dash_bp.route("/dashboard")
@login_required
def dashboard():
    courses = Course.query.all()
    return render_template("dashboard.html", courses=courses)
