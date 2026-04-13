from flask import Flask, render_template
from config import Config
from extensions import db, login_manager, mail, csrf, whooshee
from models.user import User
from models.course import Course
from models.lesson import Lesson
from models.module import Module

# Import services
from services.webrtc_service import webrtc_manager
from services.translation_service import translation_service
from services.analytics_service import analytics_service
from services.background_tasks import init_celery
from services.file_storage_service import file_storage_service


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
    whooshee.init_app(app)
    
    # Configure Whooshee search
    whooshee.register_model(Course, Lesson, Module)
    
    # Initialize services
    # webrtc_manager.init_app(app)  # Disabled for now
    init_celery(app)
    file_storage_service.init_app(app)
    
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
    from routes.quiz import quiz_bp
    from routes.assignment import assignment_bp
    from routes.notification import notification_bp
    from routes.search import search_bp
    from routes.analytics import analytics
    from routes.live_session import live_session
    from routes.forum import forum
    from routes.language import language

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
    app.register_blueprint(quiz_bp)
    app.register_blueprint(assignment_bp)
    app.register_blueprint(notification_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(analytics)
    app.register_blueprint(live_session)
    app.register_blueprint(forum)
    app.register_blueprint(language)
    
    @app.route("/")
    def home():
        return render_template("index.html")

    with app.app_context():
        # db.create_all()  # Disabled for now due to model dependencies
        # whooshee.reindex()  # Disabled for now
        # create_test_accounts(app)  # Disabled for now
        pass

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
