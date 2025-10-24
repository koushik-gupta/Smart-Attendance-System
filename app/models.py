# app/models.py
import datetime

# --- Updated Models to Match New Database Schema ---

class User:
    """Represents a user in the system (Student, Teacher, or Admin)."""
    def __init__(self, id, name, email, password, role, face_encoding=None, department_id=None, is_verified=0, provider=None, provider_id=None):
        self.id = id
        self.name = name
        self.email = email
        self.password = password
        self.role = role  # Expected values: 'student', 'teacher', 'admin'
        self.face_encoding = face_encoding
        self.department_id = department_id # Foreign key to the Department table
        self.is_verified = is_verified
        self.provider = provider
        self.provider_id = provider_id


    def __repr__(self):
        return f"<User {self.id} - {self.email} ({self.role})>"


class Attendance:
    """Represents a single attendance record for a user."""
    def __init__(self, id, user_id, timestamp, status="Present", subject_id=None):
        self.id = id
        self.user_id = user_id
        self.timestamp = timestamp
        self.status = status
        self.subject_id = subject_id # Foreign key to the Subject table

    def __repr__(self):
        return f"<Attendance {self.id} - User {self.user_id} - {self.status} at {self.timestamp}>"


class Department:
    """Represents an academic department, e.g., 'Computer Science'."""
    def __init__(self, id, name):
        self.id = id
        self.name = name

    def __repr__(self):
        return f"<Department {self.id} - {self.name}>"

class Subject:
    """Represents a course or subject, e.g., 'Data Structures'."""
    def __init__(self, id, name, code, department, semester, year, section=None, department_id=None):
        self.id = id
        self.name = name
        self.code = code
        self.department = department # Old text-based department
        self.semester = semester
        self.year = year
        self.section = section
        self.department_id = department_id # New foreign key to the Department table

    def __repr__(self):
        return f"<Subject {self.id} - {self.name} ({self.code})>"

class TeacherSubjectAssignment:
    """Links a teacher to a subject they teach."""
    def __init__(self, id, teacher_id, subject_id):
        self.id = id
        self.teacher_id = teacher_id # Foreign Key to User table
        self.subject_id = subject_id # Foreign Key to Subject table

    def __repr__(self):
        return f"<Assignment Teacher {self.teacher_id} -> Subject {self.subject_id}>"

class Notice:
    """Represents an announcement posted by an admin or teacher."""
    def __init__(self, id, title, body, created_at, created_by, date_published, target_department=None, target_year=None, target_section=None, target_semester=None):
        self.id = id
        self.title = title
        self.body = body
        self.created_at = created_at
        self.created_by = created_by
        self.date_published = date_published
        self.target_department = target_department
        self.target_year = target_year
        self.target_section = target_section
        self.target_semester = target_semester


    def __repr__(self):
        return f"<Notice {self.id} - {self.title}>"

class AuditLog:
    """Records significant actions performed by admins and teachers for accountability."""
    def __init__(self, id, user_id, action, details, timestamp):
        self.id = id
        self.user_id = user_id  # ID of the user who performed the action
        self.action = action  # e.g., 'DELETED_STUDENT', 'UPDATED_ATTENDANCE'
        self.details = details  # A descriptive string of the action
        self.timestamp = timestamp

    def __repr__(self):
        return f"<AuditLog {self.id} - User {self.user_id} performed {self.action}>"

class Notification:
    """Represents a real-time notification for a specific user."""
    def __init__(self, id, user_id, message, is_read=False, created_at=None, link=None):
        self.id = id
        self.user_id = user_id  # ID of the user who should receive the notification
        self.message = message
        self.is_read = is_read
        self.created_at = created_at or datetime.datetime.utcnow()
        self.link = link  # Optional: A URL to navigate to when the notification is clicked

    def __repr__(self):
        return f"<Notification {self.id} for User {self.user_id} - Read: {self.is_read}>"
