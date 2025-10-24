# app/routes/student.py (Corrected with Full Dashboard Logic)

from flask import (
    Blueprint, render_template, redirect, url_for, session, flash, request, jsonify, Response
)
from MySQLdb.cursors import DictCursor
from MySQLdb import IntegrityError
import datetime
import base64
import numpy as np
import cv2
import random
import os
import shutil
from ics import Calendar, Event

from app.utils.face_recog import recognize_face, train_model
from app.utils.antispoof import perform_antispoofing
from app.routes.auth import send_otp_email

from app.extensions import mysql

student_bp = Blueprint("student", __name__, url_prefix="/student")

# =================================================
# Student Onboarding & Validation
# =================================================
@student_bp.route("/onboarding", methods=["GET", "POST"])
def student_onboarding():
    if 'pending_signup_data' not in session:
        flash("Please sign up first to begin the onboarding process.", "warning")
        return redirect(url_for("auth.signup_page"))
    if 'user_id' in session:
        return redirect(url_for('student.student_dashboard'))
    if request.method == "POST":
        enrollment_no = request.form.get("enrollment_no")
        pending_data = session.get('pending_signup_data', {})
        user_email = pending_data.get('email')
        if not user_email:
            flash("Your session has expired. Please sign up again.", "danger")
            session.pop('pending_signup_data', None)
            return redirect(url_for("auth.signup_page"))
        cursor = None
        try:
            cursor = mysql.connection.cursor(cursorclass=DictCursor)
            cursor.execute("SELECT user_id FROM students WHERE enrollment_no = %s", (enrollment_no,))
            student_to_claim = cursor.fetchone()
            if not student_to_claim:
                flash("This enrollment number does not exist.", "danger")
                return redirect(url_for("student.student_onboarding"))
            if student_to_claim['user_id'] is not None:
                flash("This enrollment number has already been claimed.", "danger")
                return redirect(url_for("student.student_onboarding"))
            otp = random.randint(100000, 999999)
            session['student_otp'] = otp
            session['student_otp_expiry'] = (datetime.datetime.now() + datetime.timedelta(minutes=10)).timestamp()
            session['enrollment_no_to_claim'] = enrollment_no
            send_otp_email(user_email, str(otp))
            flash("An OTP has been sent to your email address.", "info")
            return redirect(url_for("student.validate_student_otp"))
        except Exception as e:
            flash("An internal error occurred. Please try again.", "danger")
        finally:
            if cursor: cursor.close()
    return render_template("student_onboarding.html")

@student_bp.route("/validate", methods=["GET", "POST"])
def validate_student_otp():
    if 'pending_signup_data' not in session or 'enrollment_no_to_claim' not in session:
        flash("Your session is invalid. Please start the signup process again.", "warning")
        return redirect(url_for("auth.signup_page"))

    if request.method == "POST":
        # Added .strip() to remove any accidental whitespace
        user_otp = request.form.get("otp", "").strip()

        # --- Start of Debugging ---
        print("\n" + "="*50)
        print("--- STUDENT OTP VALIDATION ---")
        session_otp = session.get('student_otp')
        print(f"DEBUG: OTP from session: '{session_otp}' (Type: {type(session_otp)})")
        print(f"DEBUG: OTP from form:   '{user_otp}' (Type: {type(user_otp)})")
        
        # Check 1: OTP expiry
        if 'student_otp' not in session or datetime.datetime.now().timestamp() > session.get('student_otp_expiry', 0):
            flash("OTP has expired. Please try again.", "danger")
            print("DEBUG: Validation failed. OTP has expired or is not in session.")
            print("="*50 + "\n")
            return redirect(url_for("student.student_onboarding"))
        
        # Check 2: OTP comparison
        is_match = str(session_otp) == user_otp
        print(f"DEBUG: Are they a match? -> {is_match}")
        print("="*50 + "\n")

        if is_match:
            pending_data = session['pending_signup_data']
            enrollment_no = session['enrollment_no_to_claim']
            cursor = None
            try:
                cursor = mysql.connection.cursor()
                cursor.execute("INSERT INTO users (name, email, password, role, is_verified) VALUES (%s, %s, %s, %s, %s)", (pending_data['name'], pending_data['email'], pending_data['password'], 'student', 1))
                new_user_id = cursor.lastrowid
                cursor.execute("UPDATE students SET user_id = %s WHERE enrollment_no = %s", (new_user_id, enrollment_no))
                mysql.connection.commit()
                
                # Clean up all temporary session keys
                session.clear()
                
                # Log the new user in
                session['user_id'] = new_user_id
                session['role'] = 'student'
                session['user_name'] = pending_data['name']
                session.permanent = True
                
                flash("Validation successful! Welcome to your dashboard.", "success")
                return redirect(url_for("student.student_dashboard"))
            except Exception as e:
                mysql.connection.rollback()
                flash("An error occurred while creating your account.", "danger")
                return redirect(url_for("auth.signup_page"))
            finally:
                if cursor: cursor.close()
        else:
            flash("Invalid OTP. Please try again.", "danger")
            return redirect(url_for("student.validate_student_otp"))

    # This is for the GET request
    return render_template("validation.html", validation_url=url_for("student.validate_student_otp"))


# =================================================
# Student Dashboard (CORRECTED)
# =================================================
@student_bp.route("/dashboard")
def student_dashboard():
    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("auth.signin_page"))

    user_id = session["user_id"]
    today = datetime.date.today()
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT u.name, u.email, s.enrollment_no, s.department, s.year, s.section, s.semester FROM users u LEFT JOIN students s ON u.id = s.user_id WHERE u.id = %s", (user_id,))
        student_data = cursor.fetchone()
        if not student_data or not student_data['enrollment_no']:
            session.clear()
            flash("Your student profile is incomplete or could not be found.", "danger")
            return redirect(url_for("auth.signin_page"))

        # --- UPDATED QUERY TO CHECK FOR FINALIZED AND ACTIVE SESSIONS ---
        day_of_week = today.strftime('%A')
        cursor.execute("""
            SELECT 
                s.name as subject_name, 
                sch.time_slot, 
                sch.subject_id,
                sch.section,
                COALESCE(att.status, 'Pending') as status,
                (fin.id IS NOT NULL) AS is_finalized,
                -- Add a new flag to check if the session is currently active
                (aas.id IS NOT NULL AND aas.session_end_time > NOW()) as is_active
            FROM schedule sch 
            JOIN subjects s ON sch.subject_id = s.id
            LEFT JOIN attendance att ON sch.subject_id = att.subject_id AND att.user_id = %s AND DATE(att.timestamp) = %s
            LEFT JOIN finalized_attendance fin ON sch.subject_id = fin.subject_id AND sch.section = fin.section AND fin.class_date = %s
            -- NEW: Left join the active_attendance_sessions table
            LEFT JOIN active_attendance_sessions aas ON sch.subject_id = aas.subject_id AND sch.section = aas.section AND fin.id IS NULL
            WHERE sch.department = %s AND sch.year = %s AND sch.section = %s AND sch.day_of_week = %s
            GROUP BY sch.id, s.name, sch.time_slot, sch.subject_id, att.status, fin.id, aas.id
            ORDER BY sch.time_slot ASC
        """, (user_id, today, today, student_data['department'], student_data['year'], student_data['section'], day_of_week))
        daily_schedule = cursor.fetchall()

        # --- The rest of the function remains the same ---
        cursor.execute("""
            SELECT s.id as subject_id, s.name as subject_name, COUNT(a.id) as total_classes,
                   SUM(CASE WHEN a.status = 'Present' THEN 1 ELSE 0 END) as classes_attended
            FROM subjects s
            LEFT JOIN attendance a ON s.id = a.subject_id AND a.user_id = %s
            WHERE s.department = %s AND s.year = %s GROUP BY s.id
        """, (user_id, student_data['department'], student_data['year']))
        attendance_records = cursor.fetchall()
        
        attendance_summary = []
        total_classes_all = 0
        classes_attended_all = 0
        ATTENDANCE_GOAL = 75.0

        for record in attendance_records:
            total = record['total_classes'] or 0
            attended = record['classes_attended'] or 0
            total_classes_all += total
            classes_attended_all += attended
            percentage = round((attended / total) * 100, 2) if total > 0 else 0
            
            if percentage < ATTENDANCE_GOAL and total > 5:
                cursor.execute("SELECT id FROM notifications WHERE user_id = %s AND message LIKE %s AND is_read = 0", (user_id, f"%%{record['subject_name']}%%"))
                if not cursor.fetchone():
                    message = f"Your attendance in {record['subject_name']} is low ({percentage}%)."
                    link = url_for('student.subject_attendance_detail', subject_id=record['subject_id'])
                    cursor.execute("INSERT INTO notifications (user_id, message, link) VALUES (%s, %s, %s)", (user_id, message, link))
                    mysql.connection.commit()

            needed_classes = 0
            if total > 0 and percentage < ATTENDANCE_GOAL:
                needed_raw = ((ATTENDANCE_GOAL / 100.0 * total) - attended) / (1 - (ATTENDANCE_GOAL / 100.0))
                needed_classes = int(np.ceil(needed_raw)) if needed_raw > 0 else 0
            
            attendance_summary.append({'subject_id': record['subject_id'], 'subject_name': record['subject_name'], 'total_classes': total, 'classes_attended': attended, 'percentage': percentage, 'needed_classes': needed_classes, 'is_low': percentage < ATTENDANCE_GOAL and total > 0})
        
        overall_percentage = round((classes_attended_all / total_classes_all) * 100, 2) if total_classes_all > 0 else 0

        cursor.execute("SELECT n.id, n.title, n.body as content, n.date_published FROM notices n LEFT JOIN dismissed_notices dn ON n.id = dn.notice_id AND dn.user_id = %s WHERE dn.id IS NULL AND (n.target_department IS NULL OR n.target_department = %s) AND (n.target_year IS NULL OR n.target_year = %s) AND (n.target_section IS NULL OR n.target_section = %s) ORDER BY n.date_published DESC LIMIT 10", (user_id, student_data['department'], student_data['year'], student_data['section']))
        notices = cursor.fetchall()
        cursor.execute("SELECT event_name, event_date FROM calendar_events WHERE event_date >= %s ORDER BY event_date ASC LIMIT 5", (today,))
        academic_calendar = cursor.fetchall()

        dashboard_data = {
            'user': student_data,
            'attendance_summary': attendance_summary,
            'daily_schedule': daily_schedule,
            'today_date': today.strftime('%A, %B %d, %Y'),
            'overall_percentage': overall_percentage,
            'total_classes': total_classes_all,
            'classes_attended': classes_attended_all,
            'notices': notices,
            'academic_calendar': academic_calendar
        }
        
        return render_template("dashboard.html", data=dashboard_data)

    except Exception as e:
        print(f"Error in student dashboard: {e}")
        return "An internal error occurred.", 500
    finally:
        if cursor: cursor.close()
# =================================================
# Detailed Attendance View
# =================================================
@student_bp.route("/attendance/<int:subject_id>")
def subject_attendance_detail(subject_id):
    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("auth.signin_page"))
    user_id = session["user_id"]
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT name, code FROM subjects WHERE id = %s", (subject_id,))
        subject = cursor.fetchone()
        if not subject:
            return redirect(url_for('student.student_dashboard'))
        cursor.execute("SELECT DATE_FORMAT(timestamp, '%%Y-%%m-%%d') as date, status FROM attendance WHERE user_id = %s AND subject_id = %s ORDER BY timestamp DESC", (user_id, subject_id))
        records = cursor.fetchall()
        return render_template("subject_attendance_detail.html", subject=subject, records=records)
    except Exception as e:
        return redirect(url_for('student.student_dashboard'))
    finally:
        if cursor: cursor.close()

# =================================================
# Calendar Export
# =================================================
def get_next_day(start_date, target_weekday):
    days_ahead = target_weekday - start_date.weekday()
    if days_ahead < 0: days_ahead += 7
    return start_date + datetime.timedelta(days=days_ahead)

@student_bp.route("/schedule/export")
def export_schedule():
    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("auth.signin_page"))
    user_id = session["user_id"]
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT department, year, section FROM students WHERE user_id = %s", (user_id,))
        student_info = cursor.fetchone()
        if not student_info:
            return "Student info not found.", 404
        cursor.execute("SELECT s.name as subject_name, sch.time_slot, sch.day_of_week FROM schedule sch JOIN subjects s ON sch.subject_id = s.id WHERE sch.department = %s AND sch.year = %s AND sch.section = %s", (student_info['department'], student_info['year'], student_info['section']))
        schedule_data = cursor.fetchall()
        
        cal = Calendar()
        today = datetime.date.today()
        start_of_week = today - datetime.timedelta(days=today.weekday())
        weekday_map = {'Monday': 0, 'Tuesday': 1, 'Wednesday': 2, 'Thursday': 3, 'Friday': 4, 'Saturday': 5, 'Sunday': 6}

        for item in schedule_data:
            day_of_week_num = weekday_map.get(item['day_of_week'])
            if day_of_week_num is None: continue
            class_date = get_next_day(start_of_week, day_of_week_num)
            start_time_str, end_time_str = item['time_slot'].split('-')
            start_hour, start_minute = map(int, start_time_str.split(':'))
            end_hour, end_minute = map(int, end_time_str.split(':'))
            start_dt = datetime.datetime.combine(class_date, datetime.time(start_hour, start_minute))
            end_dt = datetime.datetime.combine(class_date, datetime.time(end_hour, end_minute))
            event = Event(name=item['subject_name'], begin=start_dt, end=end_dt)
            event.extra.append('RRULE:FREQ=WEEKLY;COUNT=16')
            cal.events.add(event)

        return Response(str(cal), mimetype='text/calendar', headers={'Content-Disposition': 'attachment; filename=class_schedule.ics'})
    except Exception as e:
        flash("Could not generate the schedule file.", "danger")
        return redirect(url_for('student.student_dashboard'))
    finally:
        if cursor: cursor.close()

# =================================================
# Real-time Notifications API
# =================================================
@student_bp.route('/api/notifications')
def get_notifications():
    if "user_id" not in session:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    user_id = session['user_id']
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id, message, link, created_at FROM notifications WHERE user_id = %s AND is_read = 0 ORDER BY created_at DESC", (user_id,))
        notifications = cursor.fetchall()
        for n in notifications:
            n['created_at'] = n['created_at'].strftime('%Y-%m-%d %H:%M:%S')
        return jsonify({'status': 'success', 'notifications': notifications})
    except Exception as e:
        return jsonify({'status': 'error', 'message': 'Could not fetch notifications.'}), 500
    finally:
        if cursor: cursor.close()

@student_bp.route('/api/notifications/mark-as-read', methods=['POST'])
def mark_notification_as_read():
    if "user_id" not in session:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    user_id = session['user_id']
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
        return jsonify({'status': 'error', 'message': 'An internal error occurred.'}), 500
    finally:
        if cursor: cursor.close()

# =================================================
# Attendance Marking & Account Management
# =================================================
@student_bp.route('/dismiss_notice/<int:notice_id>', methods=['POST'])
def dismiss_notice(notice_id):
    if "user_id" not in session or session.get("role") != "student":
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    user_id = session['user_id']
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT IGNORE INTO dismissed_notices (user_id, notice_id) VALUES (%s, %s)", (user_id, notice_id))
        mysql.connection.commit()
        return jsonify({'status': 'success', 'message': 'Notice dismissed.'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'status': 'error', 'message': 'An internal error occurred.'}), 500
    finally:
        if cursor: cursor.close()

@student_bp.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    if 'user_id' not in session or session.get('role') != 'student':
        return jsonify({'status': 'error', 'message': 'You must be logged in as a student.'})
    
    data = request.json
    subject_id = data.get('subject_id')
    beacon_uuid = data.get('beacon_uuid') # NEW: beacon ID is now required
    image_data = data.get('image_data')
    user_id = session.get('user_id')

    if not all([subject_id, user_id, image_data, beacon_uuid]):
        return jsonify({'status': 'error', 'message': 'Missing data in request.'})
    
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)

        # STEP 1: Verify Proximity via Beacon
        # Find the active session for this subject and student's section
        cursor.execute("SELECT section FROM students WHERE user_id = %s", (user_id,))
        student_section_record = cursor.fetchone()
        if not student_section_record:
            return jsonify({'status': 'error', 'message': 'Could not determine your section.'})
        student_section = student_section_record['section']

        cursor.execute(
            """
            SELECT b.beacon_uuid
            FROM active_attendance_sessions aas
            JOIN beacons b ON aas.beacon_id = b.id
            WHERE
                aas.subject_id = %s AND
                aas.section = %s AND
                aas.session_end_time > NOW()
            """, (subject_id, student_section)
        )
        active_session = cursor.fetchone()

        if not active_session:
            return jsonify({'status': 'error', 'message': 'Attendance session is not active for this class.'})
        
        correct_beacon_uuid = active_session['beacon_uuid']
        if beacon_uuid != correct_beacon_uuid:
            return jsonify({'status': 'error', 'message': 'Proximity check failed. You are not in the correct classroom.'})
        
        # STEP 2: Check if already marked
        today = datetime.date.today()
        cursor.execute("SELECT id FROM attendance WHERE user_id = %s AND subject_id = %s AND DATE(timestamp) = %s", (user_id, subject_id, today))
        if cursor.fetchone():
            return jsonify({'status': 'warning', 'message': 'Attendance already marked for this subject today.'})

        # STEP 3: Proximity is verified, now process the face scan
        try:
            encoded_data = image_data.split(',')[1]
            nparr = np.frombuffer(base64.b64decode(encoded_data), np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except Exception:
            return jsonify({'status': 'error', 'message': 'Invalid image data.'})

        cursor.execute("SELECT id FROM students WHERE user_id = %s", (user_id,))
        student_record = cursor.fetchone()
        if not student_record:
            return jsonify({'status': 'error', 'message': 'Student profile not found.'})
        student_id_for_recog = student_record['id']
        
        is_live, spoof_message = perform_antispoofing(frame)
        if not is_live:
            return jsonify({'status': 'error', 'message': f'Liveness Check Failed: {spoof_message}.'})
            
        is_match, recog_message = recognize_face(frame, student_id_for_recog)
        if not is_match:
            return jsonify({'status': 'error', 'message': f'Attendance Failed: {recog_message}.'})
            
        # STEP 4: All checks passed, mark attendance
        cursor.execute("INSERT INTO attendance (user_id, subject_id, status, timestamp) VALUES (%s, %s, %s, %s)", (user_id, subject_id, 'Present', datetime.datetime.now()))
        mysql.connection.commit()
        
        return jsonify({'status': 'success', 'message': 'Attendance marked successfully!'})
        
    except Exception as e:
        print(f"CRITICAL ERROR in mark_attendance: {e}")
        mysql.connection.rollback()
        return jsonify({'status': 'error', 'message': 'An internal server error occurred.'})
    finally:
        if cursor: cursor.close()

@student_bp.route('/delete_account', methods=['POST'])
def delete_account():
    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("auth.signin_page"))
    user_id = session["user_id"]
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM students WHERE user_id = %s", (user_id,))
        student_record = cursor.fetchone()
        if student_record:
            student_record_id = student_record['id']
            face_data_path = os.path.join("app", "static", "face_data", str(student_record_id))
            if os.path.exists(face_data_path):
                shutil.rmtree(face_data_path)
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        mysql.connection.commit()
        train_model()
        session.clear()
        flash("Your account has been permanently deleted.", "success")
        return redirect(url_for("auth.signin_page"))
    except Exception as e:
        mysql.connection.rollback()
        return redirect(url_for("student.student_dashboard"))
    finally:
        if cursor: cursor.close()