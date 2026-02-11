from flask import Blueprint, render_template, redirect, url_for, request, flash, session
from extensions import mysql, bcrypt
import MySQLdb.cursors

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        account = cursor.fetchone()
        
        if account:
            if bcrypt.check_password_hash(account['password'], password):
                session['loggedin'] = True
                session['user_id'] = account['id']
                session['role'] = account['role']
                session['name'] = account['name']
                session['photo'] = account['photo']
                
                flash('Login berhasil!', 'success')
                
                if account['role'] == 'superadmin':
                    return redirect(url_for('super_admin.dashboard'))
                elif account['role'] == 'admin':
                    return redirect(url_for('organizer.dashboard'))
                elif account['role'] == 'mahasiswa':
                    return redirect(url_for('student.dashboard'))
            else:
                flash('Password salah!', 'danger')
        else:
            flash('Akun tidak ditemukan!', 'danger')
            
    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        role = request.form['role']
        
        # Validation
        if password != confirm_password:
            flash('Password tidak cocok!', 'danger')
            return redirect(url_for('auth.register'))
        
        if role not in ['admin', 'mahasiswa']:
            flash('Role tidak valid!', 'danger')
            return redirect(url_for('auth.register'))
        
        # Check if email already exists
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        existing = cursor.fetchone()
        
        if existing:
            flash('Email sudah terdaftar!', 'danger')
            return redirect(url_for('auth.register'))
        
        # Hash password with bcrypt
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        
        try:
            cursor.execute(
                "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
                (name, email, hashed_pw, role)
            )
            mysql.connection.commit()
            flash('Registrasi berhasil! Silakan login.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            flash(f'Registrasi gagal: {str(e)}', 'danger')
            return redirect(url_for('auth.register'))
            
    return render_template('auth/register.html')

@auth_bp.route('/logout')
def logout():
    session.pop('loggedin', None)
    session.pop('user_id', None)
    session.pop('role', None)
    session.pop('name', None)
    session.pop('photo', None)
    flash('Anda telah logout.', 'info')
    return redirect(url_for('auth.login'))
