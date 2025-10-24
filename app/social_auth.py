# app/social_auth.py (Corrected)

import os
import secrets
import string
import requests
import bcrypt
from urllib.parse import urlencode
from flask import redirect, request, session, url_for
from app.extensions import mysql
from MySQLdb.cursors import DictCursor
from dotenv import load_dotenv
from datetime import datetime, timedelta

from app.routes.auth import (
    ALLOWED_ADMIN_EMAIL,
    _generate_otp,
    _now,
    send_otp_email,
    OTP_EXPIRE_MIN,
    OTP_RESEND_COOLDOWN_SEC
)

load_dotenv()


# ---------------- GOOGLE OAUTH CONFIG ----------------
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:5000/login/google/authorized")
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]

# ---------------- FACEBOOK OAUTH CONFIG ----------------
FACEBOOK_CLIENT_ID = os.getenv("FACEBOOK_CLIENT_ID", "")
FACEBOOK_CLIENT_SECRET = os.getenv("FACEBOOK_CLIENT_SECRET", "")
FACEBOOK_REDIRECT_URI = os.getenv("FACEBOOK_REDIRECT_URI", "http://localhost:5000/login/facebook/authorized")
FACEBOOK_AUTH_ENDPOINT = "https://www.facebook.com/v17.0/dialog/oauth"
FACEBOOK_TOKEN_ENDPOINT = "https://graph.facebook.com/v17.0/oauth/access_token"
FACEBOOK_USERINFO_ENDPOINT = "https://graph.facebook.com/me"
FACEBOOK_SCOPES = ["email", "public_profile"]


# ---------------- HELPERS ----------------
def _random_string(n=40):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))

# ---------------- GOOGLE AUTH ----------------
def begin_google_oauth():
    # This function is correct and remains unchanged
    state = _random_string(32)
    session["google_oauth_state"] = state
    # The 'role' from the request.args is automatically added to the redirect URL by Flask
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "state": state,
        "prompt": "select_account",
    }
    # We need to preserve the role query parameter
    if 'role' in request.args:
        params['state'] = f"{state}|role={request.args.get('role')}"
        
    return redirect(f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}")

def handle_google_callback():
    # This function is correct and remains unchanged
    from flask import flash
    # The state may contain our role, so we need to parse it
    full_state = request.args.get("state", "")
    state_parts = full_state.split('|role=')
    sent_state = state_parts[0]
    if len(state_parts) > 1:
        session['signup_role'] = state_parts[1]

    saved_state = session.pop("google_oauth_state", None)
    if not saved_state or sent_state != saved_state:
        flash("Invalid OAuth state. Please try again.", "danger")
        return redirect(url_for("auth.signin_page"))

    if request.args.get("error"):
        flash(f"Google sign-in cancelled: {request.args.get('error')}", "warning")
        return redirect(url_for("auth.signin_page"))

    code = request.args.get("code")
    if not code:
        flash("Missing authorization code from Google.", "danger")
        return redirect(url_for("auth.signin_page"))

    token_payload = {
        "code": code, "client_id": GOOGLE_CLIENT_ID, "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI, "grant_type": "authorization_code",
    }
    try:
        token_res = requests.post(GOOGLE_TOKEN_ENDPOINT, data=token_payload, timeout=15)
        token_res.raise_for_status()
    except requests.exceptions.RequestException:
        flash("Token exchange failed.", "danger")
        return redirect(url_for("auth.signin_page"))

    token = token_res.json()
    access_token = token.get("access_token")
    if not access_token:
        flash("No access token from Google.", "danger")
        return redirect(url_for("auth.signin_page"))

    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        ures = requests.get(GOOGLE_USERINFO_ENDPOINT, headers=headers, timeout=15)
        ures.raise_for_status()
    except requests.exceptions.RequestException:
        flash("Failed to fetch Google profile.", "danger")
        return redirect(url_for("auth.signin_page"))
    
    info = ures.json()
    email = info.get("email")
    name = info.get("name")
    
    if not email:
        flash("Google did not return an email address.", "danger")
        return redirect(url_for("auth.signin_page"))

    return _finalize_oauth_user(email, name, provider="Google")

# ---------------- FACEBOOK AUTH ----------------
def begin_facebook_oauth():
    # This function is correct and remains unchanged
    state = _random_string(32)
    session["facebook_oauth_state"] = state
    params = {
        "client_id": FACEBOOK_CLIENT_ID,
        "redirect_uri": FACEBOOK_REDIRECT_URI,
        "state": state,
        "scope": ",".join(FACEBOOK_SCOPES),
    }
    if 'role' in request.args:
        params['state'] = f"{state}|role={request.args.get('role')}"
    return redirect(f"{FACEBOOK_AUTH_ENDPOINT}?{urlencode(params)}")

def handle_facebook_callback():
    # This needs to be implemented fully, mirroring the Google callback logic
    pass 


# -----------------------------------------------------------------
# COMPLETELY REWRITTEN - Common User Handling
# -----------------------------------------------------------------
def _finalize_oauth_user(email, name, provider="OAuth"):
    mode = session.get("oauth_mode", "signin")
    cur = mysql.connection.cursor(cursorclass=DictCursor)
    cur.execute("SELECT id, role FROM users WHERE email=%s", (email,))
    existing_user = cur.fetchone()

    # ---------- Signin Logic (Unchanged) ----------
    if mode == "signin":
        session.pop("oauth_mode", None)
        if not existing_user:
            cur.close()
            return {"status": "error", "message": f"No account found for this {provider} email. Please sign up first.", "category": "warning"}
        
        session["user_id"] = existing_user['id']
        session["role"] = existing_user['role']
        session["user_name"] = name
        cur.close()
        return {"status": "success", "message": f"Welcome back, {name}!", "category": "success"}

    # ---------- Signup Logic (MODIFIED) ----------
    session.pop("oauth_mode", None)
    if existing_user:
        cur.close()
        return {"status": "error", "message": "Email already exists. Please sign in instead.", "category": "warning"}

    # This now correctly uses the role selected on the previous page
    desired_role = session.pop("signup_role", "student")
    
    cur.execute("SELECT * FROM pending_teachers WHERE email=%s", (email,))
    pending_teacher = cur.fetchone()

    # --- Teacher signup flow ---
    if desired_role == "teacher":
        if not pending_teacher:
            cur.close()
            return {"status": "error", "message": f"This email has not been pre-registered by an administrator.", "category": "danger"}

        # Teacher is pre-registered. Start the OTP validation flow.
        random_pw = _random_string(24).encode("utf-8")
        random_hash = bcrypt.hashpw(random_pw, bcrypt.gensalt()).decode("utf-8")
        otp = _generate_otp()
        
        session['pending_teacher_verification'] = {
            'name': name, 'email': email, 'password': random_hash,
            'department_id': pending_teacher['department_id'], 'otp': otp,
            'otp_expiry': (_now() + timedelta(minutes=OTP_EXPIRE_MIN)).timestamp()
        }
        
        send_otp_email(email, otp)
        cur.close()
        return {"status": "needs_teacher_otp", "message": "Your email is pre-registered! An OTP has been sent to complete your registration.", "category": "info"}

    # --- Student signup flow ---
    elif desired_role == "student":
        if pending_teacher:
            cur.close()
            return {"status": "error", "message": f"This email is pre-registered for a teacher account. Please select the 'Teacher' role to sign up.", "category": "danger"}

        random_pw = _random_string(24).encode("utf-8")
        random_hash = bcrypt.hashpw(random_pw, bcrypt.gensalt()).decode("utf-8")
        
        session['pending_signup_data'] = {
            'name': name, 'email': email,
            'password': random_hash, 'role': 'student'
        }
        cur.close()
        return { "status": "needs_onboarding" }
    
    # --- Admin signup flow (Unchanged) ---
    elif desired_role == "admin":
        if email != ALLOWED_ADMIN_EMAIL:
            cur.close()
            return {"status": "error", "message": "You are not authorized to sign up as an admin.", "category": "danger"}
        
        # ... (rest of your original admin logic) ...
        random_pw = _random_string(24).encode("utf-8")
        random_hash = bcrypt.hashpw(random_pw, bcrypt.gensalt()).decode("utf-8")
        cur.execute("INSERT INTO users (name, email, password, role, is_verified) VALUES (%s, %s, %s, %s, 0)", (name, email, random_hash, "admin"))
        mysql.connection.commit()
        user_id = cur.lastrowid
        code = _generate_otp()
        expires_at = _now() + timedelta(minutes=OTP_EXPIRE_MIN)
        resend_after = _now() + timedelta(seconds=OTP_RESEND_COOLDOWN_SEC)
        cur.execute("""INSERT INTO user_verifications (user_id, code, expires_at, resend_after, attempts) VALUES (%s, %s, %s, %s, 0)""", (user_id, code, expires_at, resend_after))
        mysql.connection.commit()
        send_otp_email(email, code)
        session["pending_verification"] = {'user_id': user_id, 'email': email, 'role': 'admin'}
        cur.close()
        return {"status": "pending_verification", "message": "Account created! We've sent a verification code to your email.", "category": "info"}

    # Fallback case
    cur.close()
    return { "status": "error", "message": "An unknown error occurred during signup.", "category": "danger" }