# app/__init__.py
import os
from flask import Flask
from .extensions import mysql
from .routes import register_blueprints

def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")

    # Core config
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-change-me")

    # MySQL config (adjust env or values)
    app.config["MYSQL_HOST"] = os.getenv("MYSQL_HOST", "localhost")
    app.config["MYSQL_USER"] = os.getenv("MYSQL_USER", "root")
    app.config["MYSQL_PASSWORD"] = os.getenv("MYSQL_PASSWORD", "")
    app.config["MYSQL_DB"] = os.getenv("MYSQL_DB", "smart_attendance")

    mysql.init_app(app)
    register_blueprints(app)
    return app
