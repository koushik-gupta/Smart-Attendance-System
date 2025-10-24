# app/routes/admin.py (Corrected Registration Flow)

from flask import (
    Blueprint, render_template, redirect, url_for, session, flash, request, jsonify, send_file
)

import datetime
import base64
import numpy as np
import cv2
import os
import csv
from io import StringIO, BytesIO
import re
import shutil
from werkzeug.security import generate_password_hash
import pandas as pd
from weasyprint import HTML
from MySQLdb import IntegrityError
from datetime import datetime,timedelta

from app.extensions import mysql
from functools import wraps
from MySQLdb.cursors import DictCursor

from app.utils.face_recog import enroll_face, train_model
from app.utils.antispoof import perform_antispoofing

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# ---------- Decorators ----------
def login_required(f):
    @wraps(f)
    def _wrap(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page", "warning")
            return redirect(url_for("auth.signin_page"))
        return f(*args, **kwargs)
    return _wrap

def role_required(*roles):
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for('auth.signin_page'))
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

# ---------- Audit Logging Utility ----------
def log_audit_action(action, details):
    cursor = None
    try:
        user_id = session.get("user_id")
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT INTO audit_logs (user_id, action, details) VALUES (%s, %s, %s)", (user_id, action, details))
        mysql.connection.commit()
    except Exception as e:
        print(f"!!! Audit Log Failed: {e}")
        mysql.connection.rollback()
    finally:
        if cursor: cursor.close()

# ---------- Helper Functions ----------
def _get_year_from_semester(semester):
    sem = int(semester)
    if sem in [1, 2]: return 1
    if sem in [3, 4]: return 2
    if sem in [5, 6]: return 3
    if sem in [7, 8]: return 4
    return None

# ============================================
# Core Admin Pages
# ============================================
@admin_bp.route("/dashboard")
@role_required("admin")
def admin_dashboard():
    cursor = None
    dashboard_data = {
        'student_count': 0,
        'teacher_count': 0,
        'model_status': 'Untrained' # Default to Untrained
    }
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        # Get total students
        cursor.execute("SELECT COUNT(id) as count FROM users WHERE role = 'student'")
        result = cursor.fetchone()
        dashboard_data['student_count'] = result['count'] if result else 0
        
        # Get total teachers
        cursor.execute("SELECT COUNT(id) as count FROM users WHERE role = 'teacher'")
        result = cursor.fetchone()
        dashboard_data['teacher_count'] = result['count'] if result else 0

        # --- NEW, MORE ACCURATE MODEL STATUS LOGIC ---
        
        # Define correct paths based on your face_recog.py
        model_path = os.path.join("app", "static", "face_data", "trained_model.yml")
        face_data_dir = os.path.join("app", "static", "face_data")

        if not os.path.exists(model_path):
            dashboard_data['model_status'] = "Untrained"
        else:
            # Get the last modification time of the model file
            model_mtime = os.path.getmtime(model_path)
            
            # Find the most recent modification time of any student face data folder
            latest_face_data_mtime = 0
            student_folders = [d for d in os.listdir(face_data_dir) if os.path.isdir(os.path.join(face_data_dir, d))]

            if not student_folders:
                # If there are no student face folders, the model is effectively untrained or not applicable
                dashboard_data['model_status'] = "Untrained"
            else:
                for folder in student_folders:
                    folder_path = os.path.join(face_data_dir, folder)
                    latest_face_data_mtime = max(latest_face_data_mtime, os.path.getmtime(folder_path))

                # If any face data is newer than the model, the model is outdated (Untrained)
                if latest_face_data_mtime > model_mtime:
                    dashboard_data['model_status'] = "Untrained"
                else:
                    dashboard_data['model_status'] = "Trained"

    except Exception as e:
        flash("Could not load dashboard statistics.", "danger")
        print(f"Error fetching admin dashboard data: {e}")
    finally:
        if cursor: cursor.close()
        
    return render_template("admin_dashboard.html", data=dashboard_data)

@admin_bp.route("/departments")
@role_required("admin")
def manage_departments():
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id, name FROM departments ORDER BY name")
        departments = cursor.fetchall()
        return render_template("manage_departments.html", departments=departments)
    finally:
        if cursor: cursor.close()

# In app/routes/admin.py, add this new function

@admin_bp.route("/departments/add", methods=["POST"])
@role_required("admin")
def add_department():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Department name cannot be empty.", "warning")
        return redirect(url_for("admin.manage_departments"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT INTO departments (name) VALUES (%s)", (name,))
        mysql.connection.commit()
        log_audit_action("ADD_DEPARTMENT", f"Added new department: {name}")
        flash(f"Department '{name}' added successfully.", "success")
    except IntegrityError:
        mysql.connection.rollback()
        flash(f"Department '{name}' already exists.", "danger")
    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred while adding the department.", "danger")
        print(f"Error adding department: {e}")
    finally:
        if cursor: cursor.close()
    
    return redirect(url_for("admin.manage_departments"))

# In app/routes/admin.py, add this new function

@admin_bp.route("/departments/delete/<int:dept_id>", methods=["POST"])
@role_required("admin")
def delete_department(dept_id):
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        # This will fail if any users or subjects are still assigned to this department,
        # which is a good safety measure.
        cursor.execute("DELETE FROM departments WHERE id = %s", (dept_id,))
        mysql.connection.commit()
        log_audit_action("DELETE_DEPARTMENT", f"Deleted department with ID: {dept_id}")
        flash("Department deleted successfully.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash("Could not delete department. Make sure no users or subjects are currently assigned to it.", "danger")
        print(f"Error deleting department: {e}")
    finally:
        if cursor: cursor.close()
    
    return redirect(url_for("admin.manage_departments"))

# In app/routes/admin.py, add this new function

@admin_bp.route("/departments/update/<int:dept_id>", methods=["POST"])
@role_required("admin")
def update_department(dept_id):
    new_name = request.form.get("name", "").strip()
    if not new_name:
        return jsonify({"status": "error", "message": "Department name cannot be empty."})

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("UPDATE departments SET name = %s WHERE id = %s", (new_name, dept_id))
        mysql.connection.commit()
        log_audit_action("UPDATE_DEPARTMENT", f"Updated department ID {dept_id} to: {new_name}")
        return jsonify({"status": "success", "message": "Department updated successfully."})
    except IntegrityError:
        mysql.connection.rollback()
        return jsonify({"status": "error", "message": "A department with this name already exists."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error updating department: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor: cursor.close()

@admin_bp.route("/users")
@role_required("admin")
def manage_users():
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT u.id, u.name, u.email, u.role, d.name as department_name, u.is_verified FROM users u LEFT JOIN departments d ON u.department_id = d.id ORDER BY u.role, u.name")
        users = cursor.fetchall()
        cursor.execute("SELECT id, name FROM departments ORDER BY name")
        departments = cursor.fetchall()
        return render_template("manage_users.html", users=users, departments=departments)
    finally:
        if cursor: cursor.close()

@admin_bp.route("/assignments")
@role_required("admin")
def manage_assignments():
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id, name, email FROM users WHERE role = 'teacher' ORDER BY name")
        teachers = cursor.fetchall()
        return render_template("manage_assignments.html", teachers=teachers)
    finally:
        if cursor: cursor.close()

@admin_bp.route("/logs")
@role_required("admin")
def view_audit_logs():
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("""
            SELECT al.action, al.details, al.timestamp, u.name as user_name, u.email as user_email
            FROM audit_logs al LEFT JOIN users u ON al.user_id = u.id
            ORDER BY al.timestamp DESC LIMIT 200
        """)
        logs = cursor.fetchall()
        return render_template("audit_log.html", logs=logs)
    finally:
        if cursor: cursor.close()

# ============================================
# User & Student Creation
# ============================================

# CORRECTED: This function now correctly saves to the pending_teachers table
@admin_bp.route("/users/preregister-teacher", methods=["POST"])
@role_required("admin")
def preregister_teacher():
    name = request.form.get("name")
    email = request.form.get("email")
    department_id = request.form.get("department_id")

    if not all([name, email, department_id]):
        flash("All fields are required to pre-register a teacher.", "warning")
        return redirect(url_for("admin.manage_users"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        # Changed from 'users' to 'pending_teachers' and removed password
        cursor.execute(
            "INSERT INTO pending_teachers (name, email, department_id) VALUES (%s, %s, %s)",
            (name, email, department_id)
        )
        mysql.connection.commit()
        log_audit_action("PREREGISTER_TEACHER", f"Pre-registered teacher: {name} ({email})")
        flash(f"Teacher '{name}' has been pre-registered. They must now complete the signup process.", "success")
    except IntegrityError:
        mysql.connection.rollback()
        flash("A teacher with this email has already been pre-registered.", "danger")
    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred while pre-registering the teacher.", "danger")
        print(f"Error during teacher pre-registration: {e}")
    finally:
        if cursor: cursor.close()
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/add-student-record", methods=["POST"])
@role_required("admin")
def add_student_record():
    enrollment_no = request.form.get("enrollment_no")
    department = request.form.get("department")
    year = request.form.get("year")
    section = request.form.get("section")
    semester = request.form.get("semester")

    if not all([enrollment_no, department, year, section, semester]):
        flash("All fields are required to add a student record.", "warning")
        return redirect(url_for("admin.manage_users"))

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM students WHERE enrollment_no = %s", (enrollment_no,))
        if cursor.fetchone():
            flash("This enrollment number already exists.", "danger")
            return redirect(url_for("admin.manage_users"))

        cursor.execute(
            "INSERT INTO students (enrollment_no, department, year, section, semester, user_id) VALUES (%s, %s, %s, %s, %s, NULL)",
            (enrollment_no, department, year, section, semester)
        )
        mysql.connection.commit()
        log_audit_action("ADD_STUDENT_RECORD", f"Added student record for enrollment: {enrollment_no}")
        flash("Student record created successfully. The student can now sign up and claim this enrollment number.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash("An internal error occurred while adding the student record.", "danger")
    finally:
        if cursor: cursor.close()
    return redirect(url_for("admin.manage_users"))


# ============================================
# Bulk Operations
# ============================================
@admin_bp.route("/users/bulk-upload", methods=["POST"])
@role_required("admin")
def bulk_upload_students():
    if 'student_csv' not in request.files:
        flash("No file part in the request.", "danger")
        return redirect(url_for("admin.manage_users"))

    file = request.files['student_csv']
    if not file or not file.filename.endswith('.csv'):
        flash("Please upload a valid CSV file.", "warning")
        return redirect(url_for("admin.manage_users"))

    try:
        df = pd.read_csv(file)
        required_cols = ['enrollment_no', 'department', 'year', 'section', 'semester']
        if not all(col in df.columns for col in required_cols):
            flash(f"CSV file is missing required columns. Please include: {', '.join(required_cols)}", "danger")
            return redirect(url_for("admin.manage_users"))

        cursor = mysql.connection.cursor(DictCursor)
        success_count = 0
        error_list = []

        for index, row in df.iterrows():
            enrollment_no = str(row['enrollment_no'])
            try:
                cursor.execute(
                    "INSERT INTO students (enrollment_no, department, year, section, semester, user_id) VALUES (%s, %s, %s, %s, %s, NULL)",
                    (enrollment_no, row['department'], row['year'], row['section'], row['semester'])
                )
                success_count += 1
            except IntegrityError:
                error_list.append(f"Row {index+2}: Enrollment No '{enrollment_no}' already exists.")
            except Exception as e:
                error_list.append(f"Row {index+2}: Database error for '{enrollment_no}' - {e}")

        mysql.connection.commit()
        
        if success_count > 0:
            flash(f"Successfully uploaded {success_count} new student records.", "success")
            log_audit_action("BULK_UPLOAD_STUDENTS", f"Added {success_count} student records via CSV.")
        
        if error_list:
            flash(f"Encountered {len(error_list)} errors during upload:", "danger")
            for error in error_list:
                flash(error, 'danger')
    except Exception as e:
        flash("A critical error occurred during the bulk upload process.", "danger")
    finally:
        if 'cursor' in locals() and cursor: cursor.close()
    
    return redirect(url_for("admin.manage_users"))

@admin_bp.route("/users/bulk-delete", methods=["POST"])
@role_required("admin")
def bulk_delete_users():
    user_ids_to_delete = request.form.getlist('user_ids[]')
    if not user_ids_to_delete:
        flash("No users selected for deletion.", "warning")
        return redirect(url_for("admin.manage_users"))

    current_user_id_str = str(session.get("user_id"))
    if current_user_id_str in user_ids_to_delete:
        user_ids_to_delete.remove(current_user_id_str)
        flash("You cannot delete your own account. It has been removed from the selection.", "warning")

    if not user_ids_to_delete:
        return redirect(url_for("admin.manage_users"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        placeholders = ', '.join(['%s'] * len(user_ids_to_delete))
        query = f"DELETE FROM users WHERE id IN ({placeholders})"
        cursor.execute(query, tuple(user_ids_to_delete))
        mysql.connection.commit()
        deleted_count = cursor.rowcount
        log_audit_action("BULK_DELETE_USERS", f"Deleted {deleted_count} users with IDs: {', '.join(user_ids_to_delete)}")
        flash(f"Successfully deleted {deleted_count} users.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred during bulk deletion.", "danger")
    finally:
        if cursor: cursor.close()

    return redirect(url_for("admin.manage_users"))

@admin_bp.route("/users/delete/<int:user_id>", methods=["POST"])
@role_required("admin")
def delete_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin.manage_users"))

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        cursor.execute("SELECT id FROM students WHERE user_id = %s", (user_id,))
        student_record = cursor.fetchone()
        
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        
        if student_record:
            student_id = student_record['id']
            face_data_path = os.path.join("app", "static", "face_data", str(student_id))
            if os.path.exists(face_data_path):
                shutil.rmtree(face_data_path)
                print(f"Deleted face data directory: {face_data_path}")

        mysql.connection.commit()
        log_audit_action("DELETE_USER", f"Deleted user with ID: {user_id}")
        flash("User and all associated data deleted successfully.", "success")
        
        if student_record:
            train_model()

    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred during user deletion.", "danger")
        print(f"Error deleting user {user_id}: {e}")
    finally:
        if cursor: 
            cursor.close()
            
    return redirect(url_for("admin.manage_users"))

# ============================================
# Teacher & Subject Assignment Actions
# ============================================
@admin_bp.route("/api/teacher-subjects/<int:teacher_id>")
@role_required("admin")
def get_teacher_subjects(teacher_id):
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT s.id, s.name, s.code, CASE WHEN tsa.teacher_id IS NOT NULL THEN 1 ELSE 0 END as is_assigned FROM subjects s LEFT JOIN teacher_subject_assignments tsa ON s.id = tsa.subject_id AND tsa.teacher_id = %s ORDER BY s.code", (teacher_id,))
        subjects = cursor.fetchall()
        return jsonify({"status": "success", "subjects": subjects})
    except Exception as e:
        return jsonify({"status": "error", "message": "Could not fetch subject data."})
    finally:
        if cursor: cursor.close()

@admin_bp.route("/api/update-assignments", methods=["POST"])
@role_required("admin")
def update_assignments():
    data = request.json
    teacher_id = data.get("teacher_id")
    subject_ids = data.get("subject_ids", [])

    if not teacher_id:
        return jsonify({"status": "error", "message": "Teacher ID is required."})

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("DELETE FROM teacher_subject_assignments WHERE teacher_id = %s", (teacher_id,))
        
        if subject_ids:
            assignments = [(teacher_id, int(sub_id)) for sub_id in subject_ids]
            cursor.executemany("INSERT INTO teacher_subject_assignments (teacher_id, subject_id) VALUES (%s, %s)", assignments)
        
        mysql.connection.commit()
        log_audit_action("UPDATE_ASSIGNMENTS", f"Updated subject assignments for teacher ID: {teacher_id}")
        return jsonify({"status": "success", "message": "Assignments updated successfully!"})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor: cursor.close()

# ============================================
# Original Student Management & Face Enrollment Routes
# ============================================
# *** FIXED: Renamed from "add_student" to "add_student_api" and updated URL ***
@admin_bp.route("/api/add_student", methods=["POST"])
@role_required("admin")
def add_student_api():
    # (This is a legacy route, new workflow is via /users/add)
    data = request.json
    enrollment_no = data.get("enrollment_no")
    department = data.get("department")
    year = data.get("year")
    section = data.get("section")
    semester = data.get("semester")

    if not all([enrollment_no, department, year, section, semester]):
        return jsonify({"status": "error", "message": "All fields are required."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM students WHERE enrollment_no = %s", (enrollment_no,))
        if cursor.fetchone():
            return jsonify({"status": "error", "message": "This enrollment number already exists."})

        cursor.execute("INSERT INTO students (enrollment_no, department, year, section, semester, user_id) VALUES (%s, %s, %s, %s, %s, NULL)", (enrollment_no, department, year, section, semester))
        mysql.connection.commit()
        return jsonify({"status": "success", "message": "Student record created. You can now enroll their face."})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor: cursor.close()

@admin_bp.route("/check_enrollment_status")
@role_required("admin")
def check_enrollment_status():
    enrollment_no = request.args.get("enrollment_no")
    if not enrollment_no:
        return jsonify({"status": "error", "message": "Enrollment number is required."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM students WHERE enrollment_no = %s", (enrollment_no,))
        student = cursor.fetchone()
        if not student:
            return jsonify({"status": "error", "message": f"No student record found for {enrollment_no}."})

        student_record_id = student['id']
        face_data_path = os.path.join("app", "static", "face_data", str(student_record_id))
        
        is_enrolled = os.path.exists(face_data_path) and len(os.listdir(face_data_path)) >= 5
        
        return jsonify({"status": "success", "is_enrolled": is_enrolled})
    except Exception as e:
        print(f"Error checking enrollment status: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()


@admin_bp.route("/enroll_face", methods=["POST"])
@role_required("admin")
def enroll_face_route():
    data = request.json
    enrollment_no = data.get("student_id")
    image_data = data.get("image_data")
    image_count = data.get("image_count")
    total_images = data.get("total_images")

    if not all([enrollment_no, image_data, image_count, total_images]):
        return jsonify({"status": "error", "message": "Missing required enrollment data."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM students WHERE enrollment_no = %s", (enrollment_no,))
        student = cursor.fetchone()

        if not student:
            return jsonify({"status": "error", "message": f"No student record found for {enrollment_no}. Please add the student first."})

        student_record_id = student['id']

        try:
            encoded_data = image_data.split(',')[1]
            decoded_data = base64.b64decode(encoded_data)
            
            if not decoded_data:
                return jsonify({"status": "error", "message": "Received empty image data."})
                
            nparr = np.frombuffer(decoded_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            if frame is None:
                return jsonify({"status": "error", "message": "Could not decode image."})
        except Exception as img_err:
            print(f"Error decoding image: {img_err}")
            return jsonify({"status": "error", "message": "Invalid image format."})

        success, message = enroll_face(frame, student_record_id, image_count)
        
        if success:
            if int(image_count) == int(total_images):
                return jsonify({
                    "status": "complete",
                    "message": f"All {total_images} images for {enrollment_no} enrolled successfully!"
                })
            
            return jsonify({
                "status": "success",
                "message": f"Image {image_count}/{total_images} for {enrollment_no} captured."
            })
        else:
            return jsonify({"status": "error", "message": message})

    except Exception as e:
        print(f"Error enrolling face: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()

@admin_bp.route("/filter_students")
@role_required("admin")
def filter_students():
    department = request.args.get('department')
    year = request.args.get('year')
    section = request.args.get('section')

    base_query = """
        SELECT s.id, s.enrollment_no, s.department, s.year, s.section, u.name
        FROM students s
        LEFT JOIN users u ON s.user_id = u.id
    """
    conditions = []
    params = []

    if department:
        conditions.append("s.department = %s")
        params.append(department)
    if year:
        conditions.append("s.year = %s")
        params.append(year)
    if section:
        conditions.append("s.section = %s")
        params.append(section)

    if conditions:
        base_query += " WHERE " + " AND ".join(conditions)
    
    base_query += " ORDER BY s.enrollment_no"

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute(base_query, tuple(params))
        students = cursor.fetchall()
        
        for student in students:
            face_data_path = os.path.join("app", "static", "face_data", str(student['id']))
            if os.path.exists(face_data_path) and len(os.listdir(face_data_path)) >= 5:
                student['status'] = "Enrolled"
            else:
                student['status'] = "Not Enrolled"

        return jsonify({"status": "success", "students": students})
    except Exception as e:
        print(f"Error filtering students: {e}")
        return jsonify({"status": "error", "message": "An error occurred while fetching student data."})
    finally:
        if cursor:
            cursor.close()

@admin_bp.route("/delete_student/<int:student_id>", methods=["POST"])
@role_required("admin")
def delete_student(student_id):
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        cursor.execute("SELECT user_id FROM students WHERE id = %s", (student_id,))
        result = cursor.fetchone()
        user_id_to_delete = result['user_id'] if result else None

        cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
        
        if user_id_to_delete:
            cursor.execute("DELETE FROM attendance WHERE user_id = %s", (user_id_to_delete,))
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id_to_delete,))

        face_data_path = os.path.join("app", "static", "face_data", str(student_id))
        if os.path.exists(face_data_path):
            shutil.rmtree(face_data_path)

        mysql.connection.commit()
        
        train_model()
        
        log_audit_action("DELETE_STUDENT_RECORD", f"Deleted student record and face data for student_id: {student_id}")
        return jsonify({"status": "success", "message": "Student and all associated data deleted successfully."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error deleting student: {e}")
        return jsonify({"status": "error", "message": "An error occurred during deletion."})
    finally:
        if cursor:
            cursor.close()


# ============================================
# Subject, Notices, & Schedule Management
# ============================================

@admin_bp.route("/add_notice", methods=["POST"])
@role_required("admin")
def add_notice():
    title = request.form.get("title")
    content = request.form.get("content")
    created_by = session.get("user_id")

    if not all([title, content]):
        flash("Title and content are required.", "warning")
        return redirect(url_for("admin.admin_dashboard"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("""
            INSERT INTO notices (title, body, created_by, date_published)
            VALUES (%s, %s, %s, %s)
        """, (title, content, created_by, datetime.datetime.now()))
        mysql.connection.commit()
        log_audit_action("ADD_NOTICE", f"Published notice with title: {title}")
        flash("Notice published successfully!", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred while publishing the notice.", "danger")
        print(f"Error creating notice: {e}")
    finally:
        if cursor:
            cursor.close()
    
    return redirect(url_for("admin.admin_dashboard"))

@admin_bp.route("/dismiss_notice/<int:notice_id>", methods=["POST"])
@role_required("admin")
def dismiss_notice(notice_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT IGNORE INTO dismissed_notices (user_id, notice_id) VALUES (%s, %s)",
            (user_id, notice_id)
        )
        mysql.connection.commit()
        return jsonify({"status": "success", "message": "Notice dismissed."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error dismissing notice: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."}), 500
    finally:
        if cursor:
            cursor.close()


@admin_bp.route("/add-subject", methods=["POST"])
@role_required("admin")
def add_subject():
    data = request.json
    subject_name = data.get("subject_name")
    code = data.get("code", "").upper()

    if not all([subject_name, code]):
        return jsonify({"status": "error", "message": "Both subject name and code are required."})

    match = re.match(r'^([A-Z]{2,3})(\d)(\d{2})$', code)
    if not match:
        return jsonify({"status": "error", "message": "Invalid code format. Use format like 'IT501'."})

    department_name = match.group(1)
    semester = int(match.group(2))
    year = _get_year_from_semester(semester)

    if not year:
        return jsonify({"status": "error", "message": "Invalid semester in code (must be 1-8)."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM subjects WHERE code = %s", (code,))
        if cursor.fetchone():
            return jsonify({"status": "error", "message": f"Subject with code '{code}' already exists."})

        # Get department_id from departments table
        cursor.execute("SELECT id FROM departments WHERE name = %s", (department_name,))
        department_result = cursor.fetchone()
        if not department_result:
            return jsonify({"status": "error", "message": f"Department '{department_name}' not found. Please add it first."})
        department_id = department_result['id']

        cursor.execute("""
            INSERT INTO subjects (name, code, department, year, semester, department_id)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (subject_name, code, department_name, year, semester, department_id))

        new_subject_id = cursor.lastrowid
        mysql.connection.commit()
        
        log_audit_action("ADD_SUBJECT", f"Added subject: {subject_name} ({code})")
        return jsonify({
            "status": "success", "message": "Subject added successfully!",
            "subject": { "id": new_subject_id, "name": subject_name, "code": code, "department": department_name, "year": year, "semester": semester }
        })
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error adding subject: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()


@admin_bp.route("/update-subject/<int:subject_id>", methods=["POST"])
@role_required("admin")
def update_subject(subject_id):
    data = request.json
    subject_name = data.get("subject_name")
    code = data.get("code", "").upper()

    if not all([subject_name, code]):
        return jsonify({"status": "error", "message": "Both subject name and code are required."})

    match = re.match(r'^([A-Z]{2,3})(\d)(\d{2})$', code)
    if not match:
        return jsonify({"status": "error", "message": "Invalid code format. Use format like 'IT501'."})

    department_name = match.group(1)
    semester = int(match.group(2))
    year = _get_year_from_semester(semester)

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id FROM subjects WHERE code = %s AND id != %s", (code, subject_id))
        if cursor.fetchone():
            return jsonify({"status": "error", "message": f"Another subject with code '{code}' already exists."})

        # Get department_id
        cursor.execute("SELECT id FROM departments WHERE name = %s", (department_name,))
        department_result = cursor.fetchone()
        if not department_result:
            return jsonify({"status": "error", "message": f"Department '{department_name}' not found."})
        department_id = department_result['id']

        cursor.execute("""
            UPDATE subjects
            SET name = %s, code = %s, department = %s, year = %s, semester = %s, department_id = %s
            WHERE id = %s
        """, (subject_name, code, department_name, year, semester, department_id, subject_id))
        mysql.connection.commit()
        
        log_audit_action("UPDATE_SUBJECT", f"Updated subject ID {subject_id} to: {subject_name} ({code})")
        return jsonify({
            "status": "success", "message": "Subject updated successfully!",
            "subject": { "id": subject_id, "name": subject_name, "code": code, "department": department_name, "year": year, "semester": semester }
        })
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error updating subject: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred."})
    finally:
        if cursor:
            cursor.close()


@admin_bp.route("/delete-subject/<int:subject_id>", methods=["POST"])
@role_required("admin")
def delete_subject(subject_id):
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("DELETE FROM subjects WHERE id = %s", (subject_id,))
        mysql.connection.commit()
        log_audit_action("DELETE_SUBJECT", f"Deleted subject with ID: {subject_id}")
        return jsonify({"status": "success", "message": "Subject deleted successfully."})
    except Exception as e:
        mysql.connection.rollback()
        print(f"Error deleting subject: {e}")
        return jsonify({"status": "error", "message": "An error occurred. The subject might be in use."})
    finally:
        if cursor:
            cursor.close()

@admin_bp.route("/train_model", methods=["POST"])
@role_required("admin")
def train_model_route():
    try:
        if train_model():
            log_audit_action("TRAIN_MODEL", "Face recognition model was retrained.")
            return jsonify({"status": "success", "message": "Model trained successfully!"})
        else:
            return jsonify({"status": "error", "message": "Model training failed. Check if face data exists."})
    except Exception as e:
        print(f"Error training model: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred during training."})


@admin_bp.route("/filter_attendance")
@role_required("admin")
def filter_attendance():
    department = request.args.get('department')
    year = request.args.get('year')
    section = request.args.get('section')
    date_str = request.args.get('date')

    if not all([department, year, section, date_str]):
        return jsonify({"status": "error", "message": "All filter fields are required."})

    try:
        filter_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
        day_of_week = filter_date.strftime('%A')
    except ValueError:
        return jsonify({"status": "error", "message": "Invalid date format. Please use YYYY-MM-DD."})

    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        
        query = """
            SELECT
                s.enrollment_no, u.name AS student_name, sub.name AS subject_name,
                a.status, sc.time_slot
            FROM students AS s
            JOIN users AS u ON s.user_id = u.id
            JOIN schedule AS sc ON s.department = sc.department AND s.year = sc.year AND s.section = sc.section
            JOIN subjects AS sub ON sc.subject_id = sub.id
            LEFT JOIN attendance AS a ON s.user_id = a.user_id AND sc.subject_id = a.subject_id AND DATE(a.timestamp) = %s
            WHERE s.department = %s AND s.year = %s AND s.section = %s AND sc.day_of_week = %s
            ORDER BY sc.time_slot, u.name;
        """
        
        cursor.execute(query, (filter_date, department, year, section, day_of_week))
        results = cursor.fetchall()

        processed_results = []
        for row in results:
            if row['status'] is None:
                row['status'] = 'Absent'
            processed_results.append(row)

        return jsonify({"status": "success", "attendance": processed_results})

    except Exception as e:
        print(f"Error filtering attendance: {e}")
        return jsonify({"status": "error", "message": "An internal error occurred while fetching attendance data."})
    finally:
        if cursor:
            cursor.close()


@admin_bp.route("/upload-routine", methods=["POST"])
@role_required("admin")
def upload_routine():
    if 'routine_file' not in request.files:
        flash("No file part in the request.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    routine_file = request.files['routine_file']
    department = request.form.get('department')
    year = request.form.get('year')
    section = request.form.get('section')

    if not all([department, year, section, routine_file.filename]):
        flash("All batch details and a file are required.", "warning")
        return redirect(url_for("admin.admin_dashboard"))

    if not routine_file.filename.endswith('.csv'):
        flash("Invalid file type. Please upload a CSV file.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    cursor = None
    try:
        stream = StringIO(routine_file.stream.read().decode("utf-8-sig"))
        csv_reader = csv.DictReader(stream)

        proposed_rows = list(csv_reader)
        if not proposed_rows:
            flash("CSV file is empty or invalid.", "warning")
            return redirect(url_for("admin.admin_dashboard"))

        subject_codes_in_csv = {row['code'].upper() for row in proposed_rows}

        cursor = mysql.connection.cursor(DictCursor)

        query_placeholder = ', '.join(['%s'] * len(subject_codes_in_csv))
        cursor.execute(f"""
            SELECT id, code FROM subjects
            WHERE code IN ({query_placeholder})
            AND department = %s AND year = %s
        """, (*tuple(subject_codes_in_csv), department, year))

        valid_subjects = {subject['code']: subject['id'] for subject in cursor.fetchall()}

        missing_codes = subject_codes_in_csv - set(valid_subjects.keys())
        if missing_codes:
            flash(f"The following subject codes were not found for the selected batch: {', '.join(missing_codes)}. Please add them first.", "danger")
            return redirect(url_for("admin.admin_dashboard"))

        cursor.execute("DELETE FROM schedule WHERE department = %s AND year = %s AND section = %s", (department, year, section))

        insert_data = [
            (
                valid_subjects[row['code'].upper()], row['time_slot'], row['day_of_week'],
                department, int(year), section
            )
            for row in proposed_rows
        ]

        cursor.executemany(
            "INSERT INTO schedule (subject_id, time_slot, day_of_week, department, year, section) VALUES (%s, %s, %s, %s, %s, %s)",
            insert_data
        )

        mysql.connection.commit()
        
        log_audit_action("UPLOAD_ROUTINE", f"Uploaded new schedule for Dept: {department}, Year: {year}, Sec: {section}")
        flash("Routine has been successfully updated!", "success")
        return redirect(url_for("admin.admin_dashboard"))

    except KeyError as e:
        mysql.connection.rollback()
        flash(f"CSV format error. Make sure the header is exactly 'code,time_slot,day_of_week'. Missing column: {e}", "danger")
        print(f"Error uploading routine due to KeyError: {e}")
        return redirect(url_for("admin.admin_dashboard"))
    except Exception as e:
        mysql.connection.rollback()
        flash(f"An error occurred during routine upload: {e}", "danger")
        print(f"Error uploading routine: {e}")
        return redirect(url_for("admin.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()

# ============================================
# NEW: Reporting & Analytics
# ============================================

def _build_report_query_and_params(filters):
    """Helper function to dynamically build the SQL query for reports."""
    query = """
    SELECT
        u.name as student_name,
        s.enrollment_no,
        s.department as department_name,  -- CORRECTED: Get department from the students table
        sub.name as subject_name,
        a.status,
        DATE_FORMAT(a.timestamp, '%%Y-%%m-%%d') as attendance_date,
        DATE_FORMAT(a.timestamp, '%%h:%%i %%p') as attendance_time
    FROM attendance a
    JOIN users u ON a.user_id = u.id
    JOIN subjects sub ON a.subject_id = sub.id
    JOIN students s ON u.id = s.user_id  -- Join with students to get enrollment and department
    -- The incorrect JOIN to the 'departments' table has been removed.
    WHERE u.role = 'student'
    """
    params = []

    if filters.get("start_date"):
        query += " AND a.timestamp >= %s"
        params.append(filters["start_date"])
    
    if filters.get("end_date"):
        # Add 1 day to end_date to include the entire day
        end_date_inclusive = datetime.strptime(filters["end_date"], '%Y-%m-%d').date() + timedelta(days=1)
        query += " AND a.timestamp < %s"
        params.append(end_date_inclusive)
        
    if filters.get("department_id"):
        query += " AND u.department_id = %s"
        params.append(filters["department_id"])
        
    if filters.get("subject_id"):
        query += " AND a.subject_id = %s"
        params.append(filters["subject_id"])
        
    if filters.get("student_name"):
        query += " AND u.name LIKE %s"
        params.append(f"%{filters['student_name']}%")

    query += " ORDER BY a.timestamp DESC"
    return query, tuple(params)

@admin_bp.route("/reports")
@role_required("admin")
def reports_page():
    """Renders the main reports page."""
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT id, name FROM departments ORDER BY name")
        departments = cursor.fetchall()
        cursor.execute("SELECT id, name, code FROM subjects ORDER BY name")
        subjects = cursor.fetchall()
        return render_template("reports.html", departments=departments, subjects=subjects)
    except Exception as e:
        flash("Could not load data for the reports page.", "danger")
        print(f"Error loading reports page: {e}")
        return redirect(url_for("admin.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()

@admin_bp.route("/api/attendance-report")
@role_required("admin")
def get_attendance_report():
    """API endpoint to fetch filtered attendance data for the report table."""
    try:
        filters = {
            "start_date": request.args.get("start_date"),
            "end_date": request.args.get("end_date"),
            "department_id": request.args.get("department_id"),
            "subject_id": request.args.get("subject_id"),
            "student_name": request.args.get("student_name")
        }
        query, params = _build_report_query_and_params(filters)
        
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute(query, params)
        report_data = cursor.fetchall()
        
        return jsonify({"status": "success", "data": report_data})
    except Exception as e:
        print(f"Error in attendance report API: {e}")
        return jsonify({"status": "error", "message": "An error occurred while generating the report."})
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()

@admin_bp.route("/reports/export/<export_type>")
@role_required("admin")
def export_report(export_type):
    """Handles exporting the report to either CSV or PDF."""
    filters = {
        "start_date": request.args.get("start_date"),
        "end_date": request.args.get("end_date"),
        "department_id": request.args.get("department_id"),
        "subject_id": request.args.get("subject_id"),
        "student_name": request.args.get("student_name")
    }
    query, params = _build_report_query_and_params(filters)
    
    cursor = mysql.connection.cursor(DictCursor)
    cursor.execute(query, params)
    report_data = cursor.fetchall()
    cursor.close()

    df = pd.DataFrame(report_data)
    # Improve column names for export
    df.rename(columns={
        'student_name': 'Student Name', 'enrollment_no': 'Enrollment No',
        'department_name': 'Department', 'subject_name': 'Subject',
        'status': 'Status', 'attendance_date': 'Date', 'attendance_time': 'Time'
    }, inplace=True)

    log_audit_action(f"EXPORT_REPORT_{export_type.upper()}", f"Exported report with filters: {filters}")

    if export_type == "csv":
        output = StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        return send_file(
            BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name='attendance_report.csv'
        )
    
    elif export_type == "pdf":
        generation_time = datetime.now()
        rendered_html = render_template("report_pdf_template.html", data=df.to_dict(orient='records'), filters=filters, generated_at=generation_time)
        pdf = HTML(string=rendered_html).write_pdf()
        return send_file(
            BytesIO(pdf),
            mimetype='application/pdf',
            as_attachment=True,
            download_name='attendance_report.pdf'
        )
        
    return "Invalid export type", 400

# ============================================
# NEW: BEACON MANAGEMENT ROUTES
# ============================================

@admin_bp.route("/beacons")
@role_required("admin")
def manage_beacons():
    """Renders the page for managing Bluetooth beacons."""
    cursor = None
    try:
        cursor = mysql.connection.cursor(DictCursor)
        cursor.execute("SELECT * FROM beacons ORDER BY classroom_name")
        beacons = cursor.fetchall()
        return render_template("manage_beacons.html", beacons=beacons)
    except Exception as e:
        flash("Could not load beacon management page.", "danger")
        print(f"Error fetching beacons: {e}")
        return redirect(url_for("admin.admin_dashboard"))
    finally:
        if cursor: cursor.close()

@admin_bp.route("/beacons/add", methods=["POST"])
@role_required("admin")
def add_beacon():
    """Handles the form submission for adding a new beacon."""
    beacon_uuid = request.form.get("beacon_uuid", "").strip()
    classroom_name = request.form.get("classroom_name", "").strip()
    description = request.form.get("location_description", "").strip()
    admin_id = session.get("user_id")

    if not beacon_uuid or not classroom_name:
        flash("Beacon UUID and Classroom Name are required.", "warning")
        return redirect(url_for("admin.manage_beacons"))

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO beacons (beacon_uuid, classroom_name, location_description, registered_by_admin_id) VALUES (%s, %s, %s, %s)",
            (beacon_uuid, classroom_name, description, admin_id)
        )
        mysql.connection.commit()
        log_audit_action("ADD_BEACON", f"Registered new beacon '{beacon_uuid}' for location '{classroom_name}'")
        flash("Beacon successfully registered.", "success")
    except IntegrityError:
        mysql.connection.rollback()
        flash("A beacon with this UUID or for this classroom already exists.", "danger")
    except Exception as e:
        mysql.connection.rollback()
        flash("An error occurred while registering the beacon.", "danger")
        print(f"Error adding beacon: {e}")
    finally:
        if cursor: cursor.close()

    return redirect(url_for("admin.manage_beacons"))

@admin_bp.route("/beacons/delete/<int:beacon_id>", methods=["POST"])
@role_required("admin")
def delete_beacon(beacon_id):
    """Handles the deletion of a beacon."""
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("DELETE FROM beacons WHERE id = %s", (beacon_id,))
        mysql.connection.commit()
        log_audit_action("DELETE_BEACON", f"Deleted beacon with ID: {beacon_id}")
        flash("Beacon deleted successfully.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash("Could not delete beacon. It might be in use in an active session.", "danger")
        print(f"Error deleting beacon: {e}")
    finally:
        if cursor: cursor.close()
    
    return redirect(url_for("admin.manage_beacons"))