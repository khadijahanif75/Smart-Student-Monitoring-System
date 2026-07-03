"""
Credit Hour Validation (DSA - Greedy Algorithm)
-Validate maximum 21 credits per semester
-Track student's current credit load
-Check if student can register for a course
"""

from models import db, Student, Course, Registration, CreditHourTracker
from datetime import datetime

def get_student_total_credits(student_id, semester=None):
    """
    Calculate total credit hours for a student in given semester
    
    Args:
        student_id: Student's database ID
        semester: Semester number (defaults to current semester)
    
    Returns:
        Total credit hours (integer)
    """
    try:
        student = Student.query.get(student_id)
        if not student:
            return 0
        
        if semester is None:
            semester = student.current_semester
        
        # Get all active registrations for this semester
        registrations = Registration.query.filter_by(
            student_id=student_id,
            status='active'
        ).join(Course).filter(
            Course.semester == semester
        ).all()
        
        total_credits = sum(reg.course.credit_hours for reg in registrations)
        
        print(f"[Credit] Student {student.student_id} has {total_credits} credits in semester {semester}")
        return total_credits
        
    except Exception as e:
        print(f"[Credit Calculation Error] {e}")
        return 0

def validate_credit_hours(student_id, credit_hours):
    """
    Validate if student can register for a course without exceeding credit limit
    Uses Greedy Algorithm approach: Check if adding this course exceeds limit
    
    Args:
        student_id: Student's database ID
        course_id: Course's database ID
        max_credits: Maximum allowed credits (default 21)
    
    Returns:
        (can_register: bool, message: str, current_credits: int, course_credits: int)
    """
    try:
        from flask import current_app
        max_credits = current_app.config.get('MAX_CREDITS_PER_SEMESTER', 21)
        
        student = Student.query.get(student_id)
        
        if not student:
            return False, "Student not found"
        
        # Get current credits
        current_credits = get_student_total_credits(student_id, student.current_semester)
        
        # Calculate new total
        new_total = current_credits + credit_hours
        
        if new_total > max_credits:
            message = f"Cannot register! You have {current_credits} credits. Adding {credit_hours} more would exceed the limit of {max_credits}."
            print(f"[Credit] ❌ Registration blocked: {message}")
            return False, message  # ✅ ONLY 2 VALUES
        
        remaining = max_credits - new_total
        message = f"Registration allowed. You will have {new_total}/{max_credits} credits. {remaining} credits remaining."
        print(f"[Credit] ✅ Registration allowed: {message}")
        return True, message  # ✅ ONLY 2 VALUES
        
    except Exception as e:
        print(f"[Credit Validation Error] {e}")
        return False, "Validation error"

def can_register_course(student_id, course_id):
    """
    Quick check if student can register for course
    
    Returns:
        Boolean
    """
    can_register, _, _, _ = validate_credit_hours(student_id, course_id)
    return can_register

def update_credit_tracker(student_id, semester=None):
    """
    Update or create credit hour tracker for student's semester
    
    Returns:
        CreditHourTracker object
    """
    try:
        student = Student.query.get(student_id)
        if not student:
            return None
        
        if semester is None:
            semester = student.current_semester
        
        # Check if tracker exists
        tracker = CreditHourTracker.query.filter_by(
            student_id=student_id,
            semester=semester
        ).first()
        
        total_credits = get_student_total_credits(student_id, semester)
        
        if tracker:
            # Update existing
            tracker.total_credits = total_credits
        else:
            # Create new
            tracker = CreditHourTracker(
                student_id=student_id,
                semester=semester,
                total_credits=total_credits,
                status='ongoing'
            )
            db.session.add(tracker)
        
        db.session.commit()
        print(f"[Credit] Updated tracker: Student {student.student_id}, Semester {semester}, Credits {total_credits}")
        return tracker
        
    except Exception as e:
        print(f"[Credit Tracker Update Error] {e}")
        db.session.rollback()
        return None

def get_available_credits(student_id, semester=None):
    """
    Get remaining credits student can register for
    
    Returns:
        Integer (remaining credits)
    """
    try:
        from flask import current_app
        max_credits = current_app.config.get('MAX_CREDITS_PER_SEMESTER', 21)
        
        current_credits = get_student_total_credits(student_id, semester)
        remaining = max_credits - current_credits
        
        return max(0, remaining)  # Don't return negative
        
    except Exception as e:
        print(f"[Available Credits Error] {e}")
        return 0

def get_student_credit_history(student_id):
    """
    Get credit history for all semesters
    
    Returns:
        List of CreditHourTracker objects
    """
    try:
        trackers = CreditHourTracker.query.filter_by(
            student_id=student_id
        ).order_by(CreditHourTracker.semester.asc()).all()
        
        return trackers
        
    except Exception as e:
        print(f"[Credit History Error] {e}")
        return []