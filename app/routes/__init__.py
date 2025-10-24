# routes/__init__.py
from .auth import auth_bp
from .oauth import oauth_bp
from .dashboard import dashboard_bp
from .student import student_bp
from .admin import admin_bp
from .teacher import teacher_bp
def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(oauth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(teacher_bp)