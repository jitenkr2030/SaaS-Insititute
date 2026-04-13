from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, SelectField, URLField, TelField, ValidationError, FileField, IntegerField, DateTimeField, BooleanField, RadioField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, URL, NumberRange
from models.user import User

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])

class RegisterForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(), EqualTo('password', message='Passwords must match')
    ])
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered')

class ProfileForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = TelField('Phone', validators=[Optional()])
    bio = TextAreaField('Bio', validators=[Optional(), Length(max=500)])
    location = StringField('Location', validators=[Optional(), Length(max=100)])
    website = URLField('Website', validators=[Optional(), URL()])
    
    def __init__(self, original_email, *args, **kwargs):
        super(ProfileForm, self).__init__(*args, **kwargs)
        self.original_email = original_email
    
    def validate_email(self, email):
        if email.data != self.original_email:
            user = User.query.filter_by(email=email.data).first()
            if user:
                raise ValidationError('Email already registered')

class ForgotPasswordForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])

class ResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(), EqualTo('password', message='Passwords must match')
    ])

class PaymentForm(FlaskForm):
    plan = SelectField('Plan', choices=[
        ('basic', 'Basic - ₹999'),
        ('pro', 'Pro - ₹4999'),
        ('premium', 'Premium - ₹19999')
    ], validators=[DataRequired()])

# Quiz and Assessment Forms
class QuizForm(FlaskForm):
    title = StringField('Quiz Title', validators=[DataRequired(), Length(min=3, max=200)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=1000)])
    time_limit = IntegerField('Time Limit (minutes)', validators=[DataRequired(), NumberRange(min=1, max=180)])
    max_attempts = IntegerField('Max Attempts', validators=[DataRequired(), NumberRange(min=1, max=10)])
    passing_score = IntegerField('Passing Score (%)', validators=[DataRequired(), NumberRange(min=0, max=100)])

class QuestionForm(FlaskForm):
    question_text = TextAreaField('Question', validators=[DataRequired(), Length(min=5, max=2000)])
    question_type = SelectField('Question Type', choices=[
        ('multiple_choice', 'Multiple Choice'),
        ('true_false', 'True/False'),
        ('short_answer', 'Short Answer'),
        ('essay', 'Essay')
    ], validators=[DataRequired()])
    points = IntegerField('Points', validators=[DataRequired(), NumberRange(min=1, max=100)])

class QuestionChoiceForm(FlaskForm):
    choice_text = TextAreaField('Choice', validators=[DataRequired(), Length(min=1, max=500)])
    is_correct = BooleanField('Correct Answer')

class QuizAnswerForm(FlaskForm):
    selected_choice = RadioField('Select Answer', coerce=int, validators=[Optional()])
    text_answer = TextAreaField('Your Answer', validators=[Optional(), Length(max=2000)])

# Assignment Forms
class AssignmentForm(FlaskForm):
    title = StringField('Assignment Title', validators=[DataRequired(), Length(min=3, max=200)])
    description = TextAreaField('Description', validators=[DataRequired(), Length(min=10, max=2000)])
    due_date = DateTimeField('Due Date', format='%Y-%m-%d %H:%M', validators=[Optional()])
    max_score = IntegerField('Maximum Score', validators=[DataRequired(), NumberRange(min=1, max=1000)])
    max_file_size = IntegerField('Max File Size (MB)', validators=[DataRequired(), NumberRange(min=1, max=100)])
    allowed_file_types = StringField('Allowed File Types (comma-separated)', 
                                   validators=[DataRequired()], 
                                   default='pdf,doc,docx,txt,jpg,png')

class AssignmentSubmissionForm(FlaskForm):
    content = TextAreaField('Assignment Content', validators=[Optional(), Length(max=5000)])
    file = FileField('Upload File', validators=[Optional()])

class AssignmentGradingForm(FlaskForm):
    score = IntegerField('Score', validators=[DataRequired(), NumberRange(min=0)])
    feedback = TextAreaField('Feedback', validators=[Optional(), Length(max=2000)])

# Search Form
class SearchForm(FlaskForm):
    query = StringField('Search', validators=[DataRequired(), Length(min=2, max=100)])
    search_type = SelectField('Search In', choices=[
        ('all', 'All Content'),
        ('courses', 'Courses'),
        ('lessons', 'Lessons'),
        ('modules', 'Modules')
    ], default='all')