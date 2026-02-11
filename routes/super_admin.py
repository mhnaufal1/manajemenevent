from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, send_file
from extensions import mysql, bcrypt
import MySQLdb.cursors
import os
from datetime import datetime
from functools import wraps

super_admin_bp = Blueprint('super_admin', __name__, url_prefix='/super_admin')

def login_required(role):
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'loggedin' not in session:
                return redirect(url_for('auth.login'))
            if session['role'] != role:
                flash('Unauthorized access!', 'danger')
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

@super_admin_bp.route('/dashboard')
@login_required('superadmin')
def dashboard():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Total Users
    cursor.execute("SELECT COUNT(*) as count FROM users")
    total_users = cursor.fetchone()['count']
    
    # Total Events
    cursor.execute("SELECT COUNT(*) as count FROM events")
    total_events = cursor.fetchone()['count']
    
    return render_template('super_admin/dashboard.html', total_users=total_users, total_events=total_events)

# User Management
@super_admin_bp.route('/users')
@login_required('superadmin')
def user_list():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    return render_template('super_admin/users.html', users=users)

@super_admin_bp.route('/user/create', methods=['POST'])
@login_required('superadmin')
def create_user():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        try:
            cursor.execute("INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)", 
                           (name, email, hashed_pw, role))
            mysql.connection.commit()
            flash('User created successfully', 'success')
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
            
        return redirect(url_for('super_admin.user_list'))

@super_admin_bp.route('/user/delete/<int:id>')
@login_required('superadmin')
def delete_user(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("DELETE FROM users WHERE id = %s", (id,))
    mysql.connection.commit()
    flash('User deleted', 'success')
    return redirect(url_for('super_admin.user_list'))

# Database Backup
@super_admin_bp.route('/backup')
@login_required('superadmin')
def backup_db():
    db_user = os.environ.get('DB_USER')
    db_password = os.environ.get('DB_PASSWORD')
    db_name = os.environ.get('DB_NAME')
    
    filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql"
    filepath = os.path.join(current_app.root_path, 'static', 'uploads', filename)
    
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    cmd = f"mysqldump -u {db_user} -p{db_password} {db_name} > \"{filepath}\""
    
    try:
        os.system(cmd)
        return send_file(filepath, as_attachment=True)
    except Exception as e:
        flash(f"Backup failed: {e}", 'danger')
        return redirect(url_for('super_admin.dashboard'))
