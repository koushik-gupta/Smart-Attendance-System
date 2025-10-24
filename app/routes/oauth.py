# routes/oauth.py

from flask import Blueprint, session, redirect, url_for, flash, request
# MODIFIED: Corrected the import path for social_auth
from app.social_auth import (
    begin_google_oauth,
    handle_google_callback,
    begin_facebook_oauth,
    handle_facebook_callback,
)
from app.extensions import mysql
from MySQLdb.cursors import DictCursor
from werkzeug.wrappers import Response as ResponseBase

oauth_bp = Blueprint("oauth", __name__)

# ---------------- Google ----------------
@oauth_bp.route("/oauth/google/login")
def start_google_login():
    session["oauth_mode"] = "signin"
    return begin_google_oauth()

@oauth_bp.route("/oauth/google/signup")
def start_google_signup():
    role = request.args.get('role', 'student')
    session["signup_role"] = role
    session["oauth_mode"] = "signup"
    return begin_google_oauth()

# REPLACED with new, cleaner logic to handle all cases
@oauth_bp.route("/login/google/authorized")
def google_authorized():
    result = handle_google_callback()
    
    print("--- OAUTH.PY ---")
    print(f"Received result: {result}")

    if isinstance(result, ResponseBase):
        return result

    status = result.get('status')
    
    # Always flash a message if one is provided
    if result.get('message'):
        flash(result.get('message'), result.get('category', 'info'))

    # Handle different statuses from social_auth.py
    if status == 'error':
        return redirect(url_for("auth.signup_page"))
    
    # NEW: Handle the teacher OTP flow
    if status == 'needs_teacher_otp':
        return redirect(url_for("auth.validate_teacher_otp"))
        
    if status == 'needs_onboarding':
        return redirect(url_for("student.student_onboarding"))
        
    if status == 'pending_admin': # Preserved from your original logic
        return redirect(url_for("auth.admin_validate_page"))

    if status == 'success':
        role = session.get("role")
        if role == "admin":
            return redirect(url_for("admin.admin_dashboard"))
        elif role == "teacher":
            return redirect(url_for("teacher.teacher_dashboard"))
        elif role == "student":
            # This check is still useful for sign-ins of existing but incomplete student accounts
            cur = None
            try:
                cur = mysql.connection.cursor(cursorclass=DictCursor)
                cur.execute("SELECT id FROM students WHERE user_id = %s", (session.get("user_id"),))
                if cur.fetchone():
                    return redirect(url_for("student.student_dashboard"))
                else:
                    return redirect(url_for("student.student_onboarding"))
            finally:
                if cur: cur.close()
    
    # Fallback for any other case
    return redirect(url_for("auth.signin_page"))


# ---------------- Facebook ----------------
@oauth_bp.route("/oauth/facebook/login")
def start_facebook_login():
    session["oauth_mode"] = "signin"
    return begin_facebook_oauth()

@oauth_bp.route("/oauth/facebook/signup")
def start_facebook_signup():
    role = request.args.get('role', 'student')
    session["signup_role"] = role
    session["oauth_mode"] = "signup"
    return begin_facebook_oauth()

@oauth_bp.route("/login/facebook/authorized")
def facebook_authorized():
    # This would be updated similarly to the google_authorized function
    result = handle_facebook_callback()
    # ... (implementation would mirror the Google logic) ...
    return redirect(url_for("auth.signin_page"))