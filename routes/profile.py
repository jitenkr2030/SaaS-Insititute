from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models.user import User
from forms import ProfileForm
from werkzeug.utils import secure_filename
import os
from config import Config

profile_bp = Blueprint("profile", __name__, url_prefix="/profile")

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@profile_bp.route("/")
@login_required
def view_profile():
    return render_template("profile/view.html", user=current_user)


@profile_bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    form = ProfileForm(original_email=current_user.email, obj=current_user)
    
    if form.validate_on_submit():
        # Update user profile
        current_user.name = form.name.data
        current_user.email = form.email.data
        current_user.phone = form.phone.data
        current_user.bio = form.bio.data
        current_user.location = form.location.data
        current_user.website = form.website.data
        
        # Handle avatar upload
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Add timestamp to prevent filename conflicts
                import time
                timestamp = str(int(time.time()))
                filename = f"{timestamp}_{filename}"
                
                # Create uploads directory if it doesn't exist
                upload_dir = os.path.join('static', 'uploads', 'avatars')
                os.makedirs(upload_dir, exist_ok=True)
                
                # Save file
                file_path = os.path.join(upload_dir, filename)
                file.save(file_path)
                
                # Update user avatar URL
                current_user.avatar_url = f"/static/uploads/avatars/{filename}"
        
        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("profile.view_profile"))
    
    return render_template("profile/edit.html", form=form)


@profile_bp.route("/delete-avatar", methods=["POST"])
@login_required
def delete_avatar():
    if current_user.avatar_url:
        # Remove file if exists
        try:
            file_path = current_user.avatar_url.lstrip('/')
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error deleting avatar file: {e}")
        
        current_user.avatar_url = None
        db.session.commit()
        flash("Avatar removed successfully!", "success")
    
    return redirect(url_for("profile.edit_profile"))


@profile_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_password = request.form.get("current_password")
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")
        
        # Validate current password
        if not current_user.check_password(current_password):
            flash("Current password is incorrect.", "error")
            return render_template("profile/change_password.html")
        
        # Validate new password
        if len(new_password) < 6:
            flash("New password must be at least 6 characters long.", "error")
            return render_template("profile/change_password.html")
        
        if new_password != confirm_password:
            flash("New passwords do not match.", "error")
            return render_template("profile/change_password.html")
        
        # Update password
        current_user.set_password(new_password)
        db.session.commit()
        
        flash("Password changed successfully!", "success")
        return redirect(url_for("profile.view_profile"))
    
    return render_template("profile/change_password.html")


@profile_bp.route("/deactivate", methods=["GET", "POST"])
@login_required
def deactivate_account():
    if request.method == "POST":
        password = request.form.get("password")
        
        if not current_user.check_password(password):
            flash("Password is incorrect.", "error")
            return render_template("profile/deactivate.html")
        
        # Deactivate account
        current_user.is_active = False
        db.session.commit()
        
        flash("Your account has been deactivated.", "info")
        return redirect(url_for("auth.logout"))
    
    return render_template("profile/deactivate.html")