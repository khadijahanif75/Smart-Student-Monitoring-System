"""
functions package - Modular utility functions
Import all utility functions for easy access
"""

from .ml_predictor import (
    load_and_train_model,
    predict_score,
    generate_plots
)

from .email_service import (
    init_mail,
    send_reset_email,
    send_registration_email,
    send_approval_email,
    send_ip_change_alert,
    send_result_announcement,
    send_announcement_notification
)

from .security_manager import (
    log_session,
    check_ip_change,
    get_device_info,
    get_location_from_ip,
    is_suspicious_login
)

from .data_sorter import (
    sort_students_by_id,
    generate_next_student_id,
    parse_student_id_number
)

from .credit_validator import (
    validate_credit_hours,
    get_student_total_credits,
    can_register_course
)

from .grading_system import (
    calculate_absolute_grade,
    calculate_relative_grade,
    calculate_gpa,
    get_semester_gpa
)

from .dmc_generator import (
    generate_dmc,
    get_student_transcript
)

from .announcement_handler import (
    create_announcement,
    get_student_announcements,
    send_announcement_emails
)

__all__ = [
    # ML Functions
    'load_and_train_model',
    'predict_score',
    'generate_plots',
    
    # Email Functions
    'init_mail',
    'send_reset_email',
    'send_registration_email',
    'send_approval_email',
    'send_ip_change_alert',
    'send_result_announcement',
    'send_announcement_notification',
    
    # Security Functions
    'log_session',
    'check_ip_change',
    'get_device_info',
    'get_location_from_ip',
    'is_suspicious_login',
    
    # Data Sorting Functions
    'sort_students_by_id',
    'generate_next_student_id',
    'parse_student_id_number',
    
    # Credit Validation Functions
    'validate_credit_hours',
    'get_student_total_credits',
    'can_register_course',
    
    # Grading Functions
    'calculate_absolute_grade',
    'calculate_relative_grade',
    'calculate_gpa',
    'get_semester_gpa',
    
    # DMC Functions
    'generate_dmc',
    'get_student_transcript',
    
    # Announcement Functions
    'create_announcement',
    'get_student_announcements',
    'send_announcement_emails'
]