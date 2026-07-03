from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json

db = SQLAlchemy()

# ==================== USER & AUTHENTICATION ====================
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin', 'student', 'teacher'
    is_approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    session_logs = db.relationship('SessionLog', backref='user', lazy=True, cascade='all, delete-orphan')
    profile_changes = db.relationship('ProfileChangeLog', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# ==================== SESSION & SECURITY ====================
class SessionLog(db.Model):
    """Track user login sessions with IP and device info (Computer Networks)"""
    __tablename__ = 'session_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    ip_address = db.Column(db.String(50), nullable=False)
    device_info = db.Column(db.String(500))  # User-Agent string
    location = db.Column(db.String(200))  # Optional: City, Country
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    logout_time = db.Column(db.DateTime)
    is_suspicious = db.Column(db.Boolean, default=False)  # Flag for unusual activity
    
    def __repr__(self):
        return f'<SessionLog {self.user_id} from {self.ip_address}>'

class ProfileChangeLog(db.Model):
    """Track profile changes for admin notification"""
    __tablename__ = 'profile_change_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    changed_field = db.Column(db.String(100), nullable=False)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_notified = db.Column(db.Boolean, default=False)
    
    def __repr__(self):
        return f'<ProfileChange {self.user_id}: {self.changed_field}>'

# ==================== STUDENT MODEL ====================
class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    student_id = db.Column(db.String(50), unique=True, nullable=False)  # Format: S001, S002...
    email = db.Column(db.String(120), unique=True, nullable=False)
    
    # Personal Info
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    
    # Academic Info - ENHANCED
    current_semester = db.Column(db.Integer, default=1)  # Track current semester
    section = db.Column(db.String(10), default='A')  # ✅ FIXED: Added default
    enrollment_year = db.Column(db.Integer)  # Year of admission
    
    # Performance Metrics
    study_hours = db.Column(db.Float, default=0)
    attendance = db.Column(db.Float, default=0)
    past_scores = db.Column(db.Integer, default=0)
    parental_edu = db.Column(db.String(50))
    extracurricular = db.Column(db.String(10))
    cumulative_percentage = db.Column(db.Float, default=0.0)
    # ✅ CRITICAL FIX: Final score should be NULL until admin enters it
    final_score = db.Column(db.Float, default=None, nullable=True)  # Changed from Integer to Float, NULL by default
    pass_fail = db.Column(db.String(10), default='Pending')  # ✅ Changed default from None to 'Pending'
    
    # Semester History (JSON field)
    semester_history = db.Column(db.Text)  # Stores JSON: {1: {gpa: 3.5, credits: 18}, 2: {...}}
    
    # Credit tracking
    total_registered_credits = db.Column(db.Integer, default=0)
    total_earned_credits = db.Column(db.Integer, default=0)  # ✅ NEW: Earned credits
    cgpa = db.Column(db.Float, default=0.0)  # ✅ NEW: Cumulative GPA
    cumulative_percentage = db.Column(db.Float, default=0.0)
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)  # Soft delete for graduated students
    
    # Relationships
    user = db.relationship('User', backref='student_profile')
    registrations = db.relationship('Registration', backref='student', lazy=True, cascade='all, delete-orphan')
    submissions = db.relationship('AssignmentSubmission', backref='student', lazy=True, cascade='all, delete-orphan')
    attendance_records = db.relationship('AttendanceRecord', backref='student', lazy=True, cascade='all, delete-orphan')
    messages_sent = db.relationship('StudentMessage', back_populates='student', lazy=True, cascade='all, delete-orphan', foreign_keys='StudentMessage.student_id')
    credit_trackers = db.relationship('CreditHourTracker', backref='student', lazy=True, cascade='all, delete-orphan')
    
    def get_semester_history(self):
        """Parse JSON semester history"""
        if self.semester_history:
            return json.loads(self.semester_history)
        return {}
    
    def set_semester_history(self, history_dict):
        """Save semester history as JSON"""
        self.semester_history = json.dumps(history_dict)
    
    def __repr__(self):
        return f'<Student {self.student_id}>'

# ==================== TEACHER MODEL ====================
class Teacher(db.Model):
    __tablename__ = 'teachers'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    username = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    
    # Additional Info
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))
    designation = db.Column(db.String(100))  # Professor, Lecturer, etc.
    subjects = db.Column(db.String(500))
    
    # Grading Preference
    grading_method = db.Column(db.String(20), default='absolute')  # 'relative' or 'absolute'
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='teacher_profile')
    course_assignments = db.relationship('CourseTeacher', backref='teacher', lazy=True, cascade='all, delete-orphan')
    messages_received = db.relationship('StudentMessage', back_populates='teacher', lazy=True, cascade='all, delete-orphan', foreign_keys='StudentMessage.teacher_id')
    announcements = db.relationship('Announcement', backref='teacher', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Teacher {self.username}>'

# ==================== COURSE MODEL ====================
class Course(db.Model):
    __tablename__ = 'courses'
    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(20), unique=True, nullable=False)
    course_name = db.Column(db.String(100), nullable=False)
    
    # Semester and Credit Info
    semester = db.Column(db.Integer, nullable=False)  # 1, 2, 3, 4, 5, 6, 7, 8
    credit_hours = db.Column(db.Integer, nullable=False, default=3)
    
    # Course Details
    description = db.Column(db.Text)
    max_capacity = db.Column(db.Integer, default=50)
    current_enrolled = db.Column(db.Integer, default=0)
    
    # Grading Configuration
    grading_policy = db.Column(db.String(20), default='absolute')  # 'relative' or 'absolute'
    passing_marks = db.Column(db.Integer, default=60)
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    teacher_assignments = db.relationship('CourseTeacher', backref='course', lazy=True, cascade='all, delete-orphan')
    registrations = db.relationship('Registration', backref='course', lazy=True, cascade='all, delete-orphan')
    assignments = db.relationship('Assignment', backref='course', lazy=True, cascade='all, delete-orphan')
    attendance_records = db.relationship('AttendanceRecord', backref='course', lazy=True, cascade='all, delete-orphan')
    announcements = db.relationship('Announcement', backref='course', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Course {self.course_code}>'

# ==================== COURSE-TEACHER RELATIONSHIP (Many-to-Many) ====================
class CourseTeacher(db.Model):
    """Multiple teachers can teach same course in different sections"""
    __tablename__ = 'course_teachers'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    section = db.Column(db.String(10))  # A, B, C, etc.
    max_students = db.Column(db.Integer, default=50)
    current_students = db.Column(db.Integer, default=0)
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('course_id', 'teacher_id', 'section', name='unique_course_teacher_section'),)
    
    def __repr__(self):
        return f'<CourseTeacher C:{self.course_id} T:{self.teacher_id} Sec:{self.section}>'

# ==================== COURSE REGISTRATION ====================
class Registration(db.Model):
    """Student course enrollment with credit tracking"""
    __tablename__ = 'registrations'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    
    # Registration Details
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='active')  # active, dropped, completed
    
    # Grading
    marks_obtained = db.Column(db.Float)
    grade = db.Column(db.String(5))  # A+, A, B+, etc.
    gpa = db.Column(db.Float)
    
    __table_args__ = (db.UniqueConstraint('student_id', 'course_id', name='unique_enrollment'),)
    
    def __repr__(self):
        return f'<Registration S:{self.student_id} C:{self.course_id}>'

# ==================== CREDIT HOUR TRACKING ====================
class CreditHourTracker(db.Model):
    """Track credit hours per semester (max 21 per semester)"""
    __tablename__ = 'credit_hour_trackers'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    total_credits = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='ongoing')  # ongoing, completed
    
    __table_args__ = (db.UniqueConstraint('student_id', 'semester', name='unique_student_semester_credit'),)
    
    def __repr__(self):
        return f'<CreditTracker S:{self.student_id} Sem:{self.semester} Credits:{self.total_credits}>'

# ==================== ASSIGNMENTS ====================
class Assignment(db.Model):
    __tablename__ = 'assignments'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    file_path = db.Column(db.String(500))
    due_date = db.Column(db.DateTime, nullable=False)
    max_marks = db.Column(db.Integer, default=100)
    weightage = db.Column(db.Float, default=10.0)  # Percentage contribution to final grade
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    submissions = db.relationship('AssignmentSubmission', backref='assignment', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Assignment {self.title}>'

class AssignmentSubmission(db.Model):
    __tablename__ = 'assignment_submissions'
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignments.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    file_path = db.Column(db.String(500))
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    marks_obtained = db.Column(db.Integer)
    feedback = db.Column(db.Text)
    status = db.Column(db.String(20), default='submitted')  # submitted, graded, late
    
    __table_args__ = (db.UniqueConstraint('assignment_id', 'student_id', name='unique_assignment_student'),)
    
    def __repr__(self):
        return f'<Submission A:{self.assignment_id} S:{self.student_id}>'

# ==================== ATTENDANCE ====================
class AttendanceRecord(db.Model):
    __tablename__ = 'attendance_records'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # present, absent, late, excused
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)
    remarks = db.Column(db.String(200))  # Optional notes
    
    __table_args__ = (db.UniqueConstraint('course_id', 'student_id', 'date', name='unique_attendance'),)
    
    def __repr__(self):
        return f'<Attendance C:{self.course_id} S:{self.student_id} {self.date}>'

# ==================== MESSAGING SYSTEM ====================
class StudentMessage(db.Model):
    __tablename__ = 'student_messages'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    reply = db.Column(db.Text)
    is_replied = db.Column(db.Boolean, default=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    replied_at = db.Column(db.DateTime)

    student = db.relationship('Student', foreign_keys=[student_id], back_populates='messages_sent')
    teacher = db.relationship('Teacher', foreign_keys=[teacher_id], back_populates='messages_received')
    
    def __repr__(self):
        return f'<Message from S:{self.student_id} to T:{self.teacher_id}>'

# ==================== ANNOUNCEMENT SYSTEM ====================
class Announcement(db.Model):
    """System-wide or course-specific announcements"""
    __tablename__ = 'announcements'
    id = db.Column(db.Integer, primary_key=True)
    
    # Creator Info
    creator_id = db.Column(db.Integer, nullable=False)  # User ID
    creator_type = db.Column(db.String(20), nullable=False)  # 'teacher', 'admin'
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'))  # NULL if admin
    
    # Announcement Details
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    
    # Targeting
    target_audience = db.Column(db.String(20), nullable=False)  # 'all', 'course', 'semester'
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))  # NULL if target=all
    semester = db.Column(db.Integer)  # NULL if not semester-specific
    
    # Special Flags
    is_result_announcement = db.Column(db.Boolean, default=False)
    priority = db.Column(db.String(20), default='normal')  # normal, high, urgent
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime)  # Optional expiry
    is_active = db.Column(db.Boolean, default=True)

    email_queue = db.relationship('EmailQueue', backref='announcement', lazy=True)
    
    def __repr__(self):
        return f'<Announcement {self.title}>'

# ==================== PENDING REQUESTS ====================
class PendingRequest(db.Model):
    __tablename__ = 'pending_requests'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    request_type = db.Column(db.String(50), nullable=False)
    student_details = db.Column(db.Text)
    teacher_details = db.Column(db.Text)
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='pending_requests')
    
    def __repr__(self):
        return f'<PendingRequest {self.request_type} for User:{self.user_id}>'

# ==================== EMAIL QUEUE ====================
class EmailQueue(db.Model):
    """Queue system for sending emails (especially result announcements)"""
    __tablename__ = 'email_queue'
    id = db.Column(db.Integer, primary_key=True)
    recipient_email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_at = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')  # pending, sent, failed
    retry_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text)
    
    # Linking
    announcement_id = db.Column(db.Integer, db.ForeignKey('announcements.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'))
    
    def __repr__(self):
        return f'<EmailQueue {self.recipient_email} - {self.status}>'