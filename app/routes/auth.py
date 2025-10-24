# app/routes/auth.py (FINAL MERGED VERSION)

import os
import ssl
import smtplib
import bcrypt
import random
from datetime import datetime, timedelta
from email.message import EmailMessage

from flask import (
    Blueprint, render_template, redirect, url_for, session, flash, request, jsonify
)
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from MySQLdb.cursors import DictCursor

from app.extensions import mysql
from dotenv import load_dotenv
load_dotenv()


auth_bp = Blueprint("auth", __name__)

# -----------------------------
# Config from environment
# -----------------------------
SECRET_KEY = os.getenv("SECRET_KEY")
MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "no-reply@example.com")
MAIL_SERVER = os.getenv("MAIL_SERVER")
MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
OTP_EXPIRE_MIN = 10
OTP_RESEND_COOLDOWN_SEC = 60
OTP_MAX_ATTEMPTS = 5
ALLOWED_ADMIN_EMAIL = os.getenv("ALLOWED_ADMIN_EMAIL")

# -----------------------------
# Helpers
# -----------------------------
def _signer():
    return URLSafeTimedSerializer(SECRET_KEY, salt="password-reset-v1")

def _generate_otp() -> str:
    return str(random.randint(100000, 999999))

def _now():
    return datetime.utcnow()

# YOUR ORIGINAL, WORKING EMAIL FUNCTION
def _send_email(to_email: str, subject: str, body: str) -> str:
    if not MAIL_SERVER or not MAIL_USERNAME or not MAIL_PASSWORD:
        print("\n[DEV EMAIL] To:", to_email, "\n[DEV EMAIL] Subject:", subject, "\n[DEV EMAIL] Body:\n", body, "\n")
        return "dev"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = MAIL_DEFAULT_SENDER or MAIL_USERNAME
    msg["To"] = to_email
    msg.set_content(body)
    try:
        if MAIL_USE_SSL:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(MAIL_SERVER, MAIL_PORT, context=context) as server:
                server.login(MAIL_USERNAME, MAIL_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(MAIL_SERVER, MAIL_PORT) as server:
                if MAIL_USE_TLS:
                    server.starttls(context=ssl.create_default_context())
                server.login(MAIL_USERNAME, MAIL_PASSWORD)
                server.send_message(msg)
        return "sent"
    except Exception as e:
        print(f"[SMTP ERROR] Could not send email: {e}")
        return "error"

def send_otp_email(to_email: str, otp: str):
    subject = "Your Smart Attendance Verification Code"
    body = (f"Hi,\n\nYour verification code is: {otp}\n\nThis code is valid for {OTP_EXPIRE_MIN} minutes.")
    _send_email(to_email, subject, body)
    
def _send_reset_email(to_email: str, reset_url: str) -> str:
    subject = "Reset your password"
    body = (f"Hi,\n\nClick the link below to reset your password (valid for 60 minutes):\n{reset_url}\n\nIf you didn't request this, you can ignore this email.")
    status = _send_email(to_email, subject, body)
    if status != "sent":
        print("\n[FALLBACK] Password reset link:", reset_url, "\n")
    return status

# -----------------------------
# Pages
# -----------------------------
@auth_bp.route("/")
def signin_page():
    if "user_id" in session:
        if session.get("role") == "admin":
            return redirect(url_for("admin.admin_dashboard"))
        elif session.get("role") == "teacher":
            return redirect(url_for("teacher.teacher_dashboard"))
        return redirect(url_for("student.student_dashboard"))
    return render_template("auth.html", mode="signin")

@auth_bp.route("/signup")
def signup_page():
    if "user_id" in session:
        return redirect(url_for('auth.signin_page'))
    
    cursor = None
    departments = []
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id, name FROM departments ORDER BY name")
        departments = cursor.fetchall()
    except Exception as e:
        print(f"Error fetching departments for signup: {e}")
    finally:
        if cursor: cursor.close()
            
    return render_template("auth.html", mode="signup", departments=departments)

@auth_bp.route("/signup/cancel")
def cancel_signup():
    session.pop('pending_signup_data', None)
    session.pop('student_otp', None)
    session.pop('student_otp_expiry', None)
    session.pop('enrollment_no_to_claim', None)
    session.pop('pending_teacher_verification', None) # Also clear pending teacher key
    
    flash("Signup process has been canceled.", "info")
    return redirect(url_for('auth.signin_page'))

# -----------------------------
# NEW & CORRECTED REGISTRATION LOGIC
# -----------------------------
@auth_bp.route("/register", methods=["POST"])
def register():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "").strip().lower()

    if not all([name, email, password, role]):
        flash("All fields, including role selection, are required.", "danger")
        return redirect(url_for('auth.signup_page'))

    cursor = mysql.connection.cursor(DictCursor)
    
    cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
    if cursor.fetchone():
        cursor.close()
        flash("An account with this email already exists. Please sign in.", "warning")
        return redirect(url_for('auth.signin_page'))

    cursor.execute("SELECT * FROM pending_teachers WHERE email=%s", (email,))
    pending_teacher = cursor.fetchone()

    if role == "student":
        if pending_teacher:
            cursor.close()
            flash("This email is pre-registered for a teacher account. Please select the 'Teacher' role.", "danger")
            return redirect(url_for('auth.signup_page'))
        
        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        session['pending_signup_data'] = {'name': name, 'email': email, 'password': hashed_pw, 'role': 'student'}
        cursor.close()
        return redirect(url_for('student.student_onboarding'))

    elif role == "teacher":
        if not pending_teacher:
            cursor.close()
            flash("This teacher email has not been pre-registered by an administrator.", "danger")
            return redirect(url_for('auth.signup_page'))
        
        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        otp = _generate_otp()
        
        session['pending_teacher_verification'] = {
            'name': name, 'email': email, 'password': hashed_pw,
            'department_id': pending_teacher['department_id'], 'otp': otp,
            'otp_expiry': (datetime.utcnow() + timedelta(minutes=OTP_EXPIRE_MIN)).timestamp()
        }
        
        send_otp_email(email, otp)
        flash("Your email is pre-registered! An OTP has been sent to complete your registration.", "info")
        cursor.close()
        return redirect(url_for('auth.validate_teacher_otp'))
    
    elif role == "admin":
        if email != ALLOWED_ADMIN_EMAIL:
            cursor.close()
            flash("You cannot register as admin.", "danger")
            return redirect(url_for('auth.signup_page'))
        
        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        cursor.execute(
            "INSERT INTO users (name, email, password, role, is_verified) VALUES (%s, %s, %s, %s, 0)",
            (name, email, hashed_pw, "admin")
        )
        mysql.connection.commit()
        user_id = cursor.lastrowid
        cursor.close()

        session['pending_verification'] = { 'user_id': user_id, 'email': email, 'role': 'admin' }
        return redirect(url_for('auth.send_verification_otp'))
    
    else:
        cursor.close()
        flash("Invalid role selected.", "danger")
        return redirect(url_for('auth.signup_page'))

# ----------------------------------------------------
# NEW - Teacher-Specific OTP Verification
# ----------------------------------------------------
@auth_bp.route("/validate-teacher", methods=["GET", "POST"])
def validate_teacher_otp():
    if 'pending_teacher_verification' not in session:
        flash("Your verification session is invalid. Please start the signup process again.", "warning")
        return redirect(url_for("auth.signup_page"))

    if request.method == "POST":
        user_otp = request.form.get("otp", "").strip()
        verification_data = session['pending_teacher_verification']
        
        if datetime.utcnow().timestamp() > verification_data.get('otp_expiry', 0):
            session.pop('pending_teacher_verification', None)
            flash("OTP has expired. Please try signing up again.", "danger")
            return redirect(url_for("auth.signup_page"))
            
        if verification_data.get('otp') != user_otp:
            flash("Invalid OTP. Please try again.", "danger")
            return render_template("validation.html", validation_url=url_for('auth.validate_teacher_otp'))

        cursor = None
        try:
            cursor = mysql.connection.cursor(DictCursor)
            cursor.execute(
                "INSERT INTO users (name, email, password, role, department_id, is_verified) VALUES (%s, %s, %s, 'teacher', %s, 1)",
                (verification_data['name'], verification_data['email'], verification_data['password'], verification_data['department_id'])
            )
            new_user_id = cursor.lastrowid
            cursor.execute("DELETE FROM pending_teachers WHERE email = %s", (verification_data['email'],))
            mysql.connection.commit()

            session.clear()
            session['user_id'] = new_user_id
            session['role'] = 'teacher'
            session['user_name'] = verification_data['name']
            session.permanent = True
            
            flash("Verification successful! Welcome to your dashboard.", "success")
            return redirect(url_for("teacher.teacher_dashboard"))
        except Exception as e:
            mysql.connection.rollback()
            print(f"ERROR creating teacher account: {e}")
            flash("An error occurred. Please contact support.", "danger")
            return redirect(url_for("auth.signup_page"))
        finally:
            if cursor: cursor.close()

    return render_template("validation.html", validation_url=url_for('auth.validate_teacher_otp'))

# -----------------------------
# Unified OTP Verification (PRESERVED FROM ORIGINAL)
# -----------------------------
@auth_bp.route("/send-otp")
def send_verification_otp():
    user_data = session.get('pending_verification') or session.get('pending_signup_data')
    if not user_data or 'user_id' not in session['pending_signup_data']:
        flash("Your session has expired or is invalid. Please start over.", "warning")
        return redirect(url_for('auth.signup_page'))

    user_id = session['pending_signup_data']['user_id']
    email = session['pending_signup_data']['email']
    
    otp = _generate_otp()
    expires_at = _now() + timedelta(minutes=OTP_EXPIRE_MIN)
    resend_after = _now() + timedelta(seconds=OTP_RESEND_COOLDOWN_SEC)

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO user_verifications (user_id, code, expires_at, resend_after, attempts)
        VALUES (%s, %s, %s, %s, 0)
        ON DUPLICATE KEY UPDATE code=%s, expires_at=%s, resend_after=%s, attempts=0
    """, (user_id, otp, expires_at, resend_after, otp, expires_at, resend_after))
    mysql.connection.commit()
    cur.close()

    send_otp_email(email, otp)
    flash("We've sent a verification code to your email.", "info")
    session['pending_verification'] = session.pop('pending_signup_data')
    return redirect(url_for('auth.validate_page'))

@auth_bp.route("/validate", methods=["GET"])
def validate_page():
    if 'pending_verification' not in session:
        return redirect(url_for('auth.signup_page'))
    
    return render_template("validation.html")

@auth_bp.route("/validate", methods=["POST"])
def validate_otp():
    if 'pending_verification' not in session:
        flash("Your session has expired. Please try again.", "warning")
        return redirect(url_for('auth.signup_page'))

    user_id = session['pending_verification']['user_id']
    role = session['pending_verification']['role']
    code_entered = request.form.get("code", "").strip()

    cur = mysql.connection.cursor(DictCursor)
    cur.execute("SELECT * FROM user_verifications WHERE user_id=%s", (user_id,))
    verification = cur.fetchone()

    if not verification or _now() > verification['expires_at'] or verification['attempts'] >= OTP_MAX_ATTEMPTS:
        cur.close()
        flash("Verification code is invalid or expired. Please request a new one.", "danger")
        return redirect(url_for('auth.validate_page'))

    if verification['code'] != code_entered:
        cur.execute("UPDATE user_verifications SET attempts = attempts + 1 WHERE user_id=%s", (user_id,))
        mysql.connection.commit()
        cur.close()
        flash("Invalid code. Please try again.", "danger")
        return redirect(url_for('auth.validate_page'))

    if role == 'teacher':
        new_password = session['pending_verification']['password']
        cur.execute("UPDATE users SET password=%s, is_verified=1 WHERE id=%s", (new_password, user_id))
    else: # Admin or Student
        cur.execute("UPDATE users SET is_verified=1 WHERE id=%s", (user_id,))
    
    mysql.connection.commit()
    cur.execute("DELETE FROM user_verifications WHERE user_id=%s", (user_id,))
    mysql.connection.commit()
    cur.close()

    session.clear()
    session['user_id'] = user_id
    session['role'] = role
    session.permanent = True
    
    flash("Verification successful. Welcome!", "success")
    if role == 'admin':
        return redirect(url_for('admin.admin_dashboard'))
    else:
        return redirect(url_for('student.student_dashboard'))

@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    if 'pending_verification' not in session:
        return jsonify({"status": "error", "message": "Session expired."})

    user_id = session['pending_verification']['user_id']
    email = session['pending_verification']['email']

    cur = mysql.connection.cursor(DictCursor)
    cur.execute("SELECT resend_after FROM user_verifications WHERE user_id=%s", (user_id,))
    verification = cur.fetchone()

    if verification and verification['resend_after'] and _now() < verification['resend_after']:
        cur.close()
        return jsonify({"status": "error", "message": "Please wait before resending."})
    
    otp = _generate_otp()
    expires_at = _now() + timedelta(minutes=OTP_EXPIRE_MIN)
    resend_after = _now() + timedelta(seconds=OTP_RESEND_COOLDOWN_SEC)
    cur.execute("""
        UPDATE user_verifications SET code=%s, expires_at=%s, resend_after=%s, attempts=0
        WHERE user_id=%s
    """, (otp, expires_at, resend_after, user_id))
    mysql.connection.commit()
    cur.close()
    
    send_otp_email(email, otp)
    return jsonify({"status": "success", "message": "A new code has been sent to your email."})

# -----------------------------
# Login & Logout
# -----------------------------
@auth_bp.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    cur = None

    try:
        cur = mysql.connection.cursor(cursorclass=DictCursor)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()

        if user and bcrypt.checkpw(password.encode("utf-8"), user['password'].encode("utf-8")):
            if not user['is_verified']:
                session['pending_verification'] = {'user_id': user['id'], 'email': user['email'], 'role': user['role']}
                flash("Your account is not verified. Please complete the verification process.", "warning")
                return redirect(url_for('auth.send_verification_otp'))

            session.clear()
            session["user_id"] = user['id']
            session["role"] = user['role']
            session["department_id"] = user['department_id']
            session['user_name'] = user['name'] # Add user_name
            session.permanent = True

            if user['role'] == "admin": return redirect(url_for("admin.admin_dashboard"))
            if user['role'] == "teacher": return redirect(url_for("teacher.teacher_dashboard"))
            if user['role'] == "student":
                cur.execute("SELECT id FROM students WHERE user_id = %s", (user['id'],))
                if not cur.fetchone():
                    session.pop('user_id', None)
                    session['pending_signup_data'] = {
                        'name': user['name'], 'email': user['email'], 'password': user['password'],
                        'role': 'student', 'department_id': user['department_id'], 'existing_user': True
                    }
                    return redirect(url_for("student.student_onboarding"))
                return redirect(url_for("student.student_dashboard"))
    finally:
        if cur: cur.close()

    flash("Wrong email or password.", "danger")
    return redirect(url_for("auth.signin_page"))

@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.signin_page"))

# -----------------------------
# Password Reset (Unchanged)
# -----------------------------
@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not email:
            flash("Please enter your email address.", "warning")
            return render_template("forgot_password.html")
        cur = mysql.connection.cursor()
        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()
        if user:
            token = _signer().dumps({"email": email})
            reset_url = url_for("auth.reset_password", token=token, _external=True)
            _send_reset_email(email, reset_url)
        flash("If that email exists, we’ve sent a reset link.", "info")
        return redirect(url_for('auth.signin_page'))
    return render_template("forgot_password.html")

@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        data = _signer().loads(token, max_age=3600)
        email = data.get("email")
    except (SignatureExpired, BadSignature):
        flash("Invalid or expired password reset link.", "danger")
        return redirect(url_for('auth.forgot_password'))

    if request.method == "POST":
        new_pw = request.form.get("password", "")
        if len(new_pw) < 6:
            flash("Password must be at least 6 characters.", "warning")
            return render_template("reset_password.html", token=token)
        
        hpw = bcrypt.hashpw(new_pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        cur = mysql.connection.cursor()
        cur.execute("UPDATE users SET password=%s WHERE email=%s", (hpw, email))
        mysql.connection.commit()
        cur.close()
        flash("Your password has been reset successfully. You can now sign in.", "success")
        return redirect(url_for('auth.signin_page'))

    return render_template("reset_password.html", token=token)