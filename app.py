from flask import Flask, redirect, url_for, session
from extensions import mysql, bcrypt, login_manager
from config import DevelopmentConfig
import os

def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Extensions
    mysql.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    @login_manager.user_loader
    def load_user(user_id):
        import MySQLdb.cursors
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        return cursor.fetchone()

    # Register Blueprints
    from routes.auth import auth_bp
    from routes.super_admin import super_admin_bp
    from routes.organizer import organizer_bp
    from routes.student import student_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(super_admin_bp)
    app.register_blueprint(organizer_bp)
    app.register_blueprint(student_bp)

    @app.route('/')
    def index():
        if 'user_id' in session:
            role = session.get('role')
            if role == 'superadmin':
                return redirect(url_for('super_admin.dashboard'))
            elif role == 'admin':
                return redirect(url_for('organizer.dashboard'))
            elif role == 'mahasiswa':
                return redirect(url_for('student.dashboard'))
        return redirect(url_for('auth.login'))

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
