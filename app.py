from flask import Flask, render_template
from config import Config
from extensions import db, login_manager, mail, csrf
from models.user import User


def create_test_accounts(app):
    with app.app_context():

        # ADMIN
        admin = User.query.filter_by(email="admin@saas.com").first()
        if not admin:
            admin = User(name="Admin", email="admin@saas.com", plan="premium", role="admin", email_verified=True)
            admin.set_password("admin123")
            db.session.add(admin)

        # INSTRUCTOR
        instructor = User.query.filter_by(email="instructor@saas.com").first()
        if not instructor:
            instructor = User(name="Instructor", email="instructor@saas.com", plan="pro", role="instructor", email_verified=True)
            instructor.set_password("instructor123")
            db.session.add(instructor)

        # STUDENT
        student = User.query.filter_by(email="student@saas.com").first()
        if not student:
            student = User(name="Student", email="student@saas.com", plan="free", role="student", email_verified=True)
            student.set_password("student123")
            db.session.add(student)

        db.session.commit()
        print("✅ Test accounts created")


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    
    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Blueprints
    from routes.auth import auth_bp
    from routes.dashboard import dash_bp
    from routes.courses import course_bp
    from routes.progress import progress_bp
    from routes.certificate import cert_bp
    from routes.admin import admin_bp
    from routes.payment import payment_bp
    from routes.student import student_bp
    from routes.learn import learn_bp
    from routes.profile import profile_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dash_bp)
    app.register_blueprint(course_bp)
    app.register_blueprint(progress_bp)
    app.register_blueprint(cert_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(learn_bp)
    app.register_blueprint(profile_bp)
    
    @app.route("/")
    def home():
        return render_template("index.html")

    with app.app_context():
        db.create_all()
        create_test_accounts(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
