"""
Grading Algorithms (Algorithms + Data Science)
-Absolute grading (fixed scale)
-Relative grading (bell curve)
-GPA calculation
-Semester GPA calculation
"""

import numpy as np
from models import db, Registration, Course, Student
from flask import current_app

def calculate_absolute_grade(marks, max_marks=100):
    """
    Calculate grade using absolute grading scale
    
    Args:
        marks: Marks obtained
        max_marks: Total marks
    
    Returns:
        (grade: str, gpa: float)
    """
    try:
        # Calculate percentage
        percentage = (marks / max_marks) * 100
        
        # Get grade scale from config
        grade_scale = current_app.config.get('GRADE_SCALE', {})
        
        # Find matching grade
        for grade, criteria in grade_scale.items():
            if criteria['min'] <= percentage <= criteria['max']:
                gpa = criteria['gpa']
                print(f"[Grading] Absolute: {marks}/{max_marks} ({percentage:.1f}%) = {grade} (GPA: {gpa})")
                return grade, gpa
        
        # Fallback
        return 'F', 0.0
        
    except Exception as e:
        print(f"[Absolute Grading Error] {e}")
        return 'F', 0.0

def calculate_relative_grade(marks, all_marks_in_course):
    """
    Calculate grade using relative grading (Bell Curve / Normal Distribution)
    Algorithm: Statistical distribution-based grading
    
    Args:
        marks: Student's marks
        all_marks_in_course: List of all students' marks in the course
    
    Returns:
        (grade: str, gpa: float)
    """
    try:
        if not all_marks_in_course or len(all_marks_in_course) < 5:
            # Too few students, use absolute grading
            print("[Grading] Too few students for relative grading, using absolute")
            return calculate_absolute_grade(marks)
        
        # Convert to numpy array
        scores = np.array(all_marks_in_course)
        
        # Calculate percentile rank
        percentile = (np.sum(scores < marks) / len(scores)) * 100
        
        # Get distribution from config
        distribution = current_app.config.get('RELATIVE_GRADING_DISTRIBUTION', {})
        
        # Cumulative distribution
        cumulative = 0
        grade_scale = current_app.config.get('GRADE_SCALE', {})
        
        for grade in ['A+', 'A', 'A-', 'B+', 'B', 'B-', 'C+', 'C', 'F']:
            if grade in distribution:
                cumulative += distribution[grade] * 100
                if percentile >= (100 - cumulative):
                    gpa = grade_scale.get(grade, {}).get('gpa', 0.0)
                    print(f"[Grading] Relative: {marks} at {percentile:.1f} percentile = {grade} (GPA: {gpa})")
                    return grade, gpa
        
        return 'F', 0.0
        
    except Exception as e:
        print(f"[Relative Grading Error] {e}")
        return 'F', 0.0

def calculate_gpa(grades_and_credits):
    """
    Calculate GPA from grades and credit hours
    Formula: GPA = Σ(grade_point × credit_hours) / Σ(credit_hours)
    
    Args:
        grades_and_credits: List of tuples [(gpa1, credits1), (gpa2, credits2), ...]
    
    Returns:
        Float (GPA rounded to 2 decimals)
    """
    try:
        if not grades_and_credits:
            return 0.0
        
        total_points = sum(gpa * credits for gpa, credits in grades_and_credits)
        total_credits = sum(credits for _, credits in grades_and_credits)
        
        if total_credits == 0:
            return 0.0
        
        gpa = total_points / total_credits
        gpa = round(gpa, 2)
        
        print(f"[GPA] Calculated: {gpa} from {len(grades_and_credits)} courses")
        return gpa
        
    except Exception as e:
        print(f"[GPA Calculation Error] {e}")
        return 0.0

def get_semester_gpa(student_id, semester):
    """
    Calculate GPA for a specific semester
    
    Returns:
        Float (GPA)
    """
    try:
        # Get all completed registrations for this semester
        registrations = Registration.query.filter_by(
            student_id=student_id,
            status='completed'
        ).join(Course).filter(
            Course.semester == semester
        ).all()
        
        if not registrations:
            return 0.0
        
        # Build grades and credits list
        grades_and_credits = []
        for reg in registrations:
            if reg.gpa is not None and reg.course.credit_hours:
                grades_and_credits.append((reg.gpa, reg.course.credit_hours))
        
        return calculate_gpa(grades_and_credits)
        
    except Exception as e:
        print(f"[Semester GPA Error] {e}")
        return 0.0

def get_cumulative_gpa(student_id):
    """
    Calculate cumulative GPA across all semesters
    
    Returns:
        Float (CGPA)
    """
    try:
        # Get all completed registrations
        registrations = Registration.query.filter_by(
            student_id=student_id,
            status='completed'
        ).all()
        
        if not registrations:
            return 0.0
        
        grades_and_credits = []
        for reg in registrations:
            if reg.gpa is not None and reg.course.credit_hours:
                grades_and_credits.append((reg.gpa, reg.course.credit_hours))
        
        cgpa = calculate_gpa(grades_and_credits)
        print(f"[GPA] Cumulative GPA for student {student_id}: {cgpa}")
        return cgpa
        
    except Exception as e:
        print(f"[CGPA Error] {e}")
        return 0.0

def apply_grading_to_course(course_id, grading_method='absolute'):
    """
    Apply grading system to all students in a course
    
    Args:
        course_id: Course database ID
        grading_method: 'absolute' or 'relative'
    
    Returns:
        Number of students graded
    """
    try:
        registrations = Registration.query.filter_by(course_id=course_id).all()
        
        if not registrations:
            return 0
        
        if grading_method == 'relative':
            # Get all marks for relative grading
            all_marks = [reg.marks_obtained for reg in registrations if reg.marks_obtained is not None]
            
            for reg in registrations:
                if reg.marks_obtained is not None:
                    grade, gpa = calculate_relative_grade(reg.marks_obtained, all_marks)
                    reg.grade = grade
                    reg.gpa = gpa
        else:
            # Absolute grading
            for reg in registrations:
                if reg.marks_obtained is not None:
                    course = Course.query.get(course_id)
                    assignment_max = course.assignments[0].max_marks if course.assignments else 100
                    grade, gpa = calculate_absolute_grade(reg.marks_obtained, assignment_max)
                    reg.grade = grade
                    reg.gpa = gpa
        
        db.session.commit()
        print(f"[Grading] Applied {grading_method} grading to {len(registrations)} students")
        return len(registrations)
        
    except Exception as e:
        print(f"[Course Grading Error] {e}")
        db.session.rollback()
        return 0