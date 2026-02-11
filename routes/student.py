from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, send_file
from extensions import mysql, bcrypt
import MySQLdb.cursors
from datetime import datetime
from functools import wraps
from werkzeug.utils import secure_filename
import os
import io

student_bp = Blueprint('student', __name__, url_prefix='/student')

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
    now = datetime.now()
    if isinstance(event_date, str):
        event_date = datetime.strptime(event_date, '%Y-%m-%d %H:%M:%S')
    ed = end_date
    if ed and isinstance(ed, str):
        ed = datetime.strptime(ed, '%Y-%m-%d %H:%M:%S')
    if not ed:
        ed = event_date
    if now < event_date:
        return 'upcoming'
    elif now <= ed:
        return 'ongoing'
    else:
        return 'finished'

# ─────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────
@student_bp.route('/dashboard')
@login_required('mahasiswa')
def dashboard():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # Stat cards
    cursor.execute("SELECT COUNT(*) as cnt FROM registrations WHERE user_id=%s AND status='approved'", (uid,))
    total_joined = cursor.fetchone()['cnt']

    cursor.execute("""SELECT COUNT(*) as cnt FROM registrations r
        JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s AND r.status='approved' AND e.date > NOW()""", (uid,))
    upcoming_cnt = cursor.fetchone()['cnt']

    cursor.execute("""SELECT COUNT(*) as cnt FROM registrations r
        JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s AND r.status='approved' AND e.date <= NOW()""", (uid,))
    finished_cnt = cursor.fetchone()['cnt']

    cursor.execute("""SELECT COUNT(*) as cnt FROM attendance a
        JOIN registrations r ON a.registration_id=r.id
        WHERE r.user_id=%s""", (uid,))
    attended = cursor.fetchone()['cnt']
    attendance_pct = round(attended / finished_cnt * 100, 1) if finished_cnt > 0 else 0

    # Pie chart: registration status
    cursor.execute("SELECT status, COUNT(*) as cnt FROM registrations WHERE user_id=%s GROUP BY status", (uid,))
    pie_data = cursor.fetchall()

    # Line chart: events joined per month (last 6 months)
    cursor.execute("""SELECT DATE_FORMAT(e.date, '%%Y-%%m') as month, COUNT(*) as cnt
        FROM registrations r JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s AND r.status='approved'
        GROUP BY month ORDER BY month DESC LIMIT 6""", (uid,))
    line_data = list(reversed(cursor.fetchall()))

    # Bar chart: attendance per event
    cursor.execute("""SELECT e.title, 
        CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END as attended
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        LEFT JOIN attendance a ON a.registration_id=r.id
        WHERE r.user_id=%s AND r.status='approved' AND e.date <= NOW()
        ORDER BY e.date DESC LIMIT 8""", (uid,))
    bar_data = cursor.fetchall()

    # Next upcoming event
    cursor.execute("""SELECT e.* FROM registrations r
        JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s AND r.status='approved' AND e.date > NOW()
        ORDER BY e.date ASC LIMIT 1""", (uid,))
    next_event = cursor.fetchone()

    # Recent Notifications (Top 3)
    cursor.execute("""SELECT * FROM notifications 
        WHERE user_id IS NULL OR user_id=%s 
        ORDER BY created_at DESC LIMIT 3""", (uid,))
    recent_notifs = cursor.fetchall()

    return render_template('student/dashboard.html',
        total_joined=total_joined, upcoming_cnt=upcoming_cnt, finished_cnt=finished_cnt,
        attendance_pct=attendance_pct, pie_data=pie_data, line_data=line_data,
        bar_data=bar_data, next_event=next_event, recent_notifs=recent_notifs)

# ─────────────────────────────────
#  BROWSE EVENTS
# ─────────────────────────────────
@student_bp.route('/events')
@login_required('mahasiswa')
def browse_events():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # Filters
    category = request.args.get('category', '')
    status_f = request.args.get('status', '')
    search = request.args.get('search', '')
    sort = request.args.get('sort', 'newest')
    page = int(request.args.get('page', 1))
    per_page = 9

    query = "SELECT e.*, ec.name as cat_name FROM events e LEFT JOIN event_categories ec ON e.category=ec.id WHERE e.status='published'"
    params = []

    if category:
        query += " AND e.category=%s"
        params.append(category)
    if search:
        query += " AND e.title LIKE %s"
        params.append(f'%{search}%')

    # Sorting
    if sort == 'popular':
        query += " ORDER BY (e.quota - e.remaining_quota) DESC"
    elif sort == 'nearest':
        query += " ORDER BY e.date ASC"
    else:
        query += " ORDER BY e.created_at DESC"

    cursor.execute(query, tuple(params))
    all_events = cursor.fetchall()

    # Apply status filter in Python (dynamic)
    if status_f:
        filtered = []
        for ev in all_events:
            es = get_event_status(ev['date'], ev.get('end_date'))
            if status_f == 'full' and ev['remaining_quota'] <= 0:
                filtered.append(ev)
            elif status_f == es:
                filtered.append(ev)
        all_events = filtered

    total = len(all_events)
    total_pages = max(1, (total + per_page - 1) // per_page)
    events = all_events[(page-1)*per_page : page*per_page]

    # Already registered event ids
    cursor.execute("SELECT event_id FROM registrations WHERE user_id=%s AND status!='cancelled'", (uid,))
    registered_ids = [r['event_id'] for r in cursor.fetchall()]

    # Categories for filter
    cursor.execute("SELECT * FROM event_categories ORDER BY name")
    categories = cursor.fetchall()

    return render_template('student/browse_events.html', events=events, categories=categories,
        category=category, status_filter=status_f, search=search, sort=sort,
        page=page, total_pages=total_pages, registered_ids=registered_ids,
        get_event_status=get_event_status)

# ─────────────────────────────────
#  REGISTER FOR EVENT
# ─────────────────────────────────
@student_bp.route('/register/<int:event_id>')
@login_required('mahasiswa')
def register_event(event_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # Check duplicate
    cursor.execute("SELECT * FROM registrations WHERE user_id=%s AND event_id=%s AND status!='cancelled'", (uid, event_id))
    if cursor.fetchone():
        flash('Sudah terdaftar di event ini!', 'warning')
        return redirect(url_for('student.browse_events'))

    # Check quota
    cursor.execute("SELECT remaining_quota FROM events WHERE id=%s", (event_id,))
    event = cursor.fetchone()
    if not event or event['remaining_quota'] <= 0:
        flash('Event sudah penuh!', 'danger')
        return redirect(url_for('student.browse_events'))

    try:
        cursor.execute("INSERT INTO registrations (user_id, event_id, status) VALUES (%s, %s, 'pending')", (uid, event_id))
        mysql.connection.commit()
        flash('Pendaftaran berhasil! Menunggu persetujuan admin.', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')

    return redirect(url_for('student.browse_events'))

# ─────────────────────────────────
#  MY REGISTRATIONS
# ─────────────────────────────────
@student_bp.route('/registrations')
@login_required('mahasiswa')
def my_registrations():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    status_f = request.args.get('status', '')
    search = request.args.get('search', '')

    query = """SELECT r.*, e.title, e.date, e.end_date, e.location, e.poster, e.category
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s"""
    params = [uid]

    if status_f:
        query += " AND r.status=%s"
        params.append(status_f)
    if search:
        query += " AND e.title LIKE %s"
        params.append(f'%{search}%')

    query += " ORDER BY r.registered_at DESC"
    cursor.execute(query, tuple(params))
    registrations = cursor.fetchall()

    return render_template('student/my_registrations.html', registrations=registrations,
        status_filter=status_f, search=search, get_event_status=get_event_status)

# ─────────────────────────────────
#  CANCEL REGISTRATION
# ─────────────────────────────────
@student_bp.route('/registration/cancel/<int:reg_id>')
@login_required('mahasiswa')
def cancel_registration(reg_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    cursor.execute("SELECT r.*, e.date FROM registrations r JOIN events e ON r.event_id=e.id WHERE r.id=%s AND r.user_id=%s", (reg_id, uid))
    reg = cursor.fetchone()
    if not reg:
        flash('Registrasi tidak ditemukan!', 'danger')
        return redirect(url_for('student.my_registrations'))

    if reg['date'] <= datetime.now():
        flash('Tidak bisa membatalkan, event sudah dimulai!', 'warning')
        return redirect(url_for('student.my_registrations'))

    cursor.execute("UPDATE registrations SET status='cancelled' WHERE id=%s AND user_id=%s", (reg_id, uid))
    mysql.connection.commit()
    flash('Pendaftaran dibatalkan.', 'success')
    return redirect(url_for('student.my_registrations'))

# ─────────────────────────────────
#  MY TICKETS
# ─────────────────────────────────
@student_bp.route('/tickets')
@login_required('mahasiswa')
def my_tickets():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    cursor.execute("""SELECT r.id as reg_id, r.registered_at, e.title, e.date, e.end_date, e.location, e.poster,
        u.name as participant_name, u.email
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        JOIN users u ON r.user_id=u.id
        WHERE r.user_id=%s AND r.status='approved'
        ORDER BY e.date ASC""", (uid,))
    tickets = cursor.fetchall()

    return render_template('student/my_tickets.html', tickets=tickets, get_event_status=get_event_status)

@student_bp.route('/ticket/qr/<int:reg_id>')
@login_required('mahasiswa')
def ticket_qr(reg_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""SELECT r.id as reg_id, r.event_id, e.title, e.date, e.location,
        u.name as participant_name, u.email
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        JOIN users u ON r.user_id=u.id
        WHERE r.id=%s AND r.user_id=%s AND r.status='approved'""", (reg_id, session['user_id']))
    ticket = cursor.fetchone()
    if not ticket:
        flash('Tiket tidak ditemukan!', 'danger')
        return redirect(url_for('student.my_tickets'))

    import qrcode, json
    qr_data = json.dumps({
        "system": "UMC Event Management",
        "type": "EVENT_TICKET",
        "registration_id": ticket['reg_id'],
        "event_id": ticket['event_id'],
        "event": ticket['title'],
        "date": ticket['date'].strftime('%Y-%m-%d %H:%M') if ticket['date'] else '',
        "location": ticket['location'],
        "participant": ticket['participant_name'],
        "email": ticket['email']
    }, ensure_ascii=False)

    qr = qrcode.QRCode(version=4, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png')

# ─────────────────────────────────
#  ATTENDANCE HISTORY
# ─────────────────────────────────
@student_bp.route('/attendance')
@login_required('mahasiswa')
def attendance_history():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # All approved events with attendance status
    cursor.execute("""SELECT e.title, e.date, e.location,
        a.checkin_time, CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END as is_attended
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        LEFT JOIN attendance a ON a.registration_id=r.id
        WHERE r.user_id=%s AND r.status='approved' AND e.date <= NOW()
        ORDER BY e.date DESC""", (uid,))
    history = cursor.fetchall()

    total = len(history)
    attended = sum(1 for h in history if h['is_attended'])
    pct = round(attended / total * 100, 1) if total > 0 else 0

    return render_template('student/attendance_history.html', history=history,
        total=total, attended=attended, pct=pct)

# ─────────────────────────────────
#  NOTIFICATIONS
# ─────────────────────────────────
@student_bp.route('/notifications')
@login_required('mahasiswa')
def student_notifications():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    cursor.execute("""SELECT n.* FROM notifications n
        WHERE n.user_id=%s OR n.user_id IS NULL
        ORDER BY n.created_at DESC LIMIT 50""", (uid,))
    notifications = cursor.fetchall()

    return render_template('student/notifications.html', notifications=notifications)

@student_bp.route('/notifications/read/<int:nid>')
@login_required('mahasiswa')
def mark_notification_read(nid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("UPDATE notifications SET is_read=1 WHERE id=%s", (nid,))
    mysql.connection.commit()
    return redirect(url_for('student.student_notifications'))

# ─────────────────────────────────
#  FEEDBACK & RATING
# ─────────────────────────────────
@student_bp.route('/feedback')
@login_required('mahasiswa')
def feedback_list():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # Events that student attended and can give feedback (finished + attended)
    cursor.execute("""SELECT e.id, e.title, e.date, e.poster,
        f.id as feedback_id, f.rating, f.comment, f.created_at as feedback_date
        FROM registrations r
        JOIN events e ON r.event_id=e.id
        JOIN attendance a ON a.registration_id=r.id
        LEFT JOIN event_feedback f ON f.event_id=e.id AND f.user_id=%s
        WHERE r.user_id=%s AND r.status='approved' AND e.date <= NOW()
        ORDER BY e.date DESC""", (uid, uid))
    events = cursor.fetchall()

    return render_template('student/feedback.html', events=events)

@student_bp.route('/feedback/give/<int:event_id>', methods=['GET', 'POST'])
@login_required('mahasiswa')
def give_feedback(event_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    # Verify eligibility
    cursor.execute("""SELECT r.id FROM registrations r
        JOIN events e ON r.event_id=e.id
        JOIN attendance a ON a.registration_id=r.id
        WHERE r.user_id=%s AND r.event_id=%s AND r.status='approved' AND e.date <= NOW()""", (uid, event_id))
    if not cursor.fetchone():
        flash('Anda tidak bisa memberi feedback untuk event ini!', 'danger')
        return redirect(url_for('student.feedback_list'))

    # Check existing
    cursor.execute("SELECT * FROM event_feedback WHERE user_id=%s AND event_id=%s", (uid, event_id))
    existing = cursor.fetchone()

    cursor.execute("SELECT * FROM events WHERE id=%s", (event_id,))
    event = cursor.fetchone()

    if request.method == 'POST':
        rating = int(request.form.get('rating', 5))
        comment = request.form.get('comment', '')
        rating = max(1, min(5, rating))

        if existing:
            cursor.execute("UPDATE event_feedback SET rating=%s, comment=%s WHERE id=%s", (rating, comment, existing['id']))
        else:
            cursor.execute("INSERT INTO event_feedback (event_id, user_id, rating, comment) VALUES (%s, %s, %s, %s)",
                (event_id, uid, rating, comment))
        mysql.connection.commit()
        flash('Feedback berhasil disimpan!', 'success')
        return redirect(url_for('student.feedback_list'))

    return render_template('student/give_feedback.html', event=event, existing=existing)

# ─────────────────────────────────
#  EVENT DETAIL (Public View)
# ─────────────────────────────────
@student_bp.route('/event/<int:event_id>')
@login_required('mahasiswa')
def event_detail(event_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    cursor.execute("SELECT e.*, ec.name as cat_name FROM events e LEFT JOIN event_categories ec ON e.category=ec.id WHERE e.id=%s", (event_id,))
    event = cursor.fetchone()
    if not event:
        flash('Event tidak ditemukan!', 'danger')
        return redirect(url_for('student.browse_events'))

    # Check if registered
    cursor.execute("SELECT * FROM registrations WHERE user_id=%s AND event_id=%s AND status!='cancelled'", (uid, event_id))
    registration = cursor.fetchone()

    # Average rating
    cursor.execute("SELECT AVG(rating) as avg_rating, COUNT(*) as cnt FROM event_feedback WHERE event_id=%s", (event_id,))
    feedback_stats = cursor.fetchone()

    # Recent feedback
    cursor.execute("""SELECT f.*, u.name FROM event_feedback f
        JOIN users u ON f.user_id=u.id WHERE f.event_id=%s
        ORDER BY f.created_at DESC LIMIT 5""", (event_id,))
    feedbacks = cursor.fetchall()

    return render_template('student/event_detail.html', event=event, registration=registration,
        feedback_stats=feedback_stats, feedbacks=feedbacks, get_event_status=get_event_status)

# ─────────────────────────────────
#  PROFILE
# ─────────────────────────────────
@student_bp.route('/profile', methods=['GET', 'POST'])
@login_required('mahasiswa')
def profile():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    uid = session['user_id']

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        old_pw = request.form.get('old_password', '')
        new_pw = request.form.get('new_password', '')

        # Photo upload
        photo = request.files.get('photo')
        if photo and photo.filename:
            filename = secure_filename(photo.filename)
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'profile')
            os.makedirs(upload_path, exist_ok=True)
            photo.save(os.path.join(upload_path, filename))
            cursor.execute("UPDATE users SET name=%s, email=%s, photo=%s WHERE id=%s", (name, email, filename, uid))
            session['photo'] = filename
        else:
            cursor.execute("UPDATE users SET name=%s, email=%s WHERE id=%s", (name, email, uid))

        # Password change
        if old_pw and new_pw:
            cursor.execute("SELECT password FROM users WHERE id=%s", (uid,))
            user = cursor.fetchone()
            if bcrypt.check_password_hash(user['password'], old_pw):
                hashed = bcrypt.generate_password_hash(new_pw).decode('utf-8')
                cursor.execute("UPDATE users SET password=%s WHERE id=%s", (hashed, uid))
                flash('Password berhasil diubah!', 'success')
            else:
                flash('Password lama salah!', 'danger')

        mysql.connection.commit()
        session['name'] = name
        flash('Profil berhasil diupdate!', 'success')
        return redirect(url_for('student.profile'))

    cursor.execute("SELECT * FROM users WHERE id=%s", (uid,))
    user = cursor.fetchone()

    # Activity history
    cursor.execute("""SELECT 'Registrasi' as action, e.title as detail, r.registered_at as time
        FROM registrations r JOIN events e ON r.event_id=e.id
        WHERE r.user_id=%s
        UNION ALL
        SELECT 'Hadir' as action, e.title as detail, a.checkin_time as time
        FROM attendance a JOIN registrations r ON a.registration_id=r.id
        JOIN events e ON r.event_id=e.id WHERE r.user_id=%s
        ORDER BY time DESC LIMIT 10""", (uid, uid))
    activity = cursor.fetchall()

    return render_template('student/profile.html', user=user, activity=activity)
