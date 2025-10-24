# app/routes/teacher.py (Updated for Beacon Sessions)

from flask import (
    Blueprint, render_template, redirect, url_for, session, flash, request, jsonify
)
import datetime
from functools import wraps
from MySQLdb.cursors import DictCursor

from app.extensions import mysql

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")

# ---------- Decorators (Copied from admin.py for security) ----------

def login_required(f):
    """Ensures a user is logged in before accessing a view."""
    @wraps(f)
    def _wrap(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page", "warning")
            return redirect(url_for("auth.signin_page"))
        return f(*args, **kwargs)
    return _wrap

def role_required(*roles):
    """Ensures the logged-in user has one of the specified roles."""
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for('auth.signin_page'))
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

# ============================================
# Teacher Dashboard (MODIFIED)
# ============================================
@teacher_bp.route("/dashboard")
@login_required
@role_required("teacher")
def teacher_dashboard():
    """Renders the main dashboard for teachers, showing TODAY'S schedule."""
    teacher_id = session.get("user_id")
    today_day_name = datetime.datetime.now().strftime('%A')
    
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        # NEW QUERY: Fetch today's scheduled classes for this teacher
        query = """
            SELECT
                sch.id as schedule_id,
                sch.time_slot,
                sch.section,
                sub.id as subject_id,
                sub.name as subject_name,
                sub.code as subject_code,
                -- Check if a session is currently active for this class
                aas.id IS NOT NULL AS is_active,
                aas.session_end_time
            FROM schedule sch
            JOIN subjects sub ON sch.subject_id = sub.id
            JOIN teacher_subject_assignments tsa ON sch.subject_id = tsa.subject_id
            LEFT JOIN active_attendance_sessions aas ON sch.subject_id = aas.subject_id AND sch.section = aas.section AND aas.session_end_time > NOW()
            WHERE tsa.teacher_id = %s AND sch.day_of_week = %s
            ORDER BY sch.time_slot;
        """
        cursor.execute(query, (teacher_id, today_day_name))
        todays_schedule = cursor.fetchall()
        
        # Pass the datetime object to the template for formatting
        return render_template("teacher_dashboard.html", todays_schedule=todays_schedule, now=datetime.datetime.now)
        
    except Exception as e:
        flash("An error occurred while loading your dashboard.", "danger")
        print(f"Error fetching teacher dashboard data: {e}")
        return redirect(url_for("auth.signin_page"))
    finally:
        if cursor:
            cursor.close()

# ============================================
# Attendance Management for Teachers
# ============================================
@teacher_bp.route("/attendance")
@login_required
@role_required("teacher")
def view_attendance():
    """Page for teachers to view and manage attendance for their subjects."""
    teacher_id = session.get("user_id")
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("""
            SELECT s.id, s.name, s.code
            FROM subjects s
            JOIN teacher_subject_assignments tsa ON s.id = tsa.subject_id
            WHERE tsa.teacher_id = %s
            ORDER BY s.name
        """, (teacher_id,))
        subjects = cursor.fetchall()
        return render_template("teacher_attendance.html", subjects=subjects)
    except Exception as e:
        flash("Could not load attendance page.", "danger")
        print(f"Error loading teacher attendance page: {e}")
        return redirect(url_for("teacher.teacher_dashboard"))
    finally:
        if cursor:
            cursor.close()

@teacher_bp.route("/api/attendance-for-subject")
@login_required
@role_required("teacher")
def get_attendance_for_subject():
    teacher_id = session.get("user_id")
    subject_id = request.args.get("subject_id")
    section = request.args.get("section")
    date_str = request.args.get("date")

    if not all([subject_id, section, date_str]):
        return jsonify({"status": "error", "message": "Subject, section, and date are required."})

    try:
        filter_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({"status": "error", "message": "Invalid date format."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        cursor.execute(
            "SELECT * FROM teacher_subject_assignments WHERE teacher_id = %s AND subject_id = %s",
            (teacher_id, subject_id)
        )
        if not cursor.fetchone():
            return jsonify({"status": "error", "message": "Unauthorized access to this subject."})

        cursor.execute(
            "SELECT id FROM finalized_attendance WHERE subject_id = %s AND section = %s AND class_date = %s",
            (subject_id, section, filter_date)
        )
        is_finalized = cursor.fetchone() is not None

        query = """
            SELECT
                u.id AS user_id,
                u.name AS student_name,
                s.enrollment_no,
                MAX(att.status) AS status
            FROM
                schedule sch
            JOIN students s ON sch.department = s.department AND sch.year = s.year AND sch.section = s.section
            JOIN users u ON s.user_id = u.id
            LEFT JOIN attendance att ON u.id = att.user_id AND att.subject_id = sch.subject_id AND DATE(att.timestamp) = %s
            WHERE
                sch.subject_id = %s AND sch.section = %s
            GROUP BY
                u.id, u.name, s.enrollment_no
            ORDER BY
                u.name;
        """
        cursor.execute(query, (filter_date, subject_id, section))
        results = cursor.fetchall()

        for row in results:
            if row['status'] is None:
                row['status'] = 'Absent'

        return jsonify({"status": "success", "attendance": results, "is_finalized": is_finalized})
    except Exception as e:
        print(f"Error fetching attendance for teacher: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()

@teacher_bp.route("/api/attendance/finalize", methods=["POST"])
@login_required
@role_required("teacher")
def finalize_attendance():
    teacher_id = session.get("user_id")
    data = request.json
    subject_id = data.get("subject_id")
    section = data.get("section")
    date_str = data.get("date")

    if not all([subject_id, section, date_str]):
        return jsonify({"status": "error", "message": "Missing data to finalize attendance."})

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO finalized_attendance (subject_id, section, class_date, finalized_by_teacher_id) VALUES (%s, %s, %s, %s)",
            (subject_id, section, date_str, teacher_id)
        )
        mysql.connection.commit()
        return jsonify({"status": "success", "message": "Attendance has been finalized."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error finalizing attendance: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()

@teacher_bp.route("/api/update-attendance", methods=["POST"])
@login_required
@role_required("teacher")
def update_attendance():
    teacher_id = session.get("user_id")
    data = request.json
    
    user_id = data.get("user_id")
    subject_id = data.get("subject_id")
    date_str = data.get("date")
    new_status = data.get("status")

    if not all([user_id, subject_id, date_str, new_status]):
        return jsonify({"status": "error", "message": "Missing required data."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        cursor.execute(
            "SELECT * FROM teacher_subject_assignments WHERE teacher_id = %s AND subject_id = %s",
            (teacher_id, subject_id)
        )
        if not cursor.fetchone():
            return jsonify({"status": "error", "message": "Unauthorized action."})

        cursor.execute(
            "SELECT id FROM attendance WHERE user_id = %s AND subject_id = %s AND DATE(timestamp) = %s",
            (user_id, subject_id, date_str)
        )
        existing_record = cursor.fetchone()

        if existing_record:
            cursor.execute(
                "UPDATE attendance SET status = %s WHERE id = %s",
                (new_status, existing_record['id'])
            )
        else:
            timestamp = f"{date_str} 09:00:00"
            cursor.execute(
                "INSERT INTO attendance (user_id, subject_id, status, timestamp) VALUES (%s, %s, %s, %s)",
                (user_id, subject_id, new_status, timestamp)
            )
        
        mysql.connection.commit()
        
        return jsonify({"status": "success", "message": "Attendance updated."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error updating attendance by teacher: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()

# =======================================================
# Teacher Account Management
# =======================================================
@teacher_bp.route("/account/export-schedule")
@login_required
@role_required("teacher")
def export_schedule():
    flash("Schedule export feature is not yet implemented.", "info")
    return redirect(url_for('teacher.teacher_dashboard'))

@teacher_bp.route("/account/delete", methods=["POST"])
@login_required
@role_required("teacher")
def delete_account():
    teacher_user_id = session.get("user_id")
    if not teacher_user_id:
        flash("User session not found. Please log in again.", "danger")
        return redirect(url_for("auth.signin_page"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("DELETE FROM teacher_subject_assignments WHERE teacher_id = %s", (teacher_user_id,))
        cursor.execute("UPDATE notices SET created_by = NULL WHERE created_by = %s", (teacher_user_id,))
        cursor.execute("DELETE FROM users WHERE id = %s", (teacher_user_id,))
        mysql.connection.commit()
        session.clear()
        flash("Your account and all associated data have been permanently deleted.", "success")
        return redirect(url_for("auth.signin_page"))
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error during teacher account deletion: {e}")
        flash("An unexpected error occurred while deleting your account. Please contact an administrator.", "danger")
        return redirect(url_for("teacher.teacher_dashboard"))
    finally:
        if cursor:
            cursor.close()

# ============================================
# NEW: Route to Start an Attendance Session
# ============================================
@teacher_bp.route("/api/attendance/start-session", methods=["POST"])
@login_required
@role_required("teacher")
def start_attendance_session():
    teacher_id = session.get("user_id")
    data = request.json
    subject_id = data.get("subject_id")
    section = data.get("section")
    beacon_uuid = data.get("beacon_uuid")
    session_duration_minutes = 15

    if not all([subject_id, section, beacon_uuid]):
        return jsonify({"status": "error", "message": "Missing required data."}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)

        cursor.execute("SELECT id FROM beacons WHERE beacon_uuid = %s", (beacon_uuid,))
        beacon = cursor.fetchone()
        if not beacon:
            return jsonify({"status": "error", "message": "This beacon is not registered in the system."}), 404
        beacon_id = beacon['id']

        cursor.execute(
            "SELECT id FROM active_attendance_sessions WHERE subject_id = %s AND section = %s AND session_end_time > NOW()",
            (subject_id, section)
        )
        if cursor.fetchone():
            return jsonify({"status": "error", "message": "An attendance session for this class is already active."}), 409

        end_time = datetime.datetime.now() + datetime.timedelta(minutes=session_duration_minutes)
        cursor.execute(
            """
            INSERT INTO active_attendance_sessions (subject_id, section, beacon_id, teacher_id, session_end_time)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (subject_id, section, beacon_id, teacher_id, end_time)
        )
        mysql.connection.commit()

        return jsonify({
            "status": "success",
            "message": f"Attendance session started! It will be active for {session_duration_minutes} minutes.",
            "session_end_time": end_time.isoformat()
        })
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error starting attendance session: {e}")
        return jsonify({"status": "error", "message": "An internal server error occurred."}), 500
    finally:
        if cursor:
            cursor.close()

# =================================================
# Real-time Notifications API for Teachers
# =================================================
@teacher_bp.route('/api/notifications')
@login_required
@role_required("teacher")
def get_notifications():
    user_id = session.get("user_id")
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        # This query works for any user_id, so it's safe for teachers
        cursor.execute("SELECT id, message, link, created_at FROM notifications WHERE user_id = %s AND is_read = 0 ORDER BY created_at DESC", (user_id,))
        notifications = cursor.fetchall()
        for n in notifications:
            n['created_at'] = n['created_at'].strftime('%Y-%m-%d %H:%M:%S')
        return jsonify({'status': 'success', 'notifications': notifications})
    except Exception as e:
        print(f"Error fetching notifications for teacher {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Could not fetch notifications.'}), 500
    finally:
        if cursor: cursor.close()

@teacher_bp.route('/api/notifications/mark-as-read', methods=['POST'])
@login_required
@role_required("teacher")
def mark_notification_as_read():
    user_id = session.get("user_id")
    data = request.json
    notification_id = data.get('notification_id')
    if not notification_id:
        return jsonify({'status': 'error', 'message': 'Notification ID is required.'}), 400
    
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = %s AND user_id = %s", (notification_id, user_id))
        mysql.connection.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error marking notification as read for teacher {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'An internal error occurred.'}), 500
    finally:
        if cursor: cursor.close()