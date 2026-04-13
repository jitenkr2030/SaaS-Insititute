from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from extensions import db
from models.user import User
from models.payment import Payment
from forms import PaymentForm
import stripe
from config import Config
from datetime import datetime

# Configure Stripe
stripe.api_key = Config.STRIPE_SECRET_KEY

payment_bp = Blueprint("payment", __name__)

# Plan configurations
PLANS = {
    'basic': {
        'name': 'Basic',
        'price': 99900,  # in cents (₹999)
        'currency': 'inr',
        'features': [
            'All Modules Access',
            'Community Support',
            'Basic Templates'
        ]
    },
    'pro': {
        'name': 'Pro',
        'price': 499900,  # in cents (₹4999)
        'currency': 'inr',
        'features': [
            'Everything in Basic',
            'Source Code Access',
            'Live Sessions'
        ]
    },
    'premium': {
        'name': 'Premium',
        'price': 1999900,  # in cents (₹19999)
        'currency': 'inr',
        'features': [
            '1:1 Mentorship',
            'Startup Guidance',
            'Funding Support'
        ]
    }
}


@payment_bp.route("/buy/<plan_name>")
@login_required
def buy_plan(plan_name):
    if plan_name not in PLANS:
        flash("Invalid plan selected.", "error")
        return redirect(url_for("student.dashboard"))
    
    plan = PLANS[plan_name]
    return render_template("payment/checkout.html", plan=plan, plan_name=plan_name)


@payment_bp.route("/create-checkout-session/<plan_name>", methods=["POST"])
@login_required
def create_checkout_session(plan_name):
    if plan_name not in PLANS:
        return jsonify({'error': 'Invalid plan'}), 400
    
    plan = PLANS[plan_name]
    
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': plan['currency'],
                    'product_data': {
                        'name': f"SaaS Institute - {plan['name']} Plan",
                        'description': f"Access to {plan['name']} features",
                    },
                    'unit_amount': plan['price'],
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=f"{Config.APP_URL}/payment/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{Config.APP_URL}/payment/cancel",
            customer_email=current_user.email,
            metadata={
                'user_id': str(current_user.id),
                'plan': plan_name,
                'plan_name': plan['name']
            }
        )
        return jsonify({'id': checkout_session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@payment_bp.route("/success")
@login_required
def payment_success():
    session_id = request.args.get('session_id')
    
    if not session_id:
        flash("Invalid payment session.", "error")
        return redirect(url_for("student.dashboard"))
    
    try:
        # Retrieve the checkout session
        session = stripe.checkout.Session.retrieve(session_id)
        
        if session.payment_status == 'paid':
            # Update user plan
            plan_name = session.metadata.get('plan')
            plan_display_name = session.metadata.get('plan_name')
            
            current_user.plan = plan_name
            db.session.commit()
            
            # Create payment record
            payment = Payment(
                user_id=current_user.id,
                amount=int(session.amount_total / 100),  # Convert back to rupees
                status='completed',
                stripe_session_id=session_id,
                plan=plan_display_name
            )
            db.session.add(payment)
            db.session.commit()
            
            flash(f"Payment successful! You are now on the {plan_display_name} plan.", "success")
        else:
            flash("Payment not completed. Please contact support.", "error")
            
    except Exception as e:
        flash("Error processing payment. Please contact support.", "error")
        print(f"Payment success error: {e}")
    
    return redirect(url_for("student.dashboard"))


@payment_bp.route("/cancel")
def payment_cancel():
    flash("Payment cancelled. You can try again anytime.", "info")
    return redirect(url_for("student.dashboard"))


@payment_bp.route("/webhook", methods=['POST'])
def stripe_webhook():
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get('stripe-signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, Config.STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        return 'Invalid payload', 400
    except stripe.error.SignatureVerificationError as e:
        return 'Invalid signature', 400
    
    # Handle the event
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        
        # Update user plan and create payment record
        user_id = int(session.metadata.get('user_id'))
        plan_name = session.metadata.get('plan')
        plan_display_name = session.metadata.get('plan_name')
        
        user = User.query.get(user_id)
        if user:
            user.plan = plan_name
            
            payment = Payment(
                user_id=user_id,
                amount=int(session.amount_total / 100),
                status='completed',
                stripe_session_id=session.id,
                plan=plan_display_name
            )
            db.session.add(payment)
            db.session.commit()
    
    return '', 200


@payment_bp.route("/history")
@login_required
def payment_history():
    payments = Payment.query.filter_by(user_id=current_user.id).order_by(Payment.created_at.desc()).all()
    return render_template("payment/history.html", payments=payments)


# Legacy routes for backward compatibility
@payment_bp.route("/buy/basic")
def buy_basic():
    return redirect(url_for("payment.buy_plan", plan_name="basic"))

@payment_bp.route("/buy/pro")
def buy_pro():
    return redirect(url_for("payment.buy_plan", plan_name="pro"))

@payment_bp.route("/buy/premium")
def buy_premium():
    return redirect(url_for("payment.buy_plan", plan_name="premium"))
