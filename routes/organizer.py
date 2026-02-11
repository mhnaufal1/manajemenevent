from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, send_file, jsonify
from extensions import mysql, bcrypt
import MySQLdb.cursors
import os
from werkzeug.utils import secure_filename
import io
import qrcode
from datetime import datetime, timedelta
from functools import wraps

organizer_bp = Blueprint('organizer', __name__, url_prefix='/organizer')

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

def get_event_status(event_date, end_date=None):
    """Determine event status based on dates"""
    now = datetime.now()
    if isinstance(event_date, str):
        event_date = datetime.strptime(event_date[:19], '%Y-%m-%d %H:%M:%S')
    if end_date and isinstance(end_date, str):
        end_date = datetime.strptime(end_date[:19], '%Y-%m-%d %H:%M:%S')
    
    if end_date:
        if now < event_date:
            return 'upcoming'
        elif now <= end_date:
            return 'ongoing'
        else:
            return 'finished'
    else:
        if now < event_date:
            return 'upcoming'
        elif now.date() == event_date.date():
            return 'ongoing'
        else:
            return 'finished'

# ============================================================
#                        DASHBOARD
# ============================================================
@organizer_bp.route('/dashboard')
@login_required('admin')
def dashboard():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Stats
    cursor.execute("SELECT COUNT(*) as c FROM events WHERE created_by=%s", (uid,))
    total_events = cursor.fetchone()['c']
    
    cursor.execute("""SELECT COUNT(r.id) as c FROM registrations r 
                      JOIN events e ON r.event_id=e.id WHERE e.created_by=%s""", (uid,))
    total_participants = cursor.fetchone()['c']
    
    cursor.execute("""SELECT COUNT(*) as c FROM events 
                      WHERE created_by=%s AND date >= NOW()""", (uid,))
    upcoming_events = cursor.fetchone()['c']
    
    cursor.execute("""SELECT COALESCE(ROUND((SUM(quota - remaining_quota) / NULLIF(SUM(quota),0)) * 100, 1), 0) as pct 
                      FROM events WHERE created_by=%s""", (uid,))
    quota_usage = cursor.fetchone()['pct']
    
    # Chart 1: Participants per Event (Bar)
    cursor.execute("""SELECT e.title, COUNT(r.id) as cnt FROM events e
                      LEFT JOIN registrations r ON e.id=r.event_id
                      WHERE e.created_by=%s GROUP BY e.id ORDER BY cnt DESC LIMIT 10""", (uid,))
    chart_participants = cursor.fetchall()
    
    # Chart 2: Daily Registration Trend (Line) - last 30 days
    cursor.execute("""SELECT DATE(r.registered_at) as reg_date, COUNT(*) as cnt
                      FROM registrations r JOIN events e ON r.event_id=e.id
                      WHERE e.created_by=%s AND r.registered_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
                      GROUP BY DATE(r.registered_at) ORDER BY reg_date""", (uid,))
    chart_daily = cursor.fetchall()
    
    # Chart 3: Event Status Distribution (Doughnut)
    cursor.execute("SELECT * FROM events WHERE created_by=%s", (uid,))
    all_events = cursor.fetchall()
    status_count = {'upcoming': 0, 'ongoing': 0, 'finished': 0}
    for ev in all_events:
        st = get_event_status(ev['date'], ev.get('end_date'))
        if ev.get('status') == 'cancelled':
            status_count.setdefault('cancelled', 0)
            status_count['cancelled'] = status_count.get('cancelled', 0) + 1
        else:
            status_count[st] = status_count.get(st, 0) + 1
    
    # Chart 4: Remaining Quota (Bar)
    cursor.execute("""SELECT title, remaining_quota, quota FROM events 
                      WHERE created_by=%s ORDER BY remaining_quota ASC LIMIT 10""", (uid,))
    chart_quota = cursor.fetchall()
    
    # Recent events
    cursor.execute("SELECT * FROM events WHERE created_by=%s ORDER BY created_at DESC LIMIT 5", (uid,))
    recent_events = cursor.fetchall()
    
    return render_template('organizer/dashboard.html',
        total_events=total_events, total_participants=total_participants,
        upcoming_events=upcoming_events, quota_usage=quota_usage,
        chart_participants=chart_participants, chart_daily=chart_daily,
        status_count=status_count, chart_quota=chart_quota,
        recent_events=recent_events, get_event_status=get_event_status)


# ============================================================
#                     ALL EVENTS
# ============================================================
@organizer_bp.route('/events')
@login_required('admin')
def all_events():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Filters
    status_filter = request.args.get('status', '')
    category_filter = request.args.get('category', '')
    search = request.args.get('search', '')
    
    query = "SELECT * FROM events WHERE created_by=%s"
    params = [uid]
    
    if category_filter:
        query += " AND category=%s"
        params.append(category_filter)
    if search:
        query += " AND title LIKE %s"
        params.append(f'%{search}%')
    
    query += " ORDER BY date DESC"
    cursor.execute(query, tuple(params))
    events = cursor.fetchall()
    
    # Apply status filter in Python (since status is computed)
    if status_filter:
        events = [e for e in events if get_event_status(e['date'], e.get('end_date')) == status_filter]
    
    # Get categories for filter dropdown
    cursor.execute("SELECT DISTINCT category FROM events WHERE created_by=%s", (uid,))
    categories = [r['category'] for r in cursor.fetchall()]
    
    return render_template('organizer/all_events.html', events=events, categories=categories,
                           get_event_status=get_event_status,
                           status_filter=status_filter, category_filter=category_filter, search=search)


# ============================================================
#                     EVENT DETAIL
# ============================================================
@organizer_bp.route('/event/<int:id>')
@login_required('admin')
def event_detail(id):
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute("SELECT * FROM events WHERE id=%s AND created_by=%s", (id, uid))
    event = cursor.fetchone()
    if not event:
        flash('Event tidak ditemukan', 'danger')
        return redirect(url_for('organizer.all_events'))
    
    # Participants
    cursor.execute("""SELECT r.*, u.name, u.email FROM registrations r
                      JOIN users u ON r.user_id=u.id WHERE r.event_id=%s
                      ORDER BY r.registered_at DESC""", (id,))
    participants = cursor.fetchall()
    
    # Attendance count
    cursor.execute("""SELECT COUNT(a.id) as cnt FROM attendance a
                      JOIN registrations r ON a.registration_id=r.id
                      WHERE r.event_id=%s""", (id,))
    attendance_count = cursor.fetchone()['cnt']
    
    # Documentation
    cursor.execute("SELECT * FROM event_documentation WHERE event_id=%s ORDER BY uploaded_at DESC", (id,))
    docs = cursor.fetchall()
    
    return render_template('organizer/event_detail.html', event=event, participants=participants,
                           attendance_count=attendance_count, docs=docs,
                           get_event_status=get_event_status)


# ============================================================
#                   CREATE EVENT
# ============================================================
@organizer_bp.route('/event/create', methods=['GET', 'POST'])
@login_required('admin')
def create_event():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form.get('description', '')
        date = request.form['date']
        end_date = request.form.get('end_date') or None
        location = request.form['location']
        quota = int(request.form['quota'])
        category = request.form['category']
        status = request.form.get('status', 'published')
        
        poster = request.files.get('poster')
        poster_filename = None
        
        if poster and poster.filename:
            filename = secure_filename(poster.filename)
            filename = f"{int(datetime.now().timestamp())}_{filename}"
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'poster')
            os.makedirs(upload_path, exist_ok=True)
            poster.save(os.path.join(upload_path, filename))
            poster_filename = filename

        cursor.execute("""
            INSERT INTO events (title, description, category, date, end_date, location, quota, remaining_quota, poster, status, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (title, description, category, date, end_date, location, quota, quota, poster_filename, status, session['user_id']))
        mysql.connection.commit()
        
        flash('Event berhasil dibuat!', 'success')
        return redirect(url_for('organizer.all_events'))
    
    # Get categories
    cursor.execute("SELECT * FROM event_categories ORDER BY name")
    categories = cursor.fetchall()
    
    return render_template('organizer/event_form.html', categories=categories)


# ============================================================
#                     EDIT EVENT
# ============================================================
@organizer_bp.route('/event/edit/<int:id>', methods=['GET', 'POST'])
@login_required('admin')
def edit_event(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute("SELECT * FROM events WHERE id=%s AND created_by=%s", (id, session['user_id']))
    event = cursor.fetchone()
    if not event:
        flash('Event tidak ditemukan', 'danger')
        return redirect(url_for('organizer.all_events'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form.get('description', '')
        date = request.form['date']
        end_date = request.form.get('end_date') or None
        location = request.form['location']
        category = request.form['category']
        quota = int(request.form['quota'])
        status = request.form.get('status', event.get('status', 'published'))
        
        used_quota = event['quota'] - event['remaining_quota']
        if quota < used_quota:
            flash(f'Kuota tidak boleh kurang dari peserta terdaftar ({used_quota})', 'danger')
            return redirect(url_for('organizer.edit_event', id=id))
            
        new_remaining = event['remaining_quota'] + (quota - event['quota'])
        
        poster = request.files.get('poster')
        poster_part = ""
        params = [title, description, date, end_date, location, category, quota, new_remaining, status]
        
        if poster and poster.filename:
            filename = secure_filename(poster.filename)
            filename = f"{int(datetime.now().timestamp())}_{filename}"
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'poster')
            os.makedirs(upload_path, exist_ok=True)
            poster.save(os.path.join(upload_path, filename))
            poster_part = ", poster=%s"
            params.append(filename)
            
        params.append(id)
        
        cursor.execute(f"""UPDATE events SET title=%s, description=%s, date=%s, end_date=%s,
                          location=%s, category=%s, quota=%s, remaining_quota=%s, status=%s{poster_part}
                          WHERE id=%s""", tuple(params))
        mysql.connection.commit()
        
        flash('Event berhasil diupdate!', 'success')
        return redirect(url_for('organizer.all_events'))
    
    cursor.execute("SELECT * FROM event_categories ORDER BY name")
    categories = cursor.fetchall()
    
    return render_template('organizer/event_edit.html', event=event, categories=categories)


# ============================================================
#                  DUPLICATE EVENT
# ============================================================
@organizer_bp.route('/event/duplicate/<int:id>')
@login_required('admin')
def duplicate_event(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM events WHERE id=%s AND created_by=%s", (id, session['user_id']))
    event = cursor.fetchone()
    if not event:
        flash('Event tidak ditemukan', 'danger')
        return redirect(url_for('organizer.all_events'))
    
    cursor.execute("""INSERT INTO events (title, description, category, date, location, quota, remaining_quota, poster, status, created_by)
                      VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'draft', %s)""",
                   (f"[Copy] {event['title']}", event['description'], event['category'],
                    event['date'], event['location'], event['quota'], event['quota'],
                    event['poster'], session['user_id']))
    mysql.connection.commit()
    flash('Event berhasil diduplikasi sebagai Draft', 'success')
    return redirect(url_for('organizer.all_events'))


# ============================================================
#                  CLOSE REGISTRATION
# ============================================================
@organizer_bp.route('/event/close/<int:id>')
@login_required('admin')
def close_registration(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("UPDATE events SET remaining_quota=0 WHERE id=%s AND created_by=%s", (id, session['user_id']))
    mysql.connection.commit()
    flash('Pendaftaran event ditutup', 'success')
    return redirect(url_for('organizer.all_events'))


# ============================================================
#                   DELETE EVENT
# ============================================================
@organizer_bp.route('/event/delete/<int:id>')
@login_required('admin')
def delete_event(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM events WHERE id=%s AND created_by=%s", (id, session['user_id']))
    if not cursor.fetchone():
        flash('Event tidak ditemukan', 'danger')
        return redirect(url_for('organizer.all_events'))
    cursor.execute("DELETE FROM events WHERE id=%s", (id,))
    mysql.connection.commit()
    flash('Event berhasil dihapus', 'success')
    return redirect(url_for('organizer.all_events'))


# ============================================================
#                    CATEGORIES
# ============================================================
@organizer_bp.route('/categories', methods=['GET', 'POST'])
@login_required('admin')
def categories():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        name = request.form['name']
        description = request.form.get('description', '')
        color = request.form.get('color', '#B22222')
        
        try:
            cursor.execute("INSERT INTO event_categories (name, description, color, created_by) VALUES (%s,%s,%s,%s)",
                           (name, description, color, session['user_id']))
            mysql.connection.commit()
            flash('Kategori berhasil ditambahkan!', 'success')
        except Exception as e:
            flash(f'Error: Kategori sudah ada', 'danger')
        return redirect(url_for('organizer.categories'))
    
    cursor.execute("SELECT * FROM event_categories ORDER BY name")
    cats = cursor.fetchall()
    
    # Count events per category
    for cat in cats:
        cursor.execute("SELECT COUNT(*) as c FROM events WHERE category=%s AND created_by=%s",
                       (cat['name'], session['user_id']))
        cat['event_count'] = cursor.fetchone()['c']
    
    return render_template('organizer/categories.html', categories=cats)


@organizer_bp.route('/category/delete/<int:id>')
@login_required('admin')
def delete_category(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("DELETE FROM event_categories WHERE id=%s", (id,))
    mysql.connection.commit()
    flash('Kategori dihapus', 'success')
    return redirect(url_for('organizer.categories'))


# ============================================================
#                   DOCUMENTATION
# ============================================================
@organizer_bp.route('/documentation', methods=['GET', 'POST'])
@login_required('admin')
def documentation():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        event_id = request.form['event_id']
        caption = request.form.get('caption', '')
        files = request.files.getlist('photos')
        
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'documentation')
        os.makedirs(upload_path, exist_ok=True)
        
        count = 0
        for f in files:
            if f and f.filename:
                filename = secure_filename(f.filename)
                filename = f"{int(datetime.now().timestamp())}_{count}_{filename}"
                f.save(os.path.join(upload_path, filename))
                cursor.execute("INSERT INTO event_documentation (event_id, filename, caption) VALUES (%s,%s,%s)",
                               (event_id, filename, caption))
                count += 1
        
        mysql.connection.commit()
        flash(f'{count} foto berhasil diupload!', 'success')
        return redirect(url_for('organizer.documentation'))
    
    # Get events for dropdown
    cursor.execute("SELECT id, title FROM events WHERE created_by=%s ORDER BY date DESC", (uid,))
    events = cursor.fetchall()
    
    # Get all documentation
    event_filter = request.args.get('event_id', '')
    if event_filter:
        cursor.execute("""SELECT d.*, e.title as event_title FROM event_documentation d
                          JOIN events e ON d.event_id=e.id WHERE e.created_by=%s AND d.event_id=%s
                          ORDER BY d.uploaded_at DESC""", (uid, event_filter))
    else:
        cursor.execute("""SELECT d.*, e.title as event_title FROM event_documentation d
                          JOIN events e ON d.event_id=e.id WHERE e.created_by=%s
                          ORDER BY d.uploaded_at DESC""", (uid,))
    docs = cursor.fetchall()
    
    return render_template('organizer/documentation.html', events=events, docs=docs, event_filter=event_filter)


@organizer_bp.route('/documentation/delete/<int:id>')
@login_required('admin')
def delete_documentation(id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT filename FROM event_documentation WHERE id=%s", (id,))
    doc = cursor.fetchone()
    if doc:
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], 'documentation', doc['filename'])
        if os.path.exists(filepath):
            os.remove(filepath)
        cursor.execute("DELETE FROM event_documentation WHERE id=%s", (id,))
        mysql.connection.commit()
    flash('Foto dihapus', 'success')
    return redirect(url_for('organizer.documentation'))


# ============================================================
#                    PARTICIPANTS
# ============================================================
@organizer_bp.route('/participants')
@login_required('admin')
def participants_all():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Filters
    event_filter = request.args.get('event_id', '')
    status_filter = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = """SELECT r.id, r.status, r.registered_at, u.name, u.email, e.title as event_title, e.id as event_id
               FROM registrations r
               JOIN users u ON r.user_id=u.id
               JOIN events e ON r.event_id=e.id
               WHERE e.created_by=%s"""
    params = [uid]
    
    if event_filter:
        query += " AND e.id=%s"
        params.append(event_filter)
    if status_filter:
        query += " AND r.status=%s"
        params.append(status_filter)
    if search:
        query += " AND (u.name LIKE %s OR u.email LIKE %s)"
        params.extend([f'%{search}%', f'%{search}%'])
    
    query += " ORDER BY r.registered_at DESC"
    cursor.execute(query, tuple(params))
    participants = cursor.fetchall()
    
    # Events for filter dropdown
    cursor.execute("SELECT id, title FROM events WHERE created_by=%s ORDER BY date DESC", (uid,))
    events = cursor.fetchall()
    
    return render_template('organizer/participants_all.html', participants=participants, events=events,
                           event_filter=event_filter, status_filter=status_filter, search=search)


@organizer_bp.route('/event/<int:id>/participants')
@login_required('admin')
def event_participants(id):
    return redirect(url_for('organizer.participants_all', event_id=id))


@organizer_bp.route('/registration/<int:id>/<action>')
@login_required('admin')
def update_registration(id, action):
    if action not in ['approved', 'rejected']:
        flash('Aksi tidak valid', 'danger')
        return redirect(request.referrer or url_for('organizer.participants_all'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""SELECT r.*, e.remaining_quota FROM registrations r
                      JOIN events e ON r.event_id=e.id WHERE r.id=%s AND e.created_by=%s""",
                   (id, session['user_id']))
    reg = cursor.fetchone()
    if not reg:
        flash('Registrasi tidak ditemukan', 'danger')
        return redirect(url_for('organizer.participants_all'))
    
    if action == 'approved' and reg['remaining_quota'] <= 0:
        flash('Kuota penuh!', 'danger')
        return redirect(request.referrer or url_for('organizer.participants_all'))
    
    cursor.execute("UPDATE registrations SET status=%s WHERE id=%s", (action, id))
    mysql.connection.commit()
    flash(f'Status registrasi diubah ke {action}', 'success')
    return redirect(request.referrer or url_for('organizer.participants_all'))


# ============================================================
#                     ATTENDANCE
# ============================================================
@organizer_bp.route('/attendance')
@login_required('admin')
def attendance():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    event_filter = request.args.get('event_id', '')
    
    # Events for dropdown
    cursor.execute("SELECT id, title, date FROM events WHERE created_by=%s ORDER BY date DESC", (uid,))
    events = cursor.fetchall()
    
    attendance_data = []
    selected_event = None
    stats = {'total': 0, 'attended': 0, 'not_attended': 0}
    
    if event_filter:
        cursor.execute("SELECT * FROM events WHERE id=%s AND created_by=%s", (event_filter, uid))
        selected_event = cursor.fetchone()
        
        cursor.execute("""SELECT r.id as reg_id, u.name, u.email, r.status,
                          a.checkin_time, (a.id IS NOT NULL) as is_attended
                          FROM registrations r
                          JOIN users u ON r.user_id=u.id
                          LEFT JOIN attendance a ON a.registration_id=r.id
                          WHERE r.event_id=%s AND r.status='approved'
                          ORDER BY u.name""", (event_filter,))
        attendance_data = cursor.fetchall()
        
        stats['total'] = len(attendance_data)
        stats['attended'] = sum(1 for a in attendance_data if a['is_attended'])
        stats['not_attended'] = stats['total'] - stats['attended']
    
    return render_template('organizer/attendance.html', events=events, attendance_data=attendance_data,
                           selected_event=selected_event, event_filter=event_filter, stats=stats)


@organizer_bp.route('/attendance/checkin/<int:reg_id>')
@login_required('admin')
def manual_checkin(reg_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Verify ownership
    cursor.execute("""SELECT r.event_id FROM registrations r JOIN events e ON r.event_id=e.id
                      WHERE r.id=%s AND e.created_by=%s""", (reg_id, session['user_id']))
    reg = cursor.fetchone()
    if not reg:
        flash('Data tidak ditemukan', 'danger')
        return redirect(url_for('organizer.attendance'))
    
    # Check if already checked in
    cursor.execute("SELECT id FROM attendance WHERE registration_id=%s", (reg_id,))
    if cursor.fetchone():
        flash('Sudah check-in sebelumnya', 'warning')
    else:
        cursor.execute("INSERT INTO attendance (registration_id) VALUES (%s)", (reg_id,))
        mysql.connection.commit()
        flash('Check-in berhasil!', 'success')
    
    return redirect(url_for('organizer.attendance', event_id=reg['event_id']))


@organizer_bp.route('/event/<int:id>/qr')
@login_required('admin')
def generate_qr(id):
    data = url_for('organizer.event_detail', id=id, _external=True)
    img = qrcode.make(data)
    buf = io.BytesIO()
    img.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype='image/png')


# ============================================================
#                      REPORTS
# ============================================================
@organizer_bp.route('/reports')
@login_required('admin')
def reports():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    event_filter = request.args.get('event_id', '')
    month_filter = request.args.get('month', '')
    
    # Events for dropdown
    cursor.execute("SELECT id, title FROM events WHERE created_by=%s ORDER BY date DESC", (uid,))
    events = cursor.fetchall()
    
    # Event Report
    eq = """SELECT e.title, e.date, e.category, e.quota, e.remaining_quota,
            COUNT(r.id) as total_reg,
            SUM(CASE WHEN r.status='approved' THEN 1 ELSE 0 END) as approved,
            SUM(CASE WHEN r.status='pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN r.status='rejected' THEN 1 ELSE 0 END) as rejected
            FROM events e LEFT JOIN registrations r ON e.id=r.event_id
            WHERE e.created_by=%s"""
    params = [uid]
    
    if event_filter:
        eq += " AND e.id=%s"
        params.append(event_filter)
    if month_filter:
        eq += " AND MONTH(e.date)=%s"
        params.append(month_filter)
    
    eq += " GROUP BY e.id ORDER BY e.date DESC"
    cursor.execute(eq, tuple(params))
    report_data = cursor.fetchall()
    
    # Attendance Report
    cursor.execute("""SELECT e.title, COUNT(DISTINCT r.id) as total_approved,
                      COUNT(a.id) as total_attended
                      FROM events e
                      LEFT JOIN registrations r ON e.id=r.event_id AND r.status='approved'
                      LEFT JOIN attendance a ON a.registration_id=r.id
                      WHERE e.created_by=%s GROUP BY e.id ORDER BY e.date DESC""", (uid,))
    attendance_report = cursor.fetchall()
    
    return render_template('organizer/reports.html', events=events, report_data=report_data,
                           attendance_report=attendance_report,
                           event_filter=event_filter, month_filter=month_filter)


# ============================================================
#                     ANALYTICS
# ============================================================
@organizer_bp.route('/analytics')
@login_required('admin')
def analytics():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Most Popular Events (by registrations)
    cursor.execute("""SELECT e.title, COUNT(r.id) as cnt FROM events e
                      LEFT JOIN registrations r ON e.id=r.event_id
                      WHERE e.created_by=%s GROUP BY e.id ORDER BY cnt DESC LIMIT 5""", (uid,))
    popular = cursor.fetchall()
    
    # Event Growth (events created per month)
    cursor.execute("""SELECT DATE_FORMAT(created_at, '%%Y-%%m') as month, COUNT(*) as cnt
                      FROM events WHERE created_by=%s
                      GROUP BY month ORDER BY month LIMIT 12""", (uid,))
    growth = cursor.fetchall()
    
    # Registration Growth (per month)
    cursor.execute("""SELECT DATE_FORMAT(r.registered_at, '%%Y-%%m') as month, COUNT(*) as cnt
                      FROM registrations r JOIN events e ON r.event_id=e.id
                      WHERE e.created_by=%s
                      GROUP BY month ORDER BY month LIMIT 12""", (uid,))
    reg_growth = cursor.fetchall()
    
    # Quota Usage Comparison
    cursor.execute("""SELECT title, quota, (quota - remaining_quota) as used
                      FROM events WHERE created_by=%s ORDER BY date DESC LIMIT 10""", (uid,))
    quota_compare = cursor.fetchall()
    
    # Participant Trend per Category
    cursor.execute("""SELECT e.category, COUNT(r.id) as cnt
                      FROM events e LEFT JOIN registrations r ON e.id=r.event_id
                      WHERE e.created_by=%s GROUP BY e.category ORDER BY cnt DESC""", (uid,))
    cat_trend = cursor.fetchall()
    
    return render_template('organizer/analytics.html', popular=popular, growth=growth,
                           reg_growth=reg_growth, quota_compare=quota_compare, cat_trend=cat_trend)


# ============================================================
#                   MEDIA & POSTER
# ============================================================
@organizer_bp.route('/media', methods=['GET', 'POST'])
@login_required('admin')
def media():
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        event_id = request.form['event_id']
        poster = request.files.get('poster')
        
        if poster and poster.filename:
            # Validate file type
            allowed = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
            ext = poster.filename.rsplit('.', 1)[-1].lower()
            if ext not in allowed:
                flash('Format file tidak valid! Gunakan JPG/PNG', 'danger')
                return redirect(url_for('organizer.media'))
            
            filename = secure_filename(poster.filename)
            filename = f"{int(datetime.now().timestamp())}_{filename}"
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'poster')
            os.makedirs(upload_path, exist_ok=True)
            poster.save(os.path.join(upload_path, filename))
            
            cursor.execute("UPDATE events SET poster=%s WHERE id=%s AND created_by=%s",
                           (filename, event_id, uid))
            mysql.connection.commit()
            flash('Poster berhasil diupdate!', 'success')
        
        return redirect(url_for('organizer.media'))
    
    cursor.execute("SELECT id, title, poster FROM events WHERE created_by=%s ORDER BY date DESC", (uid,))
    events = cursor.fetchall()
    
    return render_template('organizer/media.html', events=events)


@organizer_bp.route('/media/delete/<int:event_id>')
@login_required('admin')
def delete_poster(event_id):
    uid = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute("SELECT poster FROM events WHERE id=%s AND created_by=%s", (event_id, uid))
    event = cursor.fetchone()
    if event and event['poster']:
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], 'poster', event['poster'])
        if os.path.exists(filepath):
            os.remove(filepath)
        cursor.execute("UPDATE events SET poster=NULL WHERE id=%s", (event_id,))
        mysql.connection.commit()
    flash('Poster dihapus', 'success')
    return redirect(url_for('organizer.media'))


# ============================================================
#                   NOTIFICATIONS / ANNOUNCEMENTS
# ============================================================
@organizer_bp.route('/notifications', methods=['GET', 'POST'])
@login_required('admin')
def notifications():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        message = request.form.get('message', '').strip()
        target = request.form.get('target', 'all')  # 'all' or specific event_id

        if title and message:
            if target == 'all':
                # Broadcast to all students (user_id=NULL means everyone)
                cursor.execute(
                    "INSERT INTO notifications (user_id, title, message, is_read) VALUES (NULL, %s, %s, 0)",
                    (title, message))
            else:
                # Send to participants of specific event
                cursor.execute(
                    "SELECT DISTINCT r.user_id FROM registrations r WHERE r.event_id=%s AND r.status='approved'",
                    (target,))
                users = cursor.fetchall()
                for u in users:
                    cursor.execute(
                        "INSERT INTO notifications (user_id, title, message, is_read) VALUES (%s, %s, %s, 0)",
                        (u['user_id'], title, message))
            mysql.connection.commit()
            flash('Pengumuman berhasil dikirim!', 'success')
        else:
            flash('Judul dan isi pengumuman wajib diisi!', 'warning')

        return redirect(url_for('organizer.notifications'))

    # Get all announcements (broadcast + admin's own)
    cursor.execute("""SELECT * FROM notifications
        WHERE user_id IS NULL OR user_id=%s
        ORDER BY created_at DESC LIMIT 50""", (session['user_id'],))
    notifs = cursor.fetchall()

    # Get events for target dropdown
    cursor.execute("SELECT id, title FROM events ORDER BY date DESC")
    events = cursor.fetchall()

    return render_template('organizer/notifications.html', notifications=notifs, events=events)

@organizer_bp.route('/notifications/delete/<int:nid>')
@login_required('admin')
def delete_notification(nid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("DELETE FROM notifications WHERE id=%s", (nid,))
    mysql.connection.commit()
    flash('Pengumuman dihapus.', 'success')
    return redirect(url_for('organizer.notifications'))


# ============================================================
#                     PROFILE
# ============================================================
@organizer_bp.route('/profile', methods=['GET', 'POST'])
@login_required('admin')
def admin_profile():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        old_password = request.form.get('old_password', '')
        new_password = request.form.get('new_password', '')
        
        # Get current user
        cursor.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
        user = cursor.fetchone()
        
        # Update photo
        photo = request.files.get('photo')
        if photo and photo.filename:
            filename = secure_filename(photo.filename)
            filename = f"{int(datetime.now().timestamp())}_{filename}"
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'profile')
            os.makedirs(upload_path, exist_ok=True)
            photo.save(os.path.join(upload_path, filename))
            cursor.execute("UPDATE users SET photo=%s WHERE id=%s", (filename, session['user_id']))
            session['photo'] = filename
        
        # Update name & email
        cursor.execute("UPDATE users SET name=%s, email=%s WHERE id=%s", (name, email, session['user_id']))
        session['name'] = name
        
        # Update password if provided
        if old_password and new_password:
            if bcrypt.check_password_hash(user['password'], old_password):
                hashed = bcrypt.generate_password_hash(new_password).decode('utf-8')
                cursor.execute("UPDATE users SET password=%s WHERE id=%s", (hashed, session['user_id']))
                flash('Password berhasil diubah!', 'success')
            else:
                flash('Password lama salah!', 'danger')
        
        mysql.connection.commit()
        flash('Profil berhasil diupdate!', 'success')
        return redirect(url_for('organizer.admin_profile'))
    
    cursor.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
    user = cursor.fetchone()
    return render_template('organizer/profile.html', user=user)


# ============================================================
#                     BACKUP DB
# ============================================================
@organizer_bp.route('/backup')
@login_required('admin')
def backup_db():
    """Pure Python database backup - no mysqldump dependency"""
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        db_name = os.environ.get('DB_NAME', 'ucm_event_system')

        # Get all tables
        cursor.execute("SHOW TABLES")
        tables = [list(row.values())[0] for row in cursor.fetchall()]

        output = io.StringIO()
        output.write(f"-- ========================================\n")
        output.write(f"-- Database Backup: {db_name}\n")
        output.write(f"-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        output.write(f"-- By: {session.get('name', 'Admin')} (User ID: {session['user_id']})\n")
        output.write(f"-- ========================================\n\n")
        output.write(f"SET FOREIGN_KEY_CHECKS=0;\n\n")

        for table in tables:
            # Get CREATE TABLE statement
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            create_row = cursor.fetchone()
            create_sql = list(create_row.values())[1]

            output.write(f"-- ----------------------------\n")
            output.write(f"-- Table: {table}\n")
            output.write(f"-- ----------------------------\n")
            output.write(f"DROP TABLE IF EXISTS `{table}`;\n")
            output.write(f"{create_sql};\n\n")

            # Get all rows
            cursor.execute(f"SELECT * FROM `{table}`")
            rows = cursor.fetchall()

            if rows:
                # Get column names
                columns = list(rows[0].keys())
                col_names = ', '.join([f'`{c}`' for c in columns])

                for row in rows:
                    values = []
                    for col in columns:
                        val = row[col]
                        if val is None:
                            values.append('NULL')
                        elif isinstance(val, (int, float)):
                            values.append(str(val))
                        elif isinstance(val, datetime):
                            values.append(f"'{val.strftime('%Y-%m-%d %H:%M:%S')}'")
                        elif isinstance(val, bytes):
                            values.append(f"X'{val.hex()}'")
                        else:
                            escaped = str(val).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")
                            values.append(f"'{escaped}'")

                    vals_str = ', '.join(values)
                    output.write(f"INSERT INTO `{table}` ({col_names}) VALUES ({vals_str});\n")

                output.write("\n")

        output.write(f"SET FOREIGN_KEY_CHECKS=1;\n")
        output.write(f"-- Backup complete.\n")

        # Send as downloadable file
        sql_content = output.getvalue().encode('utf-8')
        output.close()

        filename = f"backup_{db_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql"
        buf = io.BytesIO(sql_content)
        buf.seek(0)

        return send_file(buf, mimetype='application/sql', as_attachment=True, download_name=filename)

    except Exception as e:
        flash(f"Backup gagal: {str(e)}", 'danger')
        return redirect(url_for('organizer.dashboard'))
