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

## New Features Implemented

### ✅ Email Verification System
- Automatic email verification on registration
- Secure token-based verification
- Resend verification option

### ✅ Password Reset Functionality
- Forgot password with email reset
- Secure token-based password reset
- Time-limited reset links (1 hour)

### ✅ Profile Management
- Edit profile information
- Avatar upload functionality
- Password change
- Account deactivation

### ✅ Basic Payment Integration
- Stripe payment integration
- Secure checkout process
- Payment history tracking
- Webhook handling for payment confirmation

### ✅ Input Validation & Security
- CSRF protection on all forms
- Form validation with error messages
- Secure password hashing
- Input sanitization

## Test Accounts
After running the app, these accounts are created automatically:
- **Admin**: admin@saas.com / admin123
- **Instructor**: instructor@saas.com / instructor123  
- **Student**: student@saas.com / student123

## Security Notes
- Change the default SECRET_KEY in production
- Use HTTPS in production
- Keep your Stripe keys secure
- Regularly update dependencies

## File Structure
```
├── app.py                 # Main application
├── config.py             # Configuration
├── extensions.py         # Flask extensions
├── forms.py              # Form validation
├── models/               # Database models
├── routes/               # Application routes
├── templates/            # HTML templates
│   ├── profile/          # Profile templates
│   └── payment/          # Payment templates
├── static/uploads/       # User uploads
└── database/            # SQLite database
```