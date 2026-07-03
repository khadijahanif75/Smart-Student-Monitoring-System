"""
config.py - ENHANCED CONFIGURATION WITH NEW FEATURES
-Gmail SMTP settings
-Database configuration
-File upload settings
-Security settings
-IP tracking settings (NEW)
-Credit hour limits (NEW)
-Grading system defaults (NEW)
-Announcement settings (NEW)
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    # ==================== SECRET KEY ====================
    SECRET_KEY = '12345' 
    
    # ==================== DATABASE ====================
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{BASE_DIR}/ssms.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # ==================== GMAIL SMTP SERVER ====================
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587  
    MAIL_USE_TLS = True  # Enable encryption
    MAIL_USE_SSL = False
    
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'faizaameen001@gmail.com'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or 'sslhtpuftmkrbrzo'
    
    # Sender Info
    MAIL_DEFAULT_SENDER = 'SSMS System <faizaameen001@gmail.com>'
    
    # ==================== SECURITY SETTINGS ====================
    SECURITY_PASSWORD_SALT = 'ssms-password-reset-salt-2025'
    PASSWORD_RESET_TOKEN_MAX_AGE = 3600 
    
    # IP Tracking Settings 
    ENABLE_IP_TRACKING = True
    IP_CHANGE_ALERT = True  
    MAX_SUSPICIOUS_LOGINS = 3  
    
    # ==================== FILE UPLOAD SETTINGS ====================
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024 # Maximum file size: 16MB
    
    # Upload folder for assignments and submissions
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    ASSIGNMENT_FOLDER = os.path.join(UPLOAD_FOLDER, 'assignments')
    SUBMISSION_FOLDER = os.path.join(UPLOAD_FOLDER, 'submissions')
    
    # Allowed file extensions
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc', 'zip', 'txt'}
    
    # ==================== SESSION SETTINGS ====================
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 30  # 30 days in seconds
    SESSION_COOKIE_SECURE = False  # Set True in production with HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # ==================== FLASK-LOGIN SETTINGS ====================
    REMEMBER_COOKIE_DURATION = 60 * 60 * 24 * 30  # 30 days in seconds
    REMEMBER_COOKIE_SECURE = False  # Set True in production with HTTPS
    REMEMBER_COOKIE_HTTPONLY = True
    
    # ==================== ACADEMIC SETTINGS ====================
    MAX_COURSE_CAPACITY = 50
    DEFAULT_COURSE_CREDITS = 3  
    
    # Credit Hour Settings 
    MAX_CREDITS_PER_SEMESTER = 21  # Maximum credits a student can register
    MIN_CREDITS_PER_SEMESTER = 12  # Minimum credits for full-time status
    
    # NEW: Semester Settings
    TOTAL_SEMESTERS = 8  # Total semesters in program
    MIN_SEMESTER = 1
    MAX_SEMESTER = 8
    
    # NEW: Student ID Format (DSA)
    STUDENT_ID_PREFIX = 'S'  # Format: S001, S002...
    STUDENT_ID_LENGTH = 4  # Total digits after prefix (S0001 = 4 digits)
    
    # ==================== GRADING SYSTEM SETTINGS ====================
    DEFAULT_GRADING_METHOD = 'absolute'  # 'absolute' or 'relative'
    PASSING_PERCENTAGE = 60  # Minimum percentage to pass
    
    # Absolute Grading Scale
    GRADE_SCALE = {
        'A+': {'min': 90, 'max': 100, 'gpa': 4.0},
        'A':  {'min': 85, 'max': 89, 'gpa': 4.0},
        'A-': {'min': 80, 'max': 84, 'gpa': 3.7},
        'B+': {'min': 75, 'max': 79, 'gpa': 3.3},
        'B':  {'min': 70, 'max': 74, 'gpa': 3.0},
        'B-': {'min': 65, 'max': 69, 'gpa': 2.7},
        'C+': {'min': 60, 'max': 64, 'gpa': 2.3},
        'C':  {'min': 55, 'max': 59, 'gpa': 2.0},
        'C-': {'min': 50, 'max': 54, 'gpa': 1.7},
        'D':  {'min': 40, 'max': 49, 'gpa': 1.0},
        'F':  {'min': 0,  'max': 39, 'gpa': 0.0}
    }
    
    # Relative Grading (Bell Curve) Settings
    RELATIVE_GRADING_DISTRIBUTION = {
        'A+': 0.05,  
        'A':  0.10,  
        'A-': 0.15,  
        'B+': 0.20,  
        'B':  0.20,  
        'B-': 0.15,  
        'C+': 0.10,  
        'C':  0.03,  
        'F':  0.02   
    }
    
    # ==================== ML PREDICTION SETTINGS ====================
    # Machine Learning Configuration
    ENABLE_SCORE_PREDICTION = True
    MIN_SEMESTER_FOR_PREDICTION = 1  # Only show prediction from 1st semester onwards
    ML_MODEL_PATH = os.path.join(BASE_DIR, 'student_perfor.csv')
    
    # Prediction weights
    PREDICTION_WEIGHTS = {
        'study_hours': 0.4,
        'attendance': 0.4,
        'past_scores': 0.3
    }
    
    # ==================== ANNOUNCEMENT SETTINGS ====================
    # Announcement System Configuration
    ANNOUNCEMENT_EXPIRY_DAYS = 30  # Default expiry for announcements
    MAX_ANNOUNCEMENTS_PER_PAGE = 10
    ENABLE_RESULT_EMAIL_NOTIFICATIONS = True  # Send emails for result announcements
    
    # Priority levels
    ANNOUNCEMENT_PRIORITIES = ['normal', 'high', 'urgent']
    
    # ==================== NOTIFICATION SETTINGS ====================
    # Email Notification Triggers
    NOTIFY_ADMIN_ON_PROFILE_CHANGE = True
    NOTIFY_STUDENT_ON_IP_CHANGE = True
    NOTIFY_STUDENT_ON_RESULT = True
    NOTIFY_STUDENT_ON_ASSIGNMENT = True
    
    # ==================== ATTENDANCE SETTINGS ====================
    # Attendance Configuration
    MIN_ATTENDANCE_PERCENTAGE = 75  
    LOW_ATTENDANCE_THRESHOLD = 75  
    ATTENDANCE_WARNING_THRESHOLD = 70  
    
    # ==================== ADMIN SETTINGS ====================
    # Admin Panel Configuration
    STUDENTS_PER_PAGE = 50  
    TEACHERS_PER_PAGE = 30
    ENABLE_STUDENT_DELETION = True  
    ENABLE_AUTO_STUDENT_REMOVAL = False  
    
    # ==================== DMC GENERATION SETTINGS ====================
    DMC_TEMPLATE_PATH = os.path.join(BASE_DIR, 'templates', 'dmc_template.html')
    UNIVERSITY_NAME = "Your University Name"
    UNIVERSITY_LOGO_PATH = os.path.join(BASE_DIR, 'static', 'images', 'logo.png')
    
    # ==================== SOCKETIO SETTINGS ====================
    # Real-time notifications
    SOCKETIO_MESSAGE_QUEUE = None
    SOCKETIO_CORS_ALLOWED_ORIGINS = "*"
    
    # ==================== CREATE REQUIRED DIRECTORIES ====================
    @staticmethod
    def init_app(app):
        """Initialize application directories"""
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.ASSIGNMENT_FOLDER, exist_ok=True)
        os.makedirs(Config.SUBMISSION_FOLDER, exist_ok=True)
        print("[Config] ✅ Upload directories initialized")
        
        # NEW: Create functions directory if using modular approach
        functions_dir = os.path.join(BASE_DIR, 'functions')
        os.makedirs(functions_dir, exist_ok=True)
        print("[Config] ✅ Functions directory initialized")