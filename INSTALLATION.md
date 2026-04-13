# SaaS Institute - Enhanced Installation Guide

## Quick Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your actual configuration
```

### 3. Initialize Database
```bash
python app.py
```

## Configuration Details

### Email Setup (Gmail)
1. Enable 2-factor authentication on your Gmail account
2. Generate an App Password: https://myaccount.google.com/apppasswords
3. Use the App Password in `MAIL_PASSWORD` field

### Stripe Setup
1. Create a Stripe account: https://dashboard.stripe.com/register
2. Get your API keys from the Stripe Dashboard
3. Add keys to your `.env` file
4. Set up webhook endpoint: `https://your-domain.com/payment/webhook`

### Search Setup (Whooshee)
- Search functionality uses Whooshee for full-text search
- Automatically indexes Course, Lesson, and Module content
- Search index is created automatically on first run

## New Features Implemented

### ✅ Quiz and Assessment System
- **Multiple Question Types**: Multiple choice, true/false, short answer, essay
- **Quiz Management**: Create quizzes with time limits and passing scores
- **Attempt Tracking**: Monitor student attempts and best scores
- **Automated Grading**: Auto-grade objective questions
- **Results Analytics**: Detailed performance tracking

### ✅ File Upload and Assignment System
- **Assignment Creation**: Create assignments with due dates and file requirements
- **File Upload**: Secure file upload with type and size validation
- **Submission Tracking**: Monitor assignment submissions and status
- **Grading System**: Instructor grading with feedback
- **File Management**: Download and manage submitted files

### ✅ Notification System
- **In-App Notifications**: Real-time notification system
- **Email Notifications**: Email alerts for important events
- **Notification Types**: Assignment, quiz, grade, and general notifications
- **User Preferences**: Customizable notification settings
- **Notification History**: Complete notification tracking

### ✅ Search Functionality
- **Full-Text Search**: Search courses, lessons, and modules
- **Search Suggestions**: Auto-complete search suggestions
- **Filtered Search**: Search by content type
- **Search Analytics**: Track search usage and results

### ✅ Mobile Responsiveness Improvements
- **Mobile-First Design**: Responsive layout for all devices
- **Touch-Friendly**: Optimized for mobile interactions
- **Responsive Navigation**: Mobile menu and search
- **Responsive Tables**: Horizontal scroll for tables on mobile
- **Responsive Grids**: Adaptive grid layouts

## Enhanced Features

### ✅ Email Verification System
- Automatic email verification on registration
- Secure token-based verification
- Resend verification option

### ✅ Password Reset Functionality
- Forgot password with email reset
- Secure token-based password reset
- Time-limited reset links (1 hour)

### ✅ Profile Management System
- Complete profile editing with avatar upload
- Password change functionality
- Account deactivation option

### ✅ Basic Payment Integration
- Stripe payment integration
- Secure checkout process
- Payment history tracking

### ✅ Input Validation & Security
- CSRF protection on all forms
- Form validation with error messages
- Secure password hashing

## File Structure
```
├── app.py                 # Main application
├── config.py             # Configuration
├── extensions.py         # Flask extensions
├── forms.py              # Form validation
├── models/               # Database models
│   ├── user.py          # User model
│   ├── course.py        # Course model (with search)
│   ├── lesson.py        # Lesson model (with search)
│   ├── module.py        # Module model (with search)
│   ├── quiz.py          # Quiz and assessment models
│   ├── assignment.py    # Assignment and file models
│   ├── notification.py  # Notification models
│   ├── payment.py       # Payment model
│   └── enrollment.py    # Enrollment model
├── routes/               # Application routes
│   ├── auth.py          # Authentication
│   ├── quiz.py          # Quiz system
│   ├── assignment.py    # Assignment system
│   ├── notification.py  # Notification system
│   ├── search.py        # Search functionality
│   └── ...              # Other existing routes
├── templates/            # HTML templates
│   ├── base.html        # Enhanced base template
│   ├── quiz/            # Quiz templates
│   ├── assignment/      # Assignment templates
│   ├── notification/    # Notification templates
│   ├── search/          # Search templates
│   └── ...              # Other existing templates
├── static/uploads/       # User uploads
│   ├── avatars/         # Profile pictures
│   └── assignment/      # Assignment files
└── database/            # SQLite database
```

## API Endpoints

### Quiz System
- `GET /quiz/<id>` - View quiz details
- `POST /quiz/take/<id>` - Take quiz
- `GET /quiz/results/<attempt_id>` - View results
- `GET /quiz/create/<lesson_id>` - Create quiz (instructor)

### Assignment System
- `GET /assignment/<id>` - View assignment
- `POST /assignment/submit/<id>` - Submit assignment
- `GET /assignment/download/<submission_id>` - Download file
- `POST /assignment/grade/<submission_id>` - Grade assignment (instructor)

### Notification System
- `GET /notifications/` - List notifications
- `GET /notifications/unread-count` - Get unread count
- `POST /notifications/mark-read/<id>` - Mark as read
- `GET /notifications/preferences` - Notification settings

### Search System
- `GET /search/` - Search content
- `GET /search/api/suggestions` - Search suggestions

## Security Notes
- Change the default SECRET_KEY in production
- Use HTTPS in production
- Keep your Stripe keys secure
- Regularly update dependencies
- File upload validation prevents malicious uploads
- CSRF protection on all forms

## Test Accounts
After running the app, these accounts are created automatically:
- **Admin**: admin@saas.com / admin123
- **Instructor**: instructor@saas.com / instructor123  
- **Student**: student@saas.com / student123

## Mobile Features
- Responsive design works on all screen sizes
- Touch-friendly navigation and buttons
- Mobile-optimized search and notifications
- Swipe-friendly tables and forms
- Optimized performance for mobile devices

## Performance Considerations
- Search indexing for fast content discovery
- Efficient file upload handling
- Optimized database queries
- Responsive image loading
- Minimal JavaScript for fast loading

## Troubleshooting

### Search Not Working
- Ensure Whooshee is properly installed
- Check that search index is created
- Run `whooshee.reindex()` if needed

### File Upload Issues
- Check upload directory permissions
- Verify file size limits
- Ensure allowed file types are configured

### Notification Issues
- Check email configuration
- Verify notification preferences
- Check browser console for JavaScript errors

### Mobile Issues
- Test on actual mobile devices
- Check viewport meta tag
- Verify responsive breakpoints