from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user
from extensions import db
from models.user import User
from werkzeug.security import generate_password_hash, check_password_hash

auth_bp = Blueprint("auth", __name__)


# ================= LOGIN =================
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            login_user(user)

            # ROLE BASED REDIRECT
            if user.role == "admin":
                return redirect("/admin/")
            elif user.role == "student":
                return redirect("/student/")
            else:
                return redirect("/dashboard")

        flash("Invalid credentials", "error")

    return render_template("login.html")


# ================= REGISTER =================
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        existing = User.query.filter_by(email=email).first()
        if existing:
            flash("User already exists", "error")
            return redirect("/register")

        user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role="student",
            plan="free"
        )

        db.session.add(user)
        db.session.commit()

        flash("Account created successfully", "success")
        return redirect("/login")

    return render_template("register.html")


# ================= LOGOUT =================
@auth_bp.route("/logout")
def logout():
    logout_user()
    return redirect("/")
