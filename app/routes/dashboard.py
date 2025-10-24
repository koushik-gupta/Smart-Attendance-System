from flask import Blueprint, render_template, redirect, url_for, session, flash
from app.extensions import mysql
from functools import wraps

dashboard_bp = Blueprint("dashboard", __name__)

# ---------- decorators ----------
def login_required(f):
    @wraps(f)
    def _wrap(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the dashboard", "warning")
            return redirect(url_for("auth.signin_page"))
        return f(*args, **kwargs)
    return _wrap

def role_required(role):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session or session.get("role") != role:
                flash("Unauthorized access.", "danger")
                return redirect(url_for("auth.signin_page"))
            return f(*args, **kwargs)
        return decorated
    return wrapper

# ---------- Delete Account ----------
@dashboard_bp.route("/delete_account", methods=["POST"])
@login_required
def delete_account():
    uid = session["user_id"]
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM users WHERE id=%s", (uid,))
    mysql.connection.commit()
    cur.close()
    session.pop("user_id", None)
    session.pop("role", None)
    flash("Your account has been deleted.", "info")
    return redirect(url_for("auth.signin_page"))
