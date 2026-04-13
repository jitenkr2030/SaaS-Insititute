from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, SelectField, URLField, TelField, ValidationError, FileField, IntegerField, DateTimeField, BooleanField, RadioField, DateField, TimeField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, URL, NumberRange
from models.user import User
from datetime import datetime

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

# Live Session Forms
class LiveSessionForm(FlaskForm):
    title = StringField('Session Title', validators=[DataRequired(), Length(min=3, max=200)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=1000)])
    start_date = DateField('Start Date', validators=[DataRequired()])
    start_time = TimeField('Start Time', validators=[DataRequired()])
    duration_minutes = IntegerField('Duration (minutes)', validators=[
        DataRequired(), NumberRange(min=15, max=480)
    ], default=60)
    max_participants = IntegerField('Max Participants', validators=[
        DataRequired(), NumberRange(min=2, max=500)
    ], default=50)
    password = StringField('Session Password (optional)', validators=[Optional(), Length(max=50)])
    
    # Session settings
    is_recorded = BooleanField('Record Session', default=False)
    allow_chat = BooleanField('Allow Chat', default=True)
    allow_screen_share = BooleanField('Allow Screen Sharing', default=True)
    require_moderation = BooleanField('Require Moderation', default=False)
    
    def validate_start_date(self, field):
        if field.data < datetime.now().date():
            raise ValidationError('Start date cannot be in the past')
    
    def validate_start_time(self, field):
        if self.start_date.data == datetime.now().date():
            if field.data <= datetime.now().time():
                raise ValidationError('Start time cannot be in the past')

# Forum Forms
class ForumCategoryForm(FlaskForm):
    name = StringField('Category Name', validators=[DataRequired(), Length(min=3, max=100)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=500)])
    color = StringField('Color', validators=[Optional()], default='#007bff')
    icon = StringField('Icon', validators=[Optional()], default='comments')
    course_id = IntegerField('Course (optional)', validators=[Optional()])
    is_private = BooleanField('Private Category', default=False)
    can_post = BooleanField('Allow Creating Threads', default=True)
    can_reply = BooleanField('Allow Replying', default=True)
    require_moderation = BooleanField('Require Moderation', default=False)

class ForumForm(FlaskForm):
    title = StringField('Forum Title', validators=[DataRequired(), Length(min=3, max=200)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=1000)])
    is_pinned = BooleanField('Pin Forum', default=False)
    is_announcement = BooleanField('Announcement Forum', default=False)

class ThreadForm(FlaskForm):
    title = StringField('Thread Title', validators=[DataRequired(), Length(min=3, max=200)])
    content = TextAreaField('Content', validators=[DataRequired(), Length(min=10, max=10000)])
    tags = StringField('Tags (comma-separated)', validators=[Optional()], 
                      description='Separate tags with commas')
    is_pinned = BooleanField('Pin Thread', default=False)

class PostForm(FlaskForm):
    content = TextAreaField('Reply', validators=[DataRequired(), Length(min=1, max=10000)])

# Language Forms
class LanguageForm(FlaskForm):
    code = StringField('Language Code', validators=[DataRequired(), Length(min=2, max=10)])
    name = StringField('Language Name', validators=[DataRequired(), Length(min=2, max=100)])
    native_name = StringField('Native Name', validators=[DataRequired(), Length(min=2, max=100)])
    is_active = BooleanField('Active', default=True)
    is_default = BooleanField('Default Language', default=False)
    is_rtl = BooleanField('Right-to-Left', default=False)
    flag_icon = StringField('Flag Icon', validators=[Optional()])
    sort_order = IntegerField('Sort Order', validators=[Optional()], default=0)

class TranslationForm(FlaskForm):
    key = StringField('Translation Key', validators=[DataRequired(), Length(min=1, max=200)])
    value = TextAreaField('Translation', validators=[DataRequired(), Length(max=10000)])
    context = SelectField('Context', choices=[], validators=[Optional()])
    plural_form = IntegerField('Plural Form', validators=[Optional()], default=0)
    is_active = BooleanField('Active', default=True)
    is_verified = BooleanField('Verified', default=False)
    notes = TextAreaField('Notes', validators=[Optional(), Length(max=500)])

class ContentTranslationForm(FlaskForm):
    language_id = SelectField('Target Language', choices=[], validators=[DataRequired()])
    content_type = SelectField('Content Type', choices=[
        ('course', 'Course'),
        ('lesson', 'Lesson'),
        ('quiz', 'Quiz'),
        ('assignment', 'Assignment')
    ], validators=[DataRequired()])
    content_id = IntegerField('Content ID', validators=[DataRequired()])
    field_name = StringField('Field Name', validators=[DataRequired()])
    original_text = TextAreaField('Original Text', validators=[DataRequired()])
    translation_method = SelectField('Translation Method', choices=[
        ('manual', 'Manual'),
        ('auto', 'Automatic'),
        ('hybrid', 'Hybrid')
    ], default='manual')