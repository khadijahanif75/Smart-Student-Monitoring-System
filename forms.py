"""
forms.py - ENHANCED VERSION WITH NEW FORMS
-Student registration with semester
-Course creation with semester and credits
-Announcement forms
-Settings update forms
-Grading configuration forms
"""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, FloatField, IntegerField, SelectField, SubmitField, BooleanField, TextAreaField, DateField
from wtforms.validators import DataRequired, Length, EqualTo, NumberRange, Email, Optional

# ==================== AUTHENTICATION FORMS ====================
class LoginForm(FlaskForm):
    username = StringField('Username / Student ID', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me (30 days)', default=True)
    submit = SubmitField('Login')

# ==================== REGISTRATION FORMS ====================
class StudentRegisterForm(FlaskForm):
    student_id = StringField('Student ID (Your Login ID)', validators=[
        DataRequired(), 
        Length(min=3, max=20)
    ])
    
    email = StringField('Email Address', validators=[
        DataRequired(),
        Email(message="Please enter a valid email address"),
        Length(max=120)
    ])
    
    password = PasswordField('Password', validators=[
        DataRequired(), 
        Length(min=6, message="Password must be at least 6 characters")
    ])
    
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(), 
        EqualTo('password', message='Passwords must match')
    ])

    # NEW: Semester field
    current_semester = SelectField('Current Semester', 
        choices=[(str(i), f'Semester {i}') for i in range(1, 9)],
        validators=[DataRequired()]
    )
    
    # NEW: Section field
    section = SelectField('Section', 
        choices=[('A', 'Section A'), ('B', 'Section B'), ('C', 'Section C')],
        validators=[Optional()]
    )

    gender = SelectField('Gender', choices=[
        ('Male', 'Male'), 
        ('Female', 'Female')
    ], validators=[DataRequired()])
    
    # REMOVED: study_hours, attendance, past_scores (not asked during registration)
    
    parental_edu = SelectField('Parental Education Level', choices=[
        ('None', 'None (No formal education)'),
        ('High School', 'High School'),
        ('Bachelor', 'Bachelor'),
        ('Master', 'Master'),
        ('PhD', 'PhD')
    ], validators=[DataRequired()])
    
    extracurricular = SelectField('Extracurricular Activities', choices=[
        ('Yes', 'Yes'), 
        ('No', 'No')
    ], validators=[DataRequired()])

    submit = SubmitField('Register as Student')

class TeacherRegisterForm(FlaskForm):
    username = StringField('Username (Your Login ID)', validators=[
        DataRequired(), 
        Length(min=3, max=20)
    ])
    
    email = StringField('Email Address', validators=[
        DataRequired(),
        Email(message="Please enter a valid email address"),
        Length(max=120)
    ])
    
    password = PasswordField('Password', validators=[
        DataRequired(), 
        Length(min=6, message="Password must be at least 6 characters")
    ])
    
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(), 
        EqualTo('password', message='Passwords must match')
    ])
    
    # ⭐ ADD THESE FIELDS
    department = StringField('Department', validators=[Optional(), Length(max=100)])
    designation = StringField('Designation (e.g., Professor, Lecturer)', validators=[Optional(), Length(max=100)])
    subjects = StringField('Subjects Teaching (comma-separated)', validators=[
        Optional(), 
        Length(max=500)
    ], description='e.g., Programming Fundamentals, Data Structures')

    submit = SubmitField('Register as Teacher')

# ==================== COURSE FORMS ====================
class CourseForm(FlaskForm):
    course_code = StringField('Course Code', validators=[
        DataRequired(), 
        Length(min=2, max=20)
    ])
    
    course_name = StringField('Course Name', validators=[
        DataRequired(), 
        Length(min=3, max=100)
    ])
    
    # NEW: Semester field
    semester = SelectField('Semester', 
        choices=[(str(i), f'Semester {i}') for i in range(1, 9)],
        validators=[DataRequired()]
    )
    
    # NEW: Credit hours field
    credit_hours = IntegerField('Credit Hours', validators=[
        DataRequired(),
        NumberRange(min=1, max=6, message="Credit hours must be between 1 and 6")
    ], default=3)
    
    max_capacity = IntegerField('Maximum Capacity', validators=[
        DataRequired(),
        NumberRange(min=1, max=50, message="Capacity must be between 1 and 50")
    ], default=50)
    
    description = TextAreaField('Description (Optional)', validators=[
        Optional(), 
        Length(max=500)
    ])
    
    submit = SubmitField('Create Course')

# ==================== ASSIGNMENT FORMS ====================
class AssignmentForm(FlaskForm):
    title = StringField('Assignment Title', validators=[
        DataRequired(), 
        Length(min=3, max=100)
    ])
    
    description = TextAreaField('Description', validators=[
        Optional(), 
        Length(max=1000)
    ])
    
    file = FileField('Upload Assignment File (PDF, DOC, DOCX, ZIP)', validators=[
        FileAllowed(['pdf', 'doc', 'docx', 'zip'], 'Only PDF, DOC, DOCX, and ZIP files allowed!')
    ])
    
    due_date = DateField('Due Date', validators=[DataRequired()], format='%Y-%m-%d')
    
    max_marks = IntegerField('Maximum Marks', validators=[
        DataRequired(), 
        NumberRange(min=1, max=1000, message="Must be between 1 and 1000")
    ])
    
    # NEW: Weightage field
    weightage = FloatField('Weightage (%)', validators=[
        Optional(),
        NumberRange(min=0, max=100, message="Must be between 0 and 100")
    ], default=10.0)
    
    submit = SubmitField('Upload Assignment')

# ==================== NEW: ANNOUNCEMENT FORMS ====================
class AnnouncementForm(FlaskForm):
    title = StringField('Announcement Title', validators=[
        DataRequired(),
        Length(min=5, max=200, message="Title must be between 5 and 200 characters")
    ])
    
    content = TextAreaField('Announcement Content', validators=[
        DataRequired(),
        Length(min=10, max=2000, message="Content must be between 10 and 2000 characters")
    ])
    
    target_audience = SelectField('Target Audience', 
        choices=[
            ('all', 'All Students'),
            ('course', 'Specific Course'),
            ('semester', 'Specific Semester')
        ],
        validators=[DataRequired()]
    )
    
    course_id = SelectField('Course (if targeting course)', 
        choices=[],  # Will be populated dynamically
        validators=[Optional()],
        coerce=int
    )
    
    semester = SelectField('Semester (if targeting semester)',
        choices=[('', 'Select Semester')] + [(str(i), f'Semester {i}') for i in range(1, 9)],
        validators=[Optional()]
    )
    
    priority = SelectField('Priority', 
        choices=[
            ('normal', 'Normal'),
            ('high', 'High'),
            ('urgent', 'Urgent')
        ],
        validators=[DataRequired()],
        default='normal'
    )
    
    is_result_announcement = BooleanField('This is a result announcement')
    send_email = BooleanField('Send email notifications', default=True)
    
    submit = SubmitField('Post Announcement')



class GradeAssignmentForm(FlaskForm):
    """For teachers to grade student submissions"""
    marks_obtained = IntegerField('Marks Obtained', validators=[
        DataRequired(),
        NumberRange(min=0, message="Marks cannot be negative")
    ])
    
    feedback = TextAreaField('Feedback (Optional)', validators=[
        Optional(),
        Length(max=1000)
    ])
    
    status = SelectField('Status', 
        choices=[
            ('graded', 'Graded'),
            ('late', 'Late Submission'),
            ('resubmit', 'Needs Resubmission')
        ],
        validators=[DataRequired()],
        default='graded'
    )
    
    submit = SubmitField('Submit Grade')


class AttendanceForm(FlaskForm):
    """For marking attendance for a specific date"""
    date = DateField('Date', validators=[DataRequired()], format='%Y-%m-%d')
    
    remarks = TextAreaField('Remarks (Optional)', validators=[
        Optional(),
        Length(max=200)
    ])
    
    submit = SubmitField('Mark Attendance')

# ==================== NEW: SETTINGS FORMS ====================
class StudentSettingsForm(FlaskForm):
    email = StringField('Email Address', validators=[
        DataRequired(),
        Email(message="Please enter a valid email address"),
        Length(max=120)
    ])
    
    phone = StringField('Phone Number', validators=[
        Optional(),
        Length(max=20)
    ])
    
    current_semester = SelectField('Current Semester', 
        choices=[(str(i), f'Semester {i}') for i in range(1, 9)],
        validators=[DataRequired()]
    )
    
    section = SelectField('Section', 
        choices=[('A', 'Section A'), ('B', 'Section B'), ('C', 'Section C')],
        validators=[Optional()]
    )
    
    # Performance metrics - can be updated
    study_hours = FloatField('Average Study Hours per Day', validators=[
        Optional(),
        NumberRange(min=0, max=10, message="Must be between 0 and 10")
    ])
    
    submit = SubmitField('Update Profile')

class TeacherSettingsForm(FlaskForm):
    email = StringField('Email Address', validators=[
        DataRequired(),
        Email(message="Please enter a valid email address"),
        Length(max=120)
    ])
    
    phone = StringField('Phone Number', validators=[
        Optional(),
        Length(max=20)
    ])
    
    department = StringField('Department', validators=[
        Optional(),
        Length(max=100)
    ])
    
    designation = StringField('Designation', validators=[
        Optional(),
        Length(max=100)
    ])
    
    submit = SubmitField('Update Profile')

class ChangePasswordForm(FlaskForm):
    """For users to change their password"""
    current_password = PasswordField('Current Password', validators=[
        DataRequired()
    ])
    
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=6, message="Password must be at least 6 characters")
    ])
    
    confirm_new_password = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match')
    ])
    
    submit = SubmitField('Change Password')

# ==================== GRADING CONFIGURATION FORM ====================
class GradingConfigForm(FlaskForm):
    grading_method = SelectField('Grading Method', 
        choices=[
            ('absolute', 'Absolute Grading (Fixed Scale)'),
            ('relative', 'Relative Grading (Bell Curve)')
            ],
        validators=[DataRequired()],
        default='absolute'
    )

    passing_marks = IntegerField('Passing Marks (%)', validators=[
        DataRequired(),
        NumberRange(min=0, max=100, message="Must be between 0 and 100")
    ], default=60)

    apply_to_all_courses = BooleanField('Apply to all my courses')

    submit = SubmitField('Save Grading Configuration')

