"""
app.py - FIXED VERSION WITH CORRECT EMAIL IMPORTS
-Email service properly initialized
-All imports corrected
"""
from user_agents import parse
import requests
from flask import Flask, render_template, request, redirect, url_for, flash, make_response, session, send_from_directory, current_app
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_socketio import SocketIO
from models import (db, User, Student, PendingRequest, Teacher, Course, SessionLog, ProfileChangeLog,
                Registration, Assignment, AssignmentSubmission, AttendanceRecord, StudentMessage,
                CreditHourTracker, Announcement, CourseTeacher)
from forms import (LoginForm, StudentRegisterForm, TeacherRegisterForm, 
                  CourseForm, AssignmentForm, AnnouncementForm, StudentSettingsForm, GradingConfigForm,
                  TeacherSettingsForm)
from functions.ml_predictor import load_and_train_model, predict_score, generate_plots
from config import Config
from sqlalchemy.orm.attributes import flag_modified
from functions.dmc_generator import generate_dmc
from functions.announcement_handler import create_announcement, send_announcement_emails, get_student_announcements
from functions.grading_system import apply_grading_to_course
from functions.email_service import (
    init_mail,  # ⭐ YEH IMPORTANT HAI
    send_reset_email, 
    send_registration_email, 
    send_approval_email,
    generate_reset_token,
    verify_reset_token
)
from functions.ml_predictor import load_and_train_model, predict_score, generate_plots
from functions.security_manager import (
    check_ip_change, 
    log_session, 
    is_suspicious_login,
    send_suspicious_login_email
)

import pandas as pd
import json
import os
from datetime import datetime, timedelta, date
from functools import wraps
from werkzeug.utils import secure_filename

# ====================== APP SETUP ======================
app = Flask(__name__)
app.config.from_object(Config)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)

# ⭐ CORRECT EMAIL INITIALIZATION
init_mail(app)  # ✅ Yeh email_service.py se mail object initialize karega

# File upload settings
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc', 'zip'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Create upload directory
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'assignments'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'submissions'), exist_ok=True)

db.init_app(app)

socketio = SocketIO(app, cors_allowed_origins="*")

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Global ML resources
model = None
df_global = None
scaler = None
poly = None
plot1 = plot2 = plot3 = None

# ====================== HELPER FUNCTIONS ======================
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.template_filter('from_json')
def from_json_filter(value):
    try:
        if value:
            return json.loads(value)
        return {}
    except Exception as e:
        print(f"[JSON Filter Error] {e}")
        return {}

def load_ml_resources():
    """
    ✅ FIXED: Now loads model, scaler, poly, and df_global
    """
    global model, scaler, poly, df_global, plot1, plot2, plot3  # ⭐ Added poly
    
    if model is None:
        print("[ML] Loading enhanced model and generating plots...")
        try:
            # ⭐ CHANGED: Now unpacks 4 values (model, scaler, df_global, poly)
            model, scaler, df_global, poly = load_and_train_model()
            plot1, plot2, plot3 = generate_plots(df_global)
            print("[ML] ✅ Enhanced model ready!")
        except Exception as e:
            print(f"[ML] ⚠️ Error loading ML resources: {e}")
            import traceback
            traceback.print_exc()
            # Set defaults if ML fails
            model = None
            scaler = None
            poly = None  # ⭐ ADDED
            df_global = None
            plot1 = plot2 = plot3 = ""

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def send_notification(message):
    socketio.emit('new_request', {'message': message})

def get_user_theme():
    return request.cookies.get('theme', 'dark')

def get_user_language():
    return request.cookies.get('language', 'en')

def save_last_page():
    if current_user.is_authenticated:
        return request.cookies.get('last_page', '/')
    return '/'

def track_last_page(response):
    if current_user.is_authenticated and request.endpoint not in ['login', 'logout', 'static']:
        response.set_cookie('last_page', request.path, max_age=60*60*24*7,
                            httponly=False, secure=False, samesite='Lax')
    return response

def track_visit(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        resp = make_response(f(*args, **kwargs))
        return track_last_page(resp)
    return decorated_function

def track_session(user_id, ip_address, user_agent):
    """Track user login session with IP and device info"""
    try:
        # Log the session
        session_obj = log_session(user_id, ip_address, user_agent)
        
        # Check if IP changed
        ip_changed, old_ip, should_alert = check_ip_change(user_id, ip_address)
        
        # Check for suspicious patterns
        is_suspicious = is_suspicious_login(user_id, lookback_hours=1)
        
        # Update session if suspicious
        if is_suspicious and session_obj:
            session_obj.is_suspicious = True
            db.session.commit()
        
        # Send email alert if IP changed
        if should_alert or is_suspicious:
            user = User.query.get(user_id)
            email = None
            
            if user.role == 'student':
                student = Student.query.filter_by(user_id=user_id).first()
                email = student.email if student else None
            elif user.role == 'teacher':
                teacher = Teacher.query.filter_by(user_id=user_id).first()
                email = teacher.email if teacher else None
            
            if email:
                try:
                    send_suspicious_login_email(email, user.username, ip_address)
                    print(f"[Security] ✅ Alert sent to {email}")
                except Exception as e:
                    print(f"[Security] ⚠️ Email failed but login continues: {e}")
        
        return session_obj
    except Exception as e:
        print(f"[Security] ⚠️ Session tracking error: {e}")
        return None

# ====================== PREFERENCE ROUTES ======================
@app.route('/set-theme/<theme>')
def set_theme(theme):
    resp = make_response(redirect(request.referrer or '/'))
    resp.set_cookie('theme', theme, max_age=60*60*24*365,
                    httponly=False, secure=False, samesite='Lax')
    flash(f'Theme changed to {theme.capitalize()}!', 'success')
    return resp

@app.route('/set-language/<lang>')
def set_language(lang):
    resp = make_response(redirect(request.referrer or '/'))
    resp.set_cookie('language', lang, max_age=60*60*24*365,
                    httponly=False, secure=False, samesite='Lax')
    lang_name = "English" if lang == "en" else "اردو"
    flash(f'Language changed to {lang_name}!', 'success')
    return resp

# ====================== AUTO-LOGIN ======================
@app.before_request
def auto_login_from_cookie():
    if request.endpoint in ['login', 'register_student', 'register_teacher', 'static']:
        return
    
    if not current_user.is_authenticated:
        user_id = request.cookies.get('remember_user_id')
        user_token = request.cookies.get('remember_token')
        
        if user_id and user_token:
            user = User.query.get(int(user_id))
            if user and user_token == f"secure_token_{user.id}_{user.username}":
                login_user(user, remember=True)
                print(f"[Auto-login] ✅ User {user.username} authenticated")

@app.context_processor
def inject_preferences():
    return {
        'user_theme': get_user_theme(),
        'user_language': get_user_language(),
        'last_page': save_last_page()
    }

# ====================== DATABASE INITIALIZATION ======================
@app.before_request
def create_tables():
    if not hasattr(app, 'tables_created'):
        with app.app_context():
            db.create_all()
            
            if not User.query.filter_by(role='admin').first():
                admin = User(username='admin', role='admin', is_approved=True)
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                print("✅ Default admin created (username: admin, password: admin123)")
        
        app.tables_created = True

# ====================== MAIN ROUTES ======================
@app.route('/')
@track_visit
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif current_user.role == 'teacher' and current_user.is_approved:
            return redirect(url_for('teacher_dashboard'))
        elif current_user.role == 'student' and current_user.is_approved:
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))

def get_client_ip():
    """Get real client IP address"""
    if request.environ.get('HTTP_X_FORWARDED_FOR'):
        ip = request.environ['HTTP_X_FORWARDED_FOR'].split(',')[0].strip()
    elif request.environ.get('HTTP_X_REAL_IP'):
        ip = request.environ['HTTP_X_REAL_IP']
    else:
        ip = request.environ.get('REMOTE_ADDR', '127.0.0.1')
    return ip

@app.route('/admin/clear-sessions', methods=['POST'])
@login_required
def admin_clear_sessions():
    """Clear all old sessions - admin only"""
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    try:
        # Delete all session logs
        deleted_count = SessionLog.query.delete()
        db.session.commit()
        
        flash(f'✅ Cleared {deleted_count} session records! New logins will show clean device info.', 'success')
        print(f"[ADMIN] ✅ Cleared {deleted_count} session logs")
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Error: {str(e)}', 'danger')
        print(f"[ERROR] {e}")
    
    return redirect(url_for('admin_ip_tracking'))

def get_device_info():
    """Get CLEAN device information"""
    user_agent_string = request.headers.get('User-Agent', '')
    print(f"[RAW] {user_agent_string[:50]}...")  # Debug
    
    user_agent = parse(user_agent_string)
    device_parts = []
    
    # OS Detection
    os_family = user_agent.os.family
    os_version = user_agent.os.version_string or ""
    
    if os_family and os_family != 'Other':
        if 'Windows' in os_family:
            if 'NT 10.0' in os_version or 'NT 10' in os_version:
                os_info = "Windows 11"
            elif 'NT 6.3' in os_version:
                os_info = "Windows 8.1"
            elif 'NT 6.1' in os_version:
                os_info = "Windows 7"
            else:
                os_info = "Windows"
        elif 'Mac' in os_family:
            os_info = "macOS"
        elif 'Linux' in os_family or 'Ubuntu' in os_family:
            os_info = "Linux"
        elif 'Android' in os_family:
            os_info = "Android"
        elif 'iOS' in os_family:
            os_info = "iOS"
        else:
            os_info = os_family
        
        device_parts.append(os_info)
    
    # Browser Detection
    if user_agent.browser.family and user_agent.browser.family != 'Other':
        browser_info = user_agent.browser.family
        if user_agent.browser.version_string:
            version = user_agent.browser.version_string.split('.')[0]
            browser_info = f"{browser_info} {version}"
        device_parts.append(browser_info)
    
    # Device Type
    if user_agent.is_mobile:
        device_parts.append("Mobile")
    elif user_agent.is_tablet:
        device_parts.append("Tablet")
    elif user_agent.is_pc:
        device_parts.append("Desktop")
    
    result = " | ".join(device_parts) if device_parts else "Unknown Device"
    print(f"[CLEAN] {result}")  # Debug
    return result

def get_location_from_ip(ip_address):
    """Get approximate location from IP address"""
    try:
        # Skip for localhost/private IPs
        if ip_address in ['127.0.0.1', 'localhost', '::1'] or ip_address.startswith('192.168.'):
            return "Local Network"
        
        # Use free IP geolocation API
        response = requests.get(
            f'http://ip-api.com/json/{ip_address}',
            timeout=3
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('status') == 'success':
                location_parts = []
                if data.get('city'):
                    location_parts.append(data['city'])
                if data.get('regionName'):
                    location_parts.append(data['regionName'])
                if data.get('country'):
                    location_parts.append(data['country'])
                return ", ".join(location_parts) if location_parts else "Unknown"
    except Exception as e:
        print(f"[Location Error] {e}")
    
    return "Unknown"

def detect_suspicious_login(user_id, ip_address, device_info):
    """
    Detect suspicious login patterns
    Returns True if login seems suspicious
    """
    # Skip localhost checks
    if ip_address in ['127.0.0.1', 'localhost', '::1']:
        return False
    
    # Get user's recent sessions (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    recent_sessions = SessionLog.query.filter(
        SessionLog.user_id == user_id,
        SessionLog.login_time >= thirty_days_ago
    ).all()
    
    # First login - not suspicious
    if not recent_sessions:
        return False
    
    # Check for new IP
    known_ips = {session.ip_address for session in recent_sessions}
    is_new_ip = ip_address not in known_ips
    
    # Check for new device
    known_devices = {session.device_info for session in recent_sessions}
    is_new_device = device_info not in known_devices
    
    # Mark suspicious if BOTH IP and device are new
    return is_new_ip and is_new_device


# ==================== UPDATED LOGIN ROUTE ====================
# Apne existing login route ko is se replace kar dein

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        
        if user and user.check_password(form.password.data):
            if user.role == 'admin' or user.is_approved:
                login_user(user, remember=True)
                
                # ⭐ COLLECT SESSION INFORMATION
                ip_address = get_client_ip()
                device_info = get_device_info()
                location = get_location_from_ip(ip_address)
                
                # ⭐ DETECT SUSPICIOUS ACTIVITY
                is_suspicious = detect_suspicious_login(user.id, ip_address, device_info)
                
                # ⭐ CREATE SESSION LOG
                session_log = SessionLog(
                    user_id=user.id,
                    ip_address=ip_address,
                    device_info=device_info,
                    location=location,
                    is_suspicious=is_suspicious,
                    login_time=datetime.utcnow()
                )
                
                # Update user's last login
                user.last_login = datetime.utcnow()
                
                # Save to database
                db.session.add(session_log)
                db.session.commit()
                
                # ✅ FIXED: Get user email FIRST
                user_email = None
                if user.role == 'student':
                    student = Student.query.filter_by(user_id=user.id).first()
                    user_email = student.email if student else None
                elif user.role == 'teacher':
                    teacher = Teacher.query.filter_by(user_id=user.id).first()
                    user_email = teacher.email if teacher else None
                
                # ✅ FIXED: Use security_manager's function correctly
                if is_suspicious and user_email:
                    try:
                        from functions.security_manager import send_suspicious_login_email
                        send_suspicious_login_email(user_email, user.username, ip_address)
                        flash('⚠️ New device/location detected. Check your email for details.', 'warning')
                        print(f"[Security] ✅ Alert sent to {user_email}")
                    except Exception as e:
                        print(f"[Security] ⚠️ Email failed but login continues: {e}")
                
                resp = make_response(redirect(url_for('index')))
                
                if form.remember_me.data:
                    print(f"[Cookie] Remember Me enabled for {user.username}")
                    resp.set_cookie('remember_user_id', str(user.id),
                                    max_age=60*60*24*30, httponly=True,
                                    secure=False, samesite='Strict')
                    resp.set_cookie('remember_token',
                                    f"secure_token_{user.id}_{user.username}",
                                    max_age=60*60*24*30, httponly=True,
                                    secure=False, samesite='Strict')
                    flash('✅ You will be remembered for 30 days!', 'info')
                
                return resp
            else:
                flash('Your account is pending admin approval.', 'warning')
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    # Update logout time for current session
    last_session = SessionLog.query.filter_by(
        user_id=current_user.id
    ).order_by(SessionLog.login_time.desc()).first()
    
    if last_session and not last_session.logout_time:
        last_session.logout_time = datetime.utcnow()
        db.session.commit()
    
    logout_user()
    resp = make_response(redirect(url_for('login')))
    resp.set_cookie('remember_user_id', '', max_age=0)
    resp.set_cookie('remember_token', '', max_age=0)
    print("[Cookie] Authentication cookies cleared")
    flash('Logged out successfully', 'info')
    return resp

@app.template_filter('pakistan_time')
def pakistan_time_filter(dt):
    """
    Convert UTC datetime to Pakistan Time (UTC+5)
    Usage in template: {{ datetime_object | pakistan_time }}
    """
    if dt is None:
        return None
    
    # Pakistan is UTC+5
    pk_time = dt + timedelta(hours=5)
    return pk_time


@app.template_filter('from_json')
def from_json_filter(value):
    """
    Parse JSON string to Python dict
    Usage in template: {{ json_string | from_json }}
    """
    try:
        if value:
            return json.loads(value)
        return {}
    except Exception as e:
        print(f"[JSON Filter Error] {e}")
        return {}

# ====================== PASSWORD RESET ======================
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        
        if not email:
            flash('❌ Please enter your email address!', 'danger')
            return render_template("forgot_password.html")
        
        student = Student.query.filter_by(email=email).first()
        teacher = Teacher.query.filter_by(email=email).first()
        
        if student or teacher:
            user_id = student.user_id if student else teacher.user_id
            user = User.query.get(user_id)
            
            if user:
                token = generate_reset_token(email)
                reset_url = url_for('reset_password', token=token, _external=True)
                
                user_role = "Student" if student else "Teacher"
                print(f"[SMTP] Sending reset link to {email} ({user_role})")
                
                if send_reset_email(email, reset_url):
                    flash('✅ Password reset link sent! Check your inbox.', 'success')
                else:
                    flash('❌ Failed to send email. Try again later.', 'danger')
                    
                return render_template("forgot_password.html")
        
        flash('✅ If your email exists, you will receive a reset link.', 'info')
        return render_template("forgot_password.html")
    
    return render_template("forgot_password.html")

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    email = verify_reset_token(token, max_age=3600)
    
    if not email:
        flash('❌ Invalid or expired link! Request a new one.', 'danger')
        return redirect('/forgot-password')
    
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not password or not confirm_password:
            flash('❌ Fill all fields!', 'danger')
            return render_template("reset_password.html", token=token)
        
        if password != confirm_password:
            flash('❌ Passwords do not match!', 'danger')
            return render_template("reset_password.html", token=token)
        
        if len(password) < 6:
            flash('❌ Password must be at least 6 characters!', 'danger')
            return render_template("reset_password.html", token=token)
        
        student = Student.query.filter_by(email=email).first()
        teacher = Teacher.query.filter_by(email=email).first()
        
        if student or teacher:
            user_id = student.user_id if student else teacher.user_id
            user = User.query.get(user_id)
            
            if user:
                user.set_password(password)
                db.session.commit()
                
                resp = make_response(redirect('/login'))
                resp.set_cookie('remember_user_id', '', max_age=0)
                resp.set_cookie('remember_token', '', max_age=0)
                
                flash('✅ Password reset successful! Login now.', 'success')
                return resp
        
        flash('❌ User not found!', 'danger')
        return redirect('/login')
    
    return render_template("reset_password.html", token=token)

# ====================== REGISTRATION ======================
@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    form = StudentRegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.student_id.data).first():
            flash('Student ID already exists', 'danger')
            return redirect(url_for('register_student'))
        
        if Student.query.filter_by(email=form.email.data.lower()).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register_student'))
        
        user = User(username=form.student_id.data, role='student', is_approved=False)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()
        
        details = {
            'student_id': form.student_id.data,
            'email': form.email.data.lower(),
            'gender': form.gender.data,
            'parental_edu': form.parental_edu.data,
            'extracurricular': form.extracurricular.data,
            'current_semester': form.current_semester.data,  # Added this
            'section': form.section.data,
        }
        
        pending = PendingRequest(
            user_id=user.id,
            request_type='student_registration',
            student_details=json.dumps(details)
        )
        db.session.add(pending)
        db.session.commit()
        
        try:
            send_registration_email(form.email.data.lower(), form.student_id.data)
        except Exception as e:
            print(f"[Email Error] {e}")
        
        send_notification(f"New student: {form.student_id.data} ({form.email.data})")
        
        flash('Registration successful! Check your email for confirmation.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register_student.html', form=form)

@app.route('/register/teacher', methods=['GET', 'POST'])
def register_teacher():
    form = TeacherRegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register_teacher'))
        
        if Teacher.query.filter_by(email=form.email.data.lower()).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register_teacher'))
        
        user = User(username=form.username.data, role='teacher', is_approved=False)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()
        
        details = {
            'username': form.username.data,
            'email': form.email.data.lower(),
            'department': form.department.data,
            'designation': form.designation.data,
            'subjects': form.subjects.data
        }
        
        pending = PendingRequest(
            user_id=user.id,
            request_type='teacher_registration',
            teacher_details=json.dumps(details)
        )
        db.session.add(pending)
        db.session.commit()
        
        try:
            send_registration_email(form.email.data.lower(), form.username.data)
        except Exception as e:
            print(f"[Email Error] {e}")
        
        send_notification(f"New teacher: {form.username.data} ({form.email.data})")
        
        flash('Registration successful! Check your email for confirmation.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register_teacher.html', form=form)

# ====================== STUDENT ROUTES ======================
@app.route('/student/dashboard')
@login_required
@track_visit
def student_dashboard():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    
    if not student:
        flash('❌ Student profile not found! Please contact admin.', 'danger')
        logout_user()
        return redirect(url_for('login'))
    
    # ✅ CRITICAL FIX: Refresh to get latest CGPA/percentage from database
    db.session.refresh(student)
    
    all_courses = Course.query.all()
    registrations = Registration.query.filter_by(student_id=student.id).all()
    
    course_ids = [reg.course_id for reg in registrations]
    assignments = []
    if course_ids:
        assignments = Assignment.query.filter(
            Assignment.course_id.in_(course_ids)
        ).order_by(Assignment.due_date.desc()).all()
    
    submissions = AssignmentSubmission.query.filter_by(student_id=student.id).all()
    
    attendance_records = AttendanceRecord.query.filter_by(student_id=student.id).all()
    present_count = sum(1 for a in attendance_records if a.status == 'present')
    total_count = len(attendance_records)
    
    attendance_summary = None
    if total_count > 0:
        attendance_summary = {
            'present': present_count,
            'absent': total_count - present_count,
            'percentage': round((present_count / total_count) * 100, 2)
        }
    
    # ✅ FIX: Get only UNREPLIED messages (waiting for teacher reply)
    sent_messages = StudentMessage.query.filter_by(
        student_id=student.id,
        is_replied=False  # ⭐ YEH CHANGE - Only unreplied messages
    ).order_by(StudentMessage.created_at.desc()).all()
    
    return render_template('student/dashboard.html',
                         student=student,
                         all_courses=all_courses,
                         registrations=registrations,
                         assignments=assignments,
                         submissions=submissions,
                         attendance_summary=attendance_summary,
                         sent_messages=sent_messages) 

@app.before_request
def refresh_session():
    """Ensure we always get fresh data from database"""
    if request.endpoint not in ['static', 'login', 'register_student', 'register_teacher']:
        # Expire cached objects to force database read
        db.session.expire_all()

@app.route('/student/courses')
@login_required
@track_visit
def student_courses():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    # ✅ Refresh to get latest data
    db.session.refresh(student)
    
    all_courses = Course.query.filter_by(semester=student.current_semester).all()
    registrations = Registration.query.filter_by(student_id=student.id).all()
    
    # ✅ Calculate total credits for THIS semester
    tracker = CreditHourTracker.query.filter_by(
        student_id=student.id,
        semester=student.current_semester
    ).first()
    
    total_credits = tracker.total_credits if tracker else 0
    
    return render_template('student/student_courses.html',
                         student=student,
                         all_courses=all_courses,
                         registrations=registrations,
                         total_credits=total_credits)

@app.route('/student/register_course', methods=['POST'])
@login_required
def student_register_course():
    if current_user.role != 'student':
        flash('Only students can register for courses', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    course_id = request.form.get('course_id')
    course = Course.query.get_or_404(course_id)
    
    if course.semester != student.current_semester:
        flash(f'❌ This course is for Semester {course.semester}. You are in Semester {student.current_semester}!', 'danger')
        return redirect(url_for('student_courses'))
    
    existing = Registration.query.filter_by(
        student_id=student.id,
        course_id=course_id
    ).first()
    
    if existing:
        flash('You are already registered for this course!', 'warning')
        return redirect(url_for('student_courses'))
    
    # ✅ FIXED: Credit validation
    try:
        from functions.credit_validator import validate_credit_hours
        
        # This function returns (can_register, message)
        validation_result = validate_credit_hours(student.id, course.credit_hours)
        
        # ✅ PROPER UNPACKING
        if isinstance(validation_result, tuple) and len(validation_result) == 2:
            can_register, message = validation_result
        else:
            # Fallback if function returns something unexpected
            can_register = True
            message = "Credit validation passed"
        
        if not can_register:
            flash(f'❌ {message}', 'danger')
            return redirect(url_for('student_courses'))
            
    except ImportError:
        # If credit_validator doesn't exist, skip validation
        print("[Warning] credit_validator not found, skipping validation")
    except Exception as e:
        print(f"[Error] Credit validation failed: {e}")
        # Continue with registration even if validation fails
    
    # Check course capacity
    current_count = Registration.query.filter_by(
        course_id=course_id,
        status='active'
    ).count()
    
    if current_count >= course.max_capacity:
        flash('⚠️ Course is full! Cannot register.', 'danger')
        return redirect(url_for('student_courses'))
    
    # Create registration
    new_registration = Registration(
        student_id=student.id,
        course_id=course_id,
        enrolled_at=datetime.now(),
        status='active'
    )
    db.session.add(new_registration)
    
    # Update course enrollment
    course.current_enrolled = current_count + 1
    student.total_registered_credits = (student.total_registered_credits or 0) + course.credit_hours
    
    # Update credit tracker
    tracker = CreditHourTracker.query.filter_by(
        student_id=student.id,
        semester=student.current_semester
    ).first()
    
    if not tracker:
        tracker = CreditHourTracker(
            student_id=student.id,
            semester=student.current_semester,
            total_credits=course.credit_hours
        )
        db.session.add(tracker)
    else:
        tracker.total_credits += course.credit_hours
    
    db.session.commit()
    
    flash(f'✅ Successfully registered for {course.course_name}! ({course.credit_hours} credits)', 'success')
    return redirect(url_for('student_courses'))

@app.route('/student/announcements')
@login_required
def student_announcements():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    announcements = get_student_announcements(student.id)
    
    return render_template('student/announcements.html', 
                         student=student,
                         announcements=announcements)

@app.route('/student/assignments')
@login_required
@track_visit
def student_assignments():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    registrations = Registration.query.filter_by(student_id=student.id).all()
    course_ids = [reg.course_id for reg in registrations]
    
    assignments = []
    if course_ids:
        assignments = Assignment.query.filter(
            Assignment.course_id.in_(course_ids)
        ).order_by(Assignment.due_date.desc()).all()
    
    pk_now = datetime.utcnow() + timedelta(hours=5)
    
    return render_template('student/student_assignments.html',
                         student=student,
                         assignments=assignments,
                         pk_now=pk_now)

@app.route('/student/submit-assignment/<int:assignment_id>', methods=['POST'])
@login_required
def student_submit_assignment(assignment_id):
    if current_user.role != 'student' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    assignment = Assignment.query.get_or_404(assignment_id)
    
    existing = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id,
        student_id=student.id
    ).first()
    
    if existing:
        flash('You have already submitted this assignment!', 'warning')
        return redirect(url_for('student_assignments'))
    
    if 'submission_file' not in request.files:
        flash('No file uploaded!', 'danger')
        return redirect(url_for('student_assignments'))
    
    file = request.files['submission_file']
    
    if file.filename == '':
        flash('No file selected!', 'danger')
        return redirect(url_for('student_assignments'))
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{student.student_id}_{timestamp}_{filename}"
        file_path = os.path.join('uploads', 'submissions', filename)
        file.save(file_path)
        
        submission = AssignmentSubmission(
            assignment_id=assignment_id,
            student_id=student.id,
            file_path=file_path,
            status='submitted'
        )
        
        db.session.add(submission)
        db.session.commit()
        
        flash('✅ Assignment submitted successfully!', 'success')
    else:
        flash('Invalid file type! Only PDF, DOC, DOCX, and ZIP files are allowed.', 'danger')
    
    return redirect(url_for('student_assignments'))

@app.route('/uploads/<path:filename>')
@login_required
def serve_uploaded_file(filename):
    """Serve uploaded files"""
    uploads_dir = os.path.join(os.getcwd(), 'uploads')
    return send_from_directory(uploads_dir, filename)

@app.route('/student/grades')
@login_required
@track_visit
def student_grades():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    submissions = AssignmentSubmission.query.filter_by(student_id=student.id).all()
    
    for submission in submissions:
        if submission.submitted_at:
            submission.pk_submitted_at = submission.submitted_at + timedelta(hours=5)
    
    return render_template('student/student_grades.html',
                         student=student,
                         submissions=submissions)

@app.route('/student/attendance')
@login_required
@track_visit
def student_attendance():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    attendance_records = AttendanceRecord.query.filter_by(student_id=student.id).all()
    present_count = sum(1 for a in attendance_records if a.status == 'present')
    total_count = len(attendance_records)
    
    attendance_summary = None
    if total_count > 0:
        attendance_summary = {
            'present': present_count,
            'absent': total_count - present_count,
            'percentage': round((present_count / total_count) * 100, 2)
        }
    
    recent_attendance = AttendanceRecord.query.filter_by(
        student_id=student.id
    ).order_by(AttendanceRecord.date.desc()).limit(20).all()
    
    return render_template('student/student_attendance.html',
                         student=student,
                         attendance_summary=attendance_summary,
                         recent_attendance=recent_attendance)

@app.route('/student/settings', methods=['GET', 'POST'])
@login_required
def student_settings():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    form = StudentSettingsForm()
    
    if request.method == 'GET':
        form.email.data = student.email
        form.phone.data = student.phone
        form.current_semester.data = str(student.current_semester)
        form.section.data = student.section
        form.study_hours.data = student.study_hours
    
    if form.validate_on_submit():
        # Track changes for admin notification
        changes = []
        
        if student.email != form.email.data:
            changes.append(('email', student.email, form.email.data))
            student.email = form.email.data
        
        if student.current_semester != int(form.current_semester.data):
            changes.append(('current_semester', student.current_semester, int(form.current_semester.data)))
            student.current_semester = int(form.current_semester.data)
        
        if student.section != form.section.data:
            changes.append(('section', student.section, form.section.data))
            student.section = form.section.data
        
        # Log changes for admin
        for field, old_val, new_val in changes:
            log = ProfileChangeLog(
                user_id=current_user.id,
                changed_field=field,
                old_value=str(old_val),
                new_value=str(new_val)
            )
            db.session.add(log)
        
        db.session.commit()
        
        flash('✅ Profile updated successfully!', 'success')
        return redirect(url_for('student_dashboard'))
    
    return render_template('student/settings.html', form=form, student=student)


# ====================== STUDENT PREDICTION ROUTE ======================

@app.route('/student/prediction', methods=['GET', 'POST'])
@login_required
@track_visit
def student_prediction():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    prediction = None
    
    # ✅ CRITICAL FIX: Load ML resources with poly
    global model, scaler, poly, df_global, plot1, plot2, plot3  # ⭐ Added poly
    
    if model is None or scaler is None or poly is None or plot1 is None:
        try:
            print("[ML] Loading enhanced model and generating plots...")
            # ⭐ CHANGED: Now unpacks 4 values
            model, scaler, df_global, poly = load_and_train_model()
            plot1, plot2, plot3 = generate_plots(df_global)
            print("[ML] ✅ Model and plots ready!")
        except Exception as e:
            print(f"[ML ERROR] {e}")
            import traceback
            traceback.print_exc()
            flash('Error loading prediction system!', 'danger')
            return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        try:
            study_hours = float(request.form.get('study_hours', 3))
            attendance = float(request.form.get('attendance', 85))
            past_score = float(request.form.get('past_score', 75))
            
            # ⭐ CRITICAL: Pass model, scaler, AND poly
            prediction = predict_score(study_hours, attendance, past_score, model, scaler, poly)
            
            # Save to database
            student.study_hours = study_hours
            student.attendance = attendance
            student.past_scores = past_score
            db.session.commit()
            
            flash(f'✅ Predicted Score: {prediction:.1f}%', 'success')
            
        except Exception as e:
            print(f"[Prediction Error] {e}")
            import traceback
            traceback.print_exc()
            flash('Error calculating prediction!', 'danger')
    
    # ✅ CRITICAL: Pass plots to template
    return render_template('student/student_prediction.html',
                         student=student,
                         prediction=prediction,
                         plot1=plot1,
                         plot2=plot2,
                         plot3=plot3)

# ====================== STUDENT MESSAGE ROUTES ======================

# Message History Page
@app.route('/student/message_history')
@login_required
@track_visit
def student_message_history():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    # Get sent messages
    sent_messages = StudentMessage.query.filter_by(
        student_id=student.id
    ).order_by(StudentMessage.created_at.desc()).all()
    
    # ✅ Convert to Pakistan time (UTC+5)
    for msg in sent_messages:
        if msg.created_at:
            msg.pk_created_at = msg.created_at + timedelta(hours=5)
        if msg.replied_at:
            msg.pk_replied_at = msg.replied_at + timedelta(hours=5)
    
    # ✅ FIXED: Correct template path
    return render_template('student/message_history.html',
                         student=student,
                         sent_messages=sent_messages)


# ✅ Send Message Page - CORRECTED TEMPLATE PATH
@app.route('/student/messages', methods=['GET'])
@login_required
@track_visit
def student_send_message_page():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    # Get student's registrations
    registrations = Registration.query.filter_by(student_id=student.id).all()
    
    # ✅ BUILD TEACHERS LIST properly from CourseTeacher
    teachers_list = []
    seen_teachers = set()  # Avoid duplicates
    
    for reg in registrations:
        # Get all teachers for this course through CourseTeacher table
        course_teachers = CourseTeacher.query.filter_by(course_id=reg.course_id).all()
        
        for ct in course_teachers:
            teacher = ct.teacher
            # Avoid duplicate teachers
            if teacher.id not in seen_teachers:
                teachers_list.append({
                    'teacher_id': teacher.id,
                    'teacher_name': teacher.username,
                    'course_name': reg.course.course_name
                })
                seen_teachers.add(teacher.id)
    
    # ✅ FIXED: Correct template path
    return render_template('student/send_message.html',
                         student=student,
                         teachers_list=teachers_list)


# ✅ Send Message Action - POST handler
@app.route('/student/messages', methods=['POST'])
@login_required
def student_send_message():
    if current_user.role != 'student' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    teacher_id = request.form.get('teacher_id')
    subject = request.form.get('subject', '').strip()
    message_text = request.form.get('message', '').strip()
    
    if not teacher_id or not subject or not message_text:
        flash('Please fill all fields!', 'danger')
        return redirect(url_for('student_send_message_page'))
    
    teacher = Teacher.query.get(int(teacher_id))
    if not teacher:
        flash('Teacher not found!', 'danger')
        return redirect(url_for('student_send_message_page'))
    
    message = StudentMessage(
        student_id=student.id,
        teacher_id=teacher.id,
        subject=subject,
        message=message_text
    )
    
    db.session.add(message)
    db.session.commit()
    
    flash('✅ Message sent successfully!', 'success')
    return redirect(url_for('student_message_history'))

@app.route('/student/dmc')
@login_required
def student_dmc():
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    # ✅ Refresh student to get latest database values
    db.session.refresh(student)
    
    # Check if student has completed at least one semester
    if student.current_semester == 1:
        flash('DMC not available for 1st semester students. Complete your first semester first!', 'warning')
        return redirect(url_for('student_dashboard'))
    
    # Check if student has entered CGPA
    history = student.get_semester_history()
    if not history or len(history) == 0:
        flash('Please enter your CGPA first to generate DMC!', 'warning')
        return redirect(url_for('student_cgpa_history'))
    
    # ✅ Pass current datetime for certificate
    from datetime import datetime
    now = datetime.now()
    
    return render_template('student/dmc.html', 
                         student=student,
                         now=now)

# ====================== STUDENT CGPA ENTRY ROUTES ======================
# Add these routes to your app.py

@app.route('/student/enter-cgpa', methods=['GET', 'POST'])
@login_required
def student_enter_cgpa():
    """Student enters their previous semester CGPA"""
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    if student.current_semester == 1:
        flash('❌ You are in 1st semester. Complete it first to enter CGPA!', 'warning')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        try:
            cgpa = float(request.form.get('cgpa'))
            previous_semester = int(request.form.get('previous_semester'))
            
            if cgpa < 0 or cgpa > 4.0:
                flash('❌ CGPA must be between 0.0 and 4.0!', 'danger')
                return redirect(url_for('student_enter_cgpa'))
            
            if previous_semester >= student.current_semester:
                flash('❌ You can only enter CGPA for previous semesters!', 'danger')
                return redirect(url_for('student_enter_cgpa'))
            
            percentage = (cgpa / 4.0) * 100
            
            # ⭐ SAVE SEMESTER HISTORY (JSON)
            history = student.get_semester_history()
            history[str(previous_semester)] = {
                'cgpa': cgpa,
                'percentage': round(percentage, 2),
                'status': 'Pass' if percentage >= 60 else 'Fail'
            }
            student.set_semester_history(history)
            
            # ⭐ CALCULATE CUMULATIVE CGPA (AVERAGE OF ALL SEMESTERS)
            all_cgpas = [data['cgpa'] for data in history.values()]
            cumulative_cgpa = sum(all_cgpas) / len(all_cgpas)
            cumulative_percentage = (cumulative_cgpa / 4.0) * 100
            
            # ⭐ UPDATE STUDENT RECORD WITH CUMULATIVE VALUES
            student.cgpa = round(cumulative_cgpa, 2)
            student.final_score = round(cumulative_percentage, 2)
            student.cumulative_percentage = round(cumulative_percentage, 2)  # ✅ NEW FIELD
            student.pass_fail = 'Pass' if cumulative_percentage >= 60 else 'Fail'
            
            # ✅ Force SQLAlchemy to mark these fields as modified
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(student, 'semester_history')
            flag_modified(student, 'cgpa')
            flag_modified(student, 'final_score')
            flag_modified(student, 'cumulative_percentage')  # ✅ MARK NEW FIELD
            flag_modified(student, 'pass_fail')
            
            db.session.commit()
            
            # ✅ Verify the save
            db.session.refresh(student)
            print(f"[DEBUG] Saved - CGPA: {student.cgpa}, Final Score: {student.final_score}, Cumulative %: {student.cumulative_percentage}, Status: {student.pass_fail}")
            
            flash(f'✅ CGPA Saved! Your cumulative CGPA: {cumulative_cgpa:.2f} ({cumulative_percentage:.2f}%)', 'success')
            return redirect(url_for('student_dashboard'))
            
        except ValueError:
            flash('❌ Invalid input! Please enter valid numbers.', 'danger')
        except Exception as e:
            print(f"[Error] {e}")
            db.session.rollback()
            flash('❌ An error occurred. Please try again.', 'danger')
    
    return render_template('student/enter_cgpa.html', student=student)

@app.route('/student/cgpa-history')
@login_required
def student_cgpa_history():
    """View CGPA history for all previous semesters"""
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('login'))
    
    # ✅ CRITICAL FIX: Refresh student to get latest database values
    db.session.refresh(student)
    
    # Get semester history WITHOUT modifying student record
    history = student.get_semester_history()
    
    # Sort by semester
    sorted_history = sorted(history.items(), key=lambda x: int(x[0]))
    
    return render_template('student/cgpa_history.html', 
                         student=student,
                         history=sorted_history)

@app.route('/student/update-cgpa/<int:semester>', methods=['POST'])
@login_required
def student_update_cgpa(semester):
    """Update CGPA for a specific semester"""
    if current_user.role != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    
    try:
        new_cgpa = float(request.form.get('cgpa'))
        
        if new_cgpa < 0 or new_cgpa > 4.0:
            flash('❌ CGPA must be between 0.0 and 4.0!', 'danger')
            return redirect(url_for('student_cgpa_history'))
        
        percentage = (new_cgpa / 4.0) * 100
        
        # Update history
        history = student.get_semester_history()
        history[str(semester)] = {
            'cgpa': new_cgpa,
            'percentage': round(percentage, 2),
            'status': 'Pass' if percentage >= 60 else 'Fail'
        }
        student.set_semester_history(history)
        
        # ⭐ RECALCULATE CUMULATIVE CGPA
        all_cgpas = [data['cgpa'] for data in history.values()]
        cumulative_cgpa = sum(all_cgpas) / len(all_cgpas)
        cumulative_percentage = (cumulative_cgpa / 4.0) * 100
        
        # ⭐ UPDATE STUDENT RECORD
        student.cgpa = round(cumulative_cgpa, 2)
        student.final_score = round(cumulative_percentage, 2)
        student.cumulative_percentage = round(cumulative_percentage, 2)  # ✅ NEW FIELD
        student.pass_fail = 'Pass' if cumulative_percentage >= 60 else 'Fail'
        
        # ✅ Force SQLAlchemy to recognize changes
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(student, 'semester_history')
        flag_modified(student, 'cgpa')
        flag_modified(student, 'final_score')
        flag_modified(student, 'cumulative_percentage')  # ✅ MARK NEW FIELD
        flag_modified(student, 'pass_fail')
        
        db.session.commit()
        
        # ✅ Verify
        db.session.refresh(student)
        print(f"[DEBUG] Updated - CGPA: {student.cgpa}, Final Score: {student.final_score}, Cumulative %: {student.cumulative_percentage}")
        
        flash(f'✅ Semester {semester} CGPA updated! Cumulative CGPA: {cumulative_cgpa:.2f}', 'success')
        
    except ValueError:
        flash('❌ Invalid CGPA value!', 'danger')
    except Exception as e:
        print(f"[Error] {e}")
        db.session.rollback()
        flash('❌ Update failed!', 'danger')
    
    return redirect(url_for('student_cgpa_history'))

# ====================== TEACHER ROUTES ======================
@app.route('/teacher/messages')
@login_required
@track_visit
def teacher_messages():
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    messages = StudentMessage.query.filter_by(
        teacher_id=teacher.id
    ).order_by(StudentMessage.created_at.desc()).all()
    
    # FIXED: Use is_read instead of is_replied for unread count
    unread_count = sum(1 for msg in messages if not msg.is_read)
    
    return render_template('teacher/messages.html',
                         messages=messages,
                         unread_count=unread_count)

@app.route('/teacher/message/<int:message_id>/reply', methods=['POST'])
@login_required
def teacher_reply_message(message_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    message = StudentMessage.query.filter_by(
        id=message_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    reply_text = request.form.get('reply', '').strip()
    
    if not reply_text:
        flash('Please write a reply!', 'danger')
        return redirect(url_for('teacher_messages'))
    
    message.reply = reply_text
    message.is_replied = True
    message.is_read = True  # Mark as read when replying
    message.replied_at = datetime.utcnow()  # FIXED: Use utcnow() not timezone.utcnow()
    
    db.session.commit()
    
    flash('Reply sent successfully!', 'success')
    return redirect(url_for('teacher_messages'))

@app.route('/teacher/message/<int:message_id>/mark-read', methods=['POST'])
@login_required
def teacher_mark_message_read(message_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    message = StudentMessage.query.filter_by(
        id=message_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    message.is_read = True
    db.session.commit()
    
    return redirect(url_for('teacher_messages'))

@app.route('/teacher/dashboard')
@login_required
@track_visit
def teacher_dashboard():
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    # Get courses through CourseTeacher relationship
    course_assignments = CourseTeacher.query.filter_by(teacher_id=teacher.id).all()
    courses = [ca.course for ca in course_assignments]
    
    all_students = []
    for course in courses:
        registrations = Registration.query.filter_by(
            course_id=course.id, 
            status='active'
        ).all()
        
        for reg in registrations:
            student = reg.student
            
            # ✅ CALCULATE ACTUAL ATTENDANCE FROM ATTENDANCE RECORDS FOR THIS COURSE
            attendance_records = AttendanceRecord.query.filter_by(
                student_id=student.id,
                course_id=course.id
            ).all()
            
            if attendance_records:
                present_count = sum(1 for a in attendance_records if a.status == 'present')
                total_count = len(attendance_records)
                actual_attendance = round((present_count / total_count) * 100, 1)
            else:
                # If no attendance marked yet, show 100.0 (not 0)
                actual_attendance = 100.0
            
            # UPDATE STUDENT ATTENDANCE TO ACTUAL VALUE
            student.attendance = actual_attendance
            
            # Calculate predicted score
            load_ml_resources()
            predicted = predict_score(
                student.study_hours,
                student.attendance,  # Now using actual attendance
                student.past_scores,
                model,
                scaler,
                poly
            )
            student.final_score = int(predicted)
            student.pass_fail = 'Pass' if predicted >= 60 else 'Fail'
            
            # ✅ CRITICAL: Only add student once (avoid duplicates)
            if student not in all_students:
                all_students.append(student)
    
    db.session.commit()
    
    low_att = []
    for s in all_students:
        # Check if attendance records exist for this student
        has_records = AttendanceRecord.query.filter_by(student_id=s.id).first() is not None
        
        # Only add to low attendance if:
        # 1. Attendance records exist
        # 2. Attendance is below 75%
        if has_records and s.attendance < 75:
            low_att.append(s)
    
    at_risk = [s for s in all_students if s.final_score < 60]
    
    # Count unread messages properly
    unread_messages = StudentMessage.query.filter_by(
        teacher_id=teacher.id,
        is_read=False
    ).count()
    
    return render_template('teacher/dashboard.html', 
                         teacher=teacher,
                         courses=courses,
                         students=all_students,
                         low_att=low_att, 
                         at_risk=at_risk,
                         unread_messages=unread_messages)

@app.route('/teacher/settings', methods=['GET', 'POST'])
@login_required
def teacher_settings():
    if current_user.role != 'teacher':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    form = TeacherSettingsForm()
    
    if request.method == 'GET':
        form.email.data = teacher.email
        form.phone.data = teacher.phone
        form.department.data = teacher.department
        form.designation.data = teacher.designation
    
    if form.validate_on_submit():
        # Track changes
        changes = []
        
        if teacher.email != form.email.data:
            changes.append(('email', teacher.email, form.email.data))
            teacher.email = form.email.data
        
        if teacher.department != form.department.data:
            changes.append(('department', teacher.department, form.department.data))
            teacher.department = form.department.data
        
        # Log changes for admin
        for field, old_val, new_val in changes:
            log = ProfileChangeLog(
                user_id=current_user.id,
                changed_field=field,
                old_value=str(old_val) if old_val else '',
                new_value=str(new_val)
            )
            db.session.add(log)
        
        db.session.commit()
        
        flash('✅ Profile updated successfully!', 'success')
        return redirect(url_for('teacher_dashboard'))
    
    return render_template('teacher/settings.html', form=form, teacher=teacher)

# REPLACE existing teacher_create_course route (line ~871)

@app.route('/teacher/create-course', methods=['GET', 'POST'])
@login_required
def teacher_create_course():
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    form = CourseForm()
    
    if form.validate_on_submit():
        if Course.query.filter_by(course_code=form.course_code.data).first():
            flash('Course code already exists!', 'danger')
            return redirect(url_for('teacher_create_course'))
        
        course = Course(
            course_code=form.course_code.data,
            course_name=form.course_name.data,
            semester=int(form.semester.data),  # ⭐ ADD THIS
            credit_hours=form.credit_hours.data,  # ⭐ ADD THIS
            max_capacity=form.max_capacity.data,
            current_enrolled=0,
            description=form.description.data
        )
        
        db.session.add(course)
        db.session.flush()  # Get course ID
        
        # ⭐ CREATE COURSE-TEACHER MAPPING
        course_teacher = CourseTeacher(
            course_id=course.id,
            teacher_id=teacher.id,
            section='A',  # Default section
            max_students=form.max_capacity.data,
            current_students=0
        )
        db.session.add(course_teacher)
        
        db.session.commit()
        
        flash(f'✅ Course {form.course_code.data} (Sem {form.semester.data}, {form.credit_hours.data} credits) created!', 'success')
        return redirect(url_for('teacher_dashboard'))
    
    return render_template('teacher/create_course.html', form=form)

@app.route('/teacher/course/<int:course_id>')
@login_required
@track_visit
def teacher_course_detail(course_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    # ✅ FIXED: Check if teacher has access through CourseTeacher
    course_assignment = CourseTeacher.query.filter_by(
        course_id=course_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    course = course_assignment.course
    
    registrations = Registration.query.filter_by(
        course_id=course_id, 
        status='active'
    ).all()
    
    students = []
    for reg in registrations:
        student = reg.student
        
        # ✅ CALCULATE ACTUAL ATTENDANCE FROM ATTENDANCE RECORDS FOR THIS COURSE
        attendance_records = AttendanceRecord.query.filter_by(
            student_id=student.id,
            course_id=course_id  # Important: Only for THIS course
        ).all()
        
        if attendance_records:
            present_count = sum(1 for a in attendance_records if a.status == 'present')
            total_count = len(attendance_records)
            actual_attendance = round((present_count / total_count) * 100, 1)
        else:
            # ✅ If no attendance marked yet, show 0
            actual_attendance = 0.0
        
        # ✅ UPDATE STUDENT ATTENDANCE
        student.attendance = actual_attendance
        
        # Calculate predicted score with actual attendance
        load_ml_resources()
        predicted = predict_score(
            student.study_hours,
            student.attendance,
            student.past_scores,
            model,
            scaler,
            poly
        )
        student.final_score = int(predicted)
        student.pass_fail = 'Pass' if predicted >= 60 else 'Fail'
        
        students.append(student)
    
    db.session.commit()
    
    assignments = Assignment.query.filter_by(course_id=course_id).order_by(
        Assignment.due_date.desc()
    ).all()
    
    return render_template('teacher/course_detail.html',
                         course=course,
                         students=students,
                         assignments=assignments)

@app.route('/teacher/course/<int:course_id>/upload-assignment', methods=['GET', 'POST'])
@login_required
def teacher_upload_assignment(course_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    # ✅ FIXED: Check access through CourseTeacher
    course_assignment = CourseTeacher.query.filter_by(
        course_id=course_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    course = course_assignment.course
    
    form = AssignmentForm()
    
    if form.validate_on_submit():
        file_path = None
        
        if form.file.data:
            file = form.file.data
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{filename}"
                file_path = os.path.join('uploads', 'assignments', filename)
                file.save(file_path)
        
        assignment = Assignment(
            course_id=course_id,
            title=form.title.data,
            description=form.description.data,
            file_path=file_path,
            due_date=form.due_date.data,
            max_marks=form.max_marks.data
        )
        
        db.session.add(assignment)
        db.session.commit()
        
        flash('✅ Assignment uploaded successfully!', 'success')
        return redirect(url_for('teacher_course_detail', course_id=course_id))
    
    return render_template('teacher/upload_assignment.html', form=form, course=course)

@app.route('/teacher/assignment/<int:assignment_id>/submissions')
@login_required
@track_visit
def teacher_assignment_submissions(assignment_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    assignment = Assignment.query.get_or_404(assignment_id)
    
    # ✅ FIXED: Check access through CourseTeacher
    course_assignment = CourseTeacher.query.filter_by(
        course_id=assignment.course_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    course = course_assignment.course
    
    registrations = Registration.query.filter_by(
        course_id=course.id,
        status='active'
    ).all()
    
    submissions = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id
    ).all()
    
    submission_dict = {sub.student_id: sub for sub in submissions}
    
    students_data = []
    for reg in registrations:
        student = reg.student
        submission = submission_dict.get(student.id)
        students_data.append({
            'student': student,
            'submission': submission,
            'has_submitted': submission is not None
        })
    
    return render_template('teacher/assignment_submissions.html',
                         assignment=assignment,
                         course=course,
                         students_data=students_data)

@app.route('/teacher/grade-submission/<int:submission_id>', methods=['POST'])
@login_required
@track_visit
def teacher_grade_submission(submission_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    # Verify teacher has access to this assignment's course
    assignment = submission.assignment
    course_teacher = CourseTeacher.query.filter_by(
        course_id=assignment.course_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    # Get form data
    marks = request.form.get('marks')
    feedback = request.form.get('feedback', '')
    
    if not marks:
        flash('Marks are required!', 'danger')
        return redirect(url_for('teacher_assignment_submissions', assignment_id=assignment.id))
    
    try:
        marks = float(marks)
        if marks < 0 or marks > assignment.max_marks:
            flash(f'Marks must be between 0 and {assignment.max_marks}!', 'danger')
            return redirect(url_for('teacher_assignment_submissions', assignment_id=assignment.id))
    except ValueError:
        flash('Invalid marks value!', 'danger')
        return redirect(url_for('teacher_assignment_submissions', assignment_id=assignment.id))
    
    # Update submission
    submission.marks_obtained = marks
    submission.feedback = feedback
    submission.status = 'graded'
    
    db.session.commit()
    
    flash('✅ Submission graded successfully!', 'success')
    return redirect(url_for('teacher_assignment_submissions', assignment_id=assignment.id))

@app.route('/teacher/grading-config', methods=['GET', 'POST'])
@login_required
def teacher_grading_config():
    if current_user.role != 'teacher':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    form = GradingConfigForm()
    
    if request.method == 'GET':
        form.grading_method.data = teacher.grading_method
    
    if form.validate_on_submit():
        teacher.grading_method = form.grading_method.data
        
        if form.apply_to_all_courses.data:
            # Apply to all teacher's courses
            from models import Course, CourseTeacher
            
            course_assignments = CourseTeacher.query.filter_by(teacher_id=teacher.id).all()
            
            for assignment in course_assignments:
                course = Course.query.get(assignment.course_id)
                if course:
                    course.grading_policy = form.grading_method.data
                    course.passing_marks = form.passing_marks.data
        
        db.session.commit()
        
        flash(f'✅ Grading method set to {form.grading_method.data.upper()}!', 'success')
        return redirect(url_for('teacher_dashboard'))
    
    return render_template('teacher/grading_config.html', form=form, teacher=teacher)

@app.route('/teacher/announcements', methods=['GET', 'POST'])
@login_required
def teacher_announcements():
    """
    Teacher announcement creation route with improved error handling
    """
    # Access control
    if current_user.role != 'teacher':
        flash('❌ Access denied. Only teachers can create announcements.', 'error')
        return redirect(url_for('index'))
    
    # Get teacher record
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash('❌ Teacher profile not found.', 'error')
        return redirect(url_for('index'))
    
    form = AnnouncementForm()
    
    # Populate course choices dynamically
    try:
        from models import CourseTeacher
        course_assignments = CourseTeacher.query.filter_by(teacher_id=teacher.id).all()
        form.course_id.choices = [(0, 'Select Course')] + [
            (ca.course_id, f"{ca.course.course_code} - {ca.course.course_name}") 
            for ca in course_assignments
        ]
    except Exception as e:
        app.logger.error(f"Error loading courses: {str(e)}")
        form.course_id.choices = [(0, 'No courses available')]
    
    if form.validate_on_submit():
        try:
            # Validate course selection if target is 'course'
            if form.target_audience.data == 'course':
                if not form.course_id.data or form.course_id.data == 0:
                    flash('❌ Please select a course for course-specific announcement.', 'error')
                    return render_template('teacher/announcements.html', form=form, teacher=teacher)
            
            # Validate semester selection if target is 'semester'
            if form.target_audience.data == 'semester':
                if not form.semester.data:
                    flash('❌ Please select a semester for semester-specific announcement.', 'error')
                    return render_template('teacher/announcements.html', form=form, teacher=teacher)
            
            # ✅ FIXED: Use announcement_handler to create announcement
            from functions.announcement_handler import create_announcement, send_announcement_emails
            
            announcement = create_announcement(
                creator_id=current_user.id,
                creator_type='teacher',
                title=form.title.data.strip(),
                content=form.content.data.strip(),
                target_audience=form.target_audience.data,
                course_id=form.course_id.data if form.target_audience.data == 'course' and form.course_id.data != 0 else None,
                semester=int(form.semester.data) if form.target_audience.data == 'semester' and form.semester.data else None,
                is_result_announcement=form.is_result_announcement.data,
                priority=form.priority.data
            )
            
            if not announcement:
                flash('❌ Error creating announcement. Please try again.', 'error')
                return render_template('teacher/announcements.html', form=form, teacher=teacher)
            
            # ✅ FIXED: Send email notifications with app context
            if form.send_email.data:
                try:
                    # Use threading for background email sending WITH app context
                    from threading import Thread
                    
                    def send_emails_with_context(app, announcement_id):
                        """Send emails within Flask app context"""
                        with app.app_context():
                            send_announcement_emails(announcement_id)
                    
                    email_thread = Thread(
                        target=send_emails_with_context,
                        args=(app, announcement.id)
                    )
                    email_thread.daemon = True
                    email_thread.start()
                    
                    flash('✅ Announcement posted successfully! Email notifications are being sent.', 'success')
                except Exception as email_error:
                    app.logger.error(f"Error sending emails: {str(email_error)}")
                    flash('✅ Announcement posted successfully! (Email notification failed)', 'success')
            else:
                flash('✅ Announcement posted successfully!', 'success')
            
            # Log the activity
            app.logger.info(f"Teacher {teacher.username} created announcement: {announcement.title}")
            
            return redirect(url_for('teacher_dashboard'))
            
        except ValueError as ve:
            db.session.rollback()
            flash(f'❌ Invalid data: {str(ve)}', 'error')
            app.logger.error(f"Validation error in announcement creation: {str(ve)}")
        except Exception as e:
            db.session.rollback()
            flash(f'❌ Error creating announcement: {str(e)}', 'error')
            app.logger.error(f"Error creating announcement: {str(e)}")
    
    # Display form validation errors
    elif form.errors:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'❌ {field.replace("_", " ").title()}: {error}', 'error')
    
    return render_template('teacher/announcements.html', form=form, teacher=teacher)


# Optional: View all announcements route
@app.route('/teacher/announcements/list')
@login_required
def teacher_view_announcements():
    """
    View all announcements created by the teacher
    """
    if current_user.role != 'teacher':
        flash('❌ Access denied.', 'error')
        return redirect(url_for('index'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash('❌ Teacher profile not found.', 'error')
        return redirect(url_for('index'))
    
    try:
        from models import Announcement
        # Get all announcements created by this teacher
        announcements = Announcement.query.filter_by(
            creator_id=current_user.id,
            creator_type='teacher'
        ).order_by(Announcement.created_at.desc()).all()
        
        return render_template('teacher/announcements_list.html', 
                             announcements=announcements, 
                             teacher=teacher)
    except Exception as e:
        app.logger.error(f"Error loading announcements: {str(e)}")
        flash('❌ Error loading announcements.', 'error')
        return redirect(url_for('teacher_dashboard'))


# Optional: Delete announcement route
@app.route('/teacher/announcements/delete/<int:announcement_id>', methods=['POST'])
@login_required
def teacher_delete_announcement(announcement_id):
    """
    Delete an announcement
    """
    if current_user.role != 'teacher':
        flash('❌ Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        from models import Announcement
        announcement = Announcement.query.get_or_404(announcement_id)
        
        # Check if the teacher owns this announcement
        if announcement.creator_id != current_user.id:
            flash('❌ You can only delete your own announcements.', 'error')
            return redirect(url_for('teacher_view_announcements'))
        
        db.session.delete(announcement)
        db.session.commit()
        
        flash('✅ Announcement deleted successfully!', 'success')
        app.logger.info(f"Announcement {announcement_id} deleted by user {current_user.id}")
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Error deleting announcement: {str(e)}")
        flash('❌ Error deleting announcement.', 'error')
    
    return redirect(url_for('teacher_view_announcements'))

@app.route('/teacher/course/<int:course_id>/attendance', methods=['GET', 'POST'])
@login_required
def teacher_mark_attendance(course_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    # ✅ FIXED: Check access through CourseTeacher
    course_assignment = CourseTeacher.query.filter_by(
        course_id=course_id,
        teacher_id=teacher.id
    ).first_or_404()
    
    course = course_assignment.course
    
    registrations = Registration.query.filter_by(
        course_id=course_id,
        status='active'
    ).all()
    
    students = [reg.student for reg in registrations]
    
    if request.method == 'POST':
        attendance_date = request.form.get('attendance_date')
        
        if not attendance_date:
            flash('Please select a date!', 'danger')
            return redirect(url_for('teacher_mark_attendance', course_id=course_id))
        
        attendance_date = datetime.strptime(attendance_date, '%Y-%m-%d').date()
        
        existing = AttendanceRecord.query.filter_by(
            course_id=course_id,
            date=attendance_date
        ).first()
        
        if existing:
            flash('Attendance already marked for this date!', 'warning')
            return redirect(url_for('teacher_mark_attendance', course_id=course_id))
        
        for student in students:
            status = request.form.get(f'attendance_{student.id}', 'absent')
            
            record = AttendanceRecord(
                course_id=course_id,
                student_id=student.id,
                date=attendance_date,
                status=status
            )
            db.session.add(record)
        
        db.session.commit()
        flash('✅ Attendance marked successfully!', 'success')
        return redirect(url_for('teacher_course_detail', course_id=course_id))
    
    today = date.today().strftime('%Y-%m-%d')
    
    return render_template('teacher/mark_attendance.html',
                         course=course,
                         students=students,
                         today=today)

@app.route('/teacher/course/<int:course_id>/attendance-history')
@login_required
@track_visit
def teacher_attendance_history(course_id):
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    
    # ✅ FIX: CourseTeacher relationship use karo
    course_teacher = CourseTeacher.query.filter_by(
        course_id=course_id,
        teacher_id=teacher.id
    ).first()
    
    if not course_teacher:
        flash('Access denied - This course is not assigned to you', 'danger')
        return redirect(url_for('teacher_dashboard'))
    
    # Ab course get karo
    course = Course.query.get_or_404(course_id)
    
    # Attendance records get karo
    records = AttendanceRecord.query.filter_by(course_id=course_id).order_by(
        AttendanceRecord.date.desc()
    ).all()
    
    # Group by date
    attendance_by_date = {}
    for record in records:
        date_str = record.date.strftime('%Y-%m-%d')
        if date_str not in attendance_by_date:
            attendance_by_date[date_str] = []
        attendance_by_date[date_str].append(record)
    
    return render_template('teacher/attendance_history.html',
                         course=course,
                         attendance_by_date=attendance_by_date)

@app.route('/teacher/analytics')
@login_required
@track_visit
def teacher_analytics():
    if current_user.role != 'teacher' or not current_user.is_approved:
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    load_ml_resources()
    
    return render_template('teacher_analytics.html', 
                         plot1=plot1, plot2=plot2, plot3=plot3)

# ====================== ADMIN ROUTES ======================
@app.route('/admin/dashboard')
@login_required
@track_visit
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    load_ml_resources()
    
    # ✅ Get only approved students
    all_students = Student.query.join(User).filter(User.is_approved == True).all()
    all_teachers = Teacher.query.join(User).filter(User.is_approved == True).all()
    
    passed_count = 0
    failed_count = 0
    
    for student in all_students:
        # ✅ Refresh to get latest database values
        db.session.refresh(student)
        
        # ✅ CHANGED: Use cumulative_percentage instead of predicted score
        if student.current_semester == 1:
            # 1st semester students are "Pending", not counted as Pass or Fail
            continue
        elif student.cumulative_percentage is not None and student.cumulative_percentage > 0:
            # ✅ Count based on cumulative percentage
            if student.cumulative_percentage >= 60:
                passed_count += 1
            else:
                failed_count += 1
        else:
            # Student hasn't entered CGPA yet - don't count
            continue
    
    pending_count = PendingRequest.query.count()
    
    return render_template('admin/dashboard.html', 
                         total=len(all_students),
                         total_teachers=len(all_teachers),
                         passed=passed_count,
                         failed=failed_count,
                         pending=pending_count,
                         plot1=plot1, plot2=plot2, plot3=plot3)

@app.route('/admin/teachers')
@login_required
@track_visit
def admin_teachers():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    search_query = request.args.get('search', '').strip()
    
    if search_query:
        teachers = Teacher.query.filter(
            (Teacher.username.ilike(f'%{search_query}%')) |
            (Teacher.email.ilike(f'%{search_query}%'))
        ).all()
        
        if not teachers:
            flash(f'No teacher found matching: {search_query}', 'warning')
    else:
        teachers = Teacher.query.all()
    
    # ✅ ADD: Process teaching subjects for each teacher
    for teacher in teachers:
        # Get all courses taught by this teacher through CourseTeacher
        course_assignments = CourseTeacher.query.filter_by(teacher_id=teacher.id).all()
        
        # Extract unique course names
        teaching_courses = []
        for assignment in course_assignments:
            course_name = assignment.course.course_name
            if course_name not in teaching_courses:
                teaching_courses.append(course_name)
        
        # Store as comma-separated string for display
        if teaching_courses:
            teacher.teaching_subjects = ', '.join(teaching_courses)
        elif teacher.subjects:
            # Fallback to registration subjects if no courses created yet
            teacher.teaching_subjects = teacher.subjects
        else:
            teacher.teaching_subjects = None
    
    return render_template('admin/teachers.html', 
                         teachers=teachers, 
                         search_query=search_query)

@app.route('/admin/delete-teacher/<int:teacher_id>', methods=['POST'])
@login_required
def delete_teacher(teacher_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    try:
        teacher = Teacher.query.get_or_404(teacher_id)
        teacher_name = teacher.username
        
        user = User.query.get(teacher.user_id)
        
        db.session.delete(teacher)
        
        if user:
            db.session.delete(user)
        
        db.session.commit()
        
        print(f"[ADMIN] ✅ Deleted teacher: {teacher_name}")
        flash(f'Teacher {teacher_name} deleted successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] Delete failed: {str(e)}")
        flash('Error deleting teacher. Please try again.', 'danger')
    
    return redirect(url_for('admin_teachers'))

@app.route('/admin/students')
@login_required
def admin_students():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    from functions.data_sorter import sort_students_by_id
    
    # ✅ CRITICAL FIX: Expire session cache to get fresh data from database
    db.session.expire_all()
    
    # Get filters
    semester = request.args.get('semester')
    section = request.args.get('section')
    performance = request.args.get('performance')
    search_query = request.args.get('search', '').strip()
    
    # Base query
    query = Student.query.filter_by(is_active=True)
    
    # Apply filters
    if semester:
        query = query.filter_by(current_semester=int(semester))
    
    if section:
        query = query.filter_by(section=section)
    
    if search_query:
        query = query.filter(Student.student_id.ilike(f'%{search_query}%'))
    
    students = query.all()
    
    # ✅ Sort by ID using DSA algorithm
    students = sort_students_by_id(students)
    
    # ✅ Display logic (NO modifications to database)
    for student in students:
        # Refresh student object from database to get latest data
        db.session.refresh(student)
        
        if student.current_semester == 1:
            # ✅ 1st semester students always show "Pending"
            display_score = None
            display_status = 'Pending'
        else:
            # ✅ For semester 2+, show cumulative percentage from database
            if student.cumulative_percentage is not None and student.cumulative_percentage > 0:
                display_score = student.cumulative_percentage  # ✅ CHANGED FROM final_score
                display_status = 'Pass' if student.cumulative_percentage >= 60 else 'Fail'
            else:
                display_score = None
                display_status = 'Not Entered'
        
        # Store for display only (not saving to DB)
        student.display_score = display_score
        student.display_status = display_status
    
    # Filter by performance if requested
    if performance == 'pass':
        students = [s for s in students if s.display_status == 'Pass']
    elif performance == 'fail':
        students = [s for s in students if s.display_status == 'Fail']
    elif performance == 'pending':
        students = [s for s in students if s.display_status in ['Pending', 'Not Entered']]
    
    return render_template('admin/students.html', 
                         students=students,
                         semester=semester,
                         section=section,
                         performance=performance,
                         search_query=search_query)

@app.route('/admin/pending')
@login_required
@track_visit
def admin_pending():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    requests = PendingRequest.query.order_by(PendingRequest.requested_at.desc()).all()
    
    return render_template('admin/pending.html', requests=requests)

@app.route('/admin/ip-tracking')
@login_required
def admin_ip_tracking():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Get recent sessions (last 100)
    sessions = SessionLog.query.order_by(
        SessionLog.login_time.desc()
    ).limit(100).all()
    
    # Get suspicious sessions
    suspicious = SessionLog.query.filter_by(
        is_suspicious=True
    ).order_by(SessionLog.login_time.desc()).all()
    
    return render_template('admin/ip_tracking.html', 
                         sessions=sessions,
                         suspicious=suspicious)


@app.route('/admin/notifications')
@login_required
def admin_notifications():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Get all profile changes (both notified and unnotified)
    changes = ProfileChangeLog.query.order_by(
        ProfileChangeLog.changed_at.desc()
    ).all()
    
    return render_template('admin/notifications.html', changes=changes)


@app.route('/admin/mark-notified/<int:change_id>')
@login_required
def admin_mark_notified(change_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    change = ProfileChangeLog.query.get_or_404(change_id)
    change.is_notified = True
    db.session.commit()
    
    flash('Marked as reviewed!', 'success')
    return redirect(url_for('admin_notifications'))

@app.route('/admin/approve/<int:request_id>')
@login_required
def approve_request(request_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    pending = PendingRequest.query.get_or_404(request_id)
    user = User.query.get(pending.user_id)
    
    user.is_approved = True
    user_email = None
    
    if pending.request_type == 'student_registration':
        details = json.loads(pending.student_details)
        user_email = details.get('email', '').lower()
        
        student = Student(
            user_id=user.id,
            student_id=user.username,
            email=user_email,
            gender=details.get('gender'),
            current_semester=details.get('current_semester', 1),  # ✅ ADD THIS
            section=details.get('section'),  # ✅ ADD THIS
            study_hours=0,  # ✅ Default 0 (will be updated in settings)
            attendance=0,   # ✅ Default 0
            past_scores=0, 
            parental_edu=details.get('parental_edu'),
            extracurricular=details.get('extracurricular')
        )
        db.session.add(student)
    
    elif pending.request_type == 'teacher_registration':
        details = json.loads(pending.teacher_details)
        user_email = details.get('email', '').lower()
        
        teacher = Teacher(
            user_id=user.id,
            username=user.username,
            email=user_email,
            department=details.get('department'),  # ⭐ ADD
            designation=details.get('designation'),  # ⭐ ADD
            subjects=details.get('subjects')  # ⭐ ADD
        )
        db.session.add(teacher)
        
    db.session.delete(pending)
    db.session.commit()
    
    if user_email:
        try:
            send_approval_email(user_email, user.username)
            flash(f'{user.role.capitalize()} approved! User notified via email.', 'success')
        except Exception as e:
            print(f"[Email Error] {e}")
            flash(f'{user.role.capitalize()} approved! (Email notification failed)', 'warning')
    else:
        flash(f'{user.role.capitalize()} approved successfully!', 'success')
    
    return redirect(url_for('admin_pending'))

@app.route('/admin/reject/<int:request_id>')
@login_required
def reject_request(request_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    pending = PendingRequest.query.get_or_404(request_id)
    user = User.query.get(pending.user_id)
    
    db.session.delete(pending)
    db.session.delete(user)
    db.session.commit()
    
    flash('Request rejected', 'info')
    return redirect(url_for('admin_pending'))

@app.route('/admin/analytics')
@login_required
@track_visit
def admin_analytics():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    # ⭐ CRITICAL FIX: Include scaler in global
    global model, scaler, df_global, plot1, plot2, plot3
    
    if plot1 is None or plot2 is None or plot3 is None:
        print("[ADMIN ANALYTICS] Plots not loaded, generating now...")
        try:
            # Load model and data
            if model is None or df_global is None or scaler is None or poly is None:
            # ⭐ CHANGED: Now unpacks 4 values
                model, scaler, df_global, poly = load_and_train_model()
                
            # Generate plots
            plot1, plot2, plot3 = generate_plots(df_global)
            print("[ADMIN ANALYTICS] ✅ Plots generated successfully!")
            
        except Exception as e:
            print(f"[ADMIN ANALYTICS ERROR] {e}")
            import traceback
            traceback.print_exc()
            
            flash('❌ Error loading analytics. Please check if student_perfor.csv exists!', 'danger')
            return render_template('admin/analytics_error.html', error=str(e))
    
    if not plot1 or not plot2 or not plot3:
        flash('⚠️ Analytics data unavailable. Please contact system admin.', 'warning')
        return redirect(url_for('admin_dashboard'))
    
    print(f"[DEBUG] Sending plots to template:")
    print(f"  plot1: {len(plot1) if plot1 else 0} chars")
    print(f"  plot2: {len(plot2) if plot2 else 0} chars")
    print(f"  plot3: {len(plot3) if plot3 else 0} chars")
    
    return render_template('admin/analytics.html',
                         plot1=plot1, 
                         plot2=plot2, 
                         plot3=plot3)

@app.route('/admin/delete-student/<int:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('login'))
    
    try:
        student = Student.query.get_or_404(student_id)
        student_name = student.student_id
        
        user = User.query.get(student.user_id)
        
        db.session.delete(student)
        
        if user:
            db.session.delete(user)
        
        db.session.commit()
        
        print(f"[ADMIN] ✅ Deleted student: {student_name}")
        flash(f'Student {student_name} deleted successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] Delete failed: {str(e)}")
        flash('Error deleting student. Please try again.', 'danger')
    
    return redirect(url_for('admin_students'))

# ====================== RUN APPLICATION ======================
if __name__ == '__main__':
    load_ml_resources()
    print("=" * 70)
    print("SSMS Starting on http://127.0.0.1:5000")
    print("=" * 70)
    print("Email notifications enabled")
    print("Search functionality enabled")
    print("Remember me cookies enabled")
    print("Theme & language preferences enabled")
    print("Real-time SocketIO notifications enabled")
    print("Teacher course management enabled")
    print("Assignment upload/tracking enabled")
    print("Attendance marking enabled")
    print("Student separate pages enabled")
    print("=" * 70)
    socketio.run(app, host='127.0.0.1', port=5000, debug=True)