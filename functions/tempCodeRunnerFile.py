"""
data_sorter.py - Student ID Sorting & Management (Data Structures & Algorithms)
✅ Sort students by ID (S001, S002, S003...)
✅ Generate next student ID automatically
✅ Binary search for student lookup
✅ Handle gaps in student IDs
"""

from models import Student
import re

def parse_student_id_number(student_id):
    """
    Extract numeric part from student ID
    Example: 'S001' -> 1, 'S025' -> 25, 'S123' -> 123
    """
    try:
        # Remove 'S' prefix and convert to integer
        match = re.search(r'S(\d+)', student_id.upper())
        if match:
            return int(match.group(1))
        return 0
    except Exception as e:
        print(f"[Parse Error] {e}")
        return 0

def sort_students_by_id(students):
    """
    Sort students by their numeric ID using Quick Sort algorithm
    Time Complexity: O(n log n)
    
    Args:
        students: List of Student objects
    
    Returns:
        Sorted list of Student objects
    """
    if not students or len(students) <= 1:
        return students
    
    # Quick Sort implementation
    def quicksort(arr):
        if len(arr) <= 1:
            return arr
        
        pivot = arr[len(arr) // 2]
        pivot_num = parse_student_id_number(pivot.student_id)
        
        left = [x for x in arr if parse_student_id_number(x.student_id) < pivot_num]
        middle = [x for x in arr if parse_student_id_number(x.student_id) == pivot_num]
        right = [x for x in arr if parse_student_id_number(x.student_id) > pivot_num]
        
        return quicksort(left) + middle + quicksort(right)
    
    sorted_students = quicksort(students)
    print(f"[DSA] Sorted {len(sorted_students)} students by ID")
    return sorted_students

def binary_search_student(sorted_students, target_id):
    """
    Binary search for student by ID
    Time Complexity: O(log n)
    
    Args:
        sorted_students: Sorted list of Student objects
        target_id: Student ID to search for (e.g., 'S025')
    
    Returns:
        Student object if found, None otherwise
    """
    if not sorted_students:
        return None
    
    target_num = parse_student_id_number(target_id)
    left, right = 0, len(sorted_students) - 1
    
    while left <= right:
        mid = (left + right) // 2
        mid_num = parse_student_id_number(sorted_students[mid].student_id)
        
        if mid_num == target_num:
            print(f"[DSA] Found student {target_id} using binary search")
            return sorted_students[mid]
        elif mid_num < target_num:
            left = mid + 1
        else:
            right = mid - 1
    
    return None

def generate_next_student_id():
    """
    Generate next sequential student ID
    Handles gaps: If S001, S012, S025 exist, next will be S026
    
    Returns:
        Next available student ID (e.g., 'S026')
    """
    try:
        from flask import current_app
        
        # Get ID format from config
        prefix = current_app.config.get('STUDENT_ID_PREFIX', 'S')
        id_length = current_app.config.get('STUDENT_ID_LENGTH', 3)
        
        # Get all existing students
        all_students = Student.query.all()
        
        if not all_students:
            # First student
            next_id = f"{prefix}{str(1).zfill(id_length)}"
            print(f"[DSA] Generated first student ID: {next_id}")
            return next_id
        
        # Extract all numeric IDs
        existing_numbers = [parse_student_id_number(s.student_id) for s in all_students]
        
        # Find maximum
        max_number = max(existing_numbers)
        
        # Next ID is max + 1
        next_number = max_number + 1
        next_id = f"{prefix}{str(next_number).zfill(id_length)}"
        
        print(f"[DSA] Generated next student ID: {next_id}")
        return next_id
        
    except Exception as e:
        print(f"[Generate ID Error] {e}")
        return "S001"  # Fallback

def get_student_id_gaps():
    """
    Find gaps in student ID sequence
    Example: If S001, S003, S005 exist, gaps are [S002, S004]
    
    Returns:
        List of missing student IDs
    """
    try:
        from flask import current_app
        
        prefix = current_app.config.get('STUDENT_ID_PREFIX', 'S')
        id_length = current_app.config.get('STUDENT_ID_LENGTH', 3)
        
        all_students = Student.query.all()
        
        if not all_students:
            return []
        
        existing_numbers = sorted([parse_student_id_number(s.student_id) for s in all_students])
        
        if not existing_numbers:
            return []
        
        # Find gaps
        gaps = []
        for i in range(existing_numbers[0], existing_numbers[-1] + 1):
            if i not in existing_numbers:
                gap_id = f"{prefix}{str(i).zfill(id_length)}"
                gaps.append(gap_id)
        
        if gaps:
            print(f"[DSA] Found {len(gaps)} gaps in student IDs")
        
        return gaps
        
    except Exception as e:
        print(f"[Gap Detection Error] {e}")
        return []

def sort_students_by_semester_and_id(students):
    """
    Sort students first by semester, then by student ID
    Useful for displaying students in organized manner
    
    Returns:
        Dictionary: {semester: [sorted_students]}
    """
    try:
        from collections import defaultdict
        
        semester_groups = defaultdict(list)
        
        # Group by semester
        for student in students:
            semester = student.current_semester or 1
            semester_groups[semester].append(student)
        
        # Sort each semester group by ID
        sorted_groups = {}
        for semester, group in semester_groups.items():
            sorted_groups[semester] = sort_students_by_id(group)
        
        print(f"[DSA] Organized students into {len(sorted_groups)} semester groups")
        return sorted_groups
        
    except Exception as e:
        print(f"[Semester Sort Error] {e}")
        return {}

def validate_student_id_format(student_id):
    """
    Validate student ID format
    Must match pattern: S001, S002, etc.
    
    Returns:
        (is_valid: bool, error_message: str)
    """
    try:
        from flask import current_app
        
        prefix = current_app.config.get('STUDENT_ID_PREFIX', 'S')
        id_length = current_app.config.get('STUDENT_ID_LENGTH', 3)
        
        # Pattern: S followed by digits
        pattern = f"^{prefix}\\d{{{id_length}}}$"
        
        if not re.match(pattern, student_id.upper()):
            return False, f"Invalid format. Expected: {prefix}{'0' * id_length} (e.g., S001)"
        
        return True, ""
        
    except Exception as e:
        print(f"[Validation Error] {e}")
        return False, "Validation error"