from flask import Blueprint, redirect, render_template

payment_bp = Blueprint("payment", __name__)

# -----------------------
# BUY BASIC
# -----------------------
@payment_bp.route("/buy/basic")
def buy_basic():
    return render_template("payment.html", plan="Basic", price=999)


# -----------------------
# BUY PRO
# -----------------------
@payment_bp.route("/buy/pro")
def buy_pro():
    return render_template("payment.html", plan="Pro", price=4999)


# -----------------------
# BUY PREMIUM
# -----------------------
@payment_bp.route("/buy/premium")
def buy_premium():
    return render_template("payment.html", plan="Premium", price=19999)
