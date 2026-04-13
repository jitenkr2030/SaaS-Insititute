from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user
from extensions import db, mail
from models.user import User
from forms import LoginForm, RegisterForm, ForgotPasswordForm, ResetPasswordForm
from flask_mail import Message
from config import Config
from datetime import datetime

auth_bp = Blueprint("auth", __name__)


def send_email(subject, recipient, html_body):
    """Helper function to send emails"""
    try:
        msg = Message(
            subject,
            sender=Config.MAIL_DEFAULT_SENDER,
            recipients=[recipient]
        )
        msg.html = html_body
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False


# ================= LOGIN =================
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        
        if user and user.check_password(form.password.data):
            if not user.is_active:
                flash("Your account has been deactivated. Please contact support.", "error")
                return render_template("login.html", form=form)
            
            # Update last login
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            login_user(user)
            
            # ROLE BASED REDIRECT
            if user.role == "admin":
                return redirect("/admin/")
            elif user.role == "student":
                return redirect("/student/")
            else:
                return redirect("/dashboard")
        
        flash("Invalid credentials", "error")

    return render_template("login.html", form=form)


# ================= REGISTER =================
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    
    if form.validate_on_submit():
        user = User(
            name=form.name.data,
            email=form.email.data,
            role="student",
            plan="free"
        )
        user.set_password(form.password.data)
        
        # Generate email verification token
        token = user.generate_email_verification_token()
        
        db.session.add(user)
        db.session.commit()
        
        # Send verification email
        verification_url = f"{Config.APP_URL}/verify-email/{token}"
        html_body = f"""
        <h2>Welcome to SaaS Institute!</h2>
        <p>Hi {user.name},</p>
        <p>Thank you for registering. Please click the link below to verify your email address:</p>
        <p><a href="{verification_url}">Verify Email Address</a></p>
        <p>If you didn't create this account, please ignore this email.</p>
        <p>Best regards,<br>SaaS Institute Team</p>
        """
        
        if send_email("Verify Your Email Address", user.email, html_body):
            flash("Account created successfully! Please check your email to verify your account.", "success")
        else:
            flash("Account created but email verification failed. Please contact support.", "warning")
        
        return redirect("/login")

    return render_template("register.html", form=form)


# ================= EMAIL VERIFICATION =================
@auth_bp.route("/verify-email/<token>")
def verify_email(token):
    user = User.query.filter_by(email_verification_token=token).first()
    
    if user and user.verify_email_token(token):
        user.email_verified = True
        user.email_verification_token = None
        user.is_active = True
        db.session.commit()
        
        flash("Email verified successfully! You can now log in.", "success")
    else:
        flash("Invalid or expired verification link.", "error")
    
    return redirect("/login")


# ================= RESEND VERIFICATION =================
@auth_bp.route("/resend-verification", methods=["GET", "POST"])
def resend_verification():
    if request.method == "POST":
        email = request.form.get("email")
        user = User.query.filter_by(email=email).first()
        
        if user and not user.email_verified:
            token = user.generate_email_verification_token()
            db.session.commit()
            
            verification_url = f"{Config.APP_URL}/verify-email/{token}"
            html_body = f"""
            <h2>Email Verification</h2>
            <p>Hi {user.name},</p>
            <p>Please click the link below to verify your email address:</p>
            <p><a href="{verification_url}">Verify Email Address</a></p>
            <p>Best regards,<br>SaaS Institute Team</p>
            """
            
            if send_email("Verify Your Email Address", user.email, html_body):
                flash("Verification email sent. Please check your inbox.", "success")
            else:
                flash("Failed to send verification email. Please try again later.", "error")
        elif user and user.email_verified:
            flash("Your email is already verified.", "info")
        else:
            flash("Email not found.", "error")
        
        return redirect("/login")
    
    return render_template("resend_verification.html")


# ================= FORGOT PASSWORD =================
@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = ForgotPasswordForm()
    
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        
        if user:
            token = user.generate_password_reset_token()
            db.session.commit()
            
            reset_url = f"{Config.APP_URL}/reset-password/{token}"
            html_body = f"""
            <h2>Password Reset</h2>
            <p>Hi {user.name},</p>
            <p>You requested a password reset. Click the link below to reset your password:</p>
            <p><a href="{reset_url}">Reset Password</a></p>
            <p>This link will expire in 1 hour.</p>
            <p>If you didn't request this, please ignore this email.</p>
            <p>Best regards,<br>SaaS Institute Team</p>
            """
            
            if send_email("Reset Your Password", user.email, html_body):
                flash("Password reset link sent to your email.", "success")
            else:
                flash("Failed to send reset email. Please try again later.", "error")
        else:
            flash("If that email exists, a reset link has been sent.", "info")
        
        return redirect("/login")
    
    return render_template("forgot_password.html", form=form)


# ================= RESET PASSWORD =================
@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = User.query.filter_by(password_reset_token=token).first()
    
    if not user or not user.verify_password_reset_token(token):
        flash("Invalid or expired reset link.", "error")
        return redirect("/forgot-password")
    
    form = ResetPasswordForm()
    
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.clear_password_reset_token()
        db.session.commit()
        
        flash("Password reset successfully! You can now log in.", "success")
        return redirect("/login")
    
    return render_template("reset_password.html", form=form, token=token)


# ================= LOGOUT =================
@auth_bp.route("/logout")
def logout():
    logout_user()
    flash("You have been logged out successfully.", "info")
    return redirect("/")
