# app/routes/reports.py

from flask import (
    Blueprint, render_template, redirect, url_for, session, flash, request, jsonify, send_file
)
import datetime
from io import StringIO, BytesIO
import pandas as pd
from weasyprint import HTML

from app.extensions import mysql
from functools import wraps
from MySQLdb.cursors import DictCursor

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")

# ---------- Decorators (Copied for security) ----------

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

# ---------- Helper Function for Building Queries ----------

def _build_report_query_and_params(filters):
    """Helper function to dynamically build the SQL query for reports."""
    query = """
        SELECT
            u.name as student_name,
            s.enrollment_no,
            d.name as department_name,
            sub.name as subject_name,
            a.status,
            DATE_FORMAT(a.timestamp, '%%Y-%%m-%%d') as attendance_date,
            DATE_FORMAT(a.timestamp, '%%h:%%i %%p') as attendance_time
        FROM attendance a
        JOIN users u ON a.user_id = u.id
        JOIN subjects sub ON a.subject_id = sub.id
        LEFT JOIN students s ON u.id = s.user_id
        LEFT JOIN departments d ON u.department_id = d.id
        WHERE u.role = 'student'
    """
    params = []

    if filters.get("start_date"):
        query += " AND a.timestamp >= %s"
        params.append(filters["start_date"])
    
    if filters.get("end_date"):
        end_date_inclusive = datetime.datetime.strptime(filters["end_date"], '%Y-%m-%d').date() + datetime.timedelta(days=1)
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
        params.append(f"%%{filters['student_name']}%%")

    query += " ORDER BY a.timestamp DESC"
    return query, tuple(params)

# ============================================
# Reporting & Analytics Routes
# ============================================

@reports_bp.route("/")
@login_required
@role_required("admin")
def reports_page():
    """Renders the main reports page with filter options."""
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

@reports_bp.route("/api/attendance-report")
@login_required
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

@reports_bp.route("/export/<export_type>")
@login_required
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

    if not report_data:
        flash("No data found for the selected filters to export.", "warning")
        return redirect(url_for('reports.reports_page'))

    df = pd.DataFrame(report_data)
    df.rename(columns={
        'student_name': 'Student Name', 'enrollment_no': 'Enrollment No',
        'department_name': 'Department', 'subject_name': 'Subject',
        'status': 'Status', 'attendance_date': 'Date', 'attendance_time': 'Time'
    }, inplace=True)

    # log_audit_action(f"EXPORT_REPORT_{export_type.upper()}", f"Exported report with filters: {filters}")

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
        rendered_html = render_template("report_pdf_template.html", data=df.to_dict(orient='records'), filters=filters, generated_at=datetime.datetime.now())
        pdf = HTML(string=rendered_html).write_pdf()
        return send_file(
            BytesIO(pdf),
            mimetype='application/pdf',
            as_attachment=True,
            download_name='attendance_report.pdf'
        )
        
    return "Invalid export type", 400
