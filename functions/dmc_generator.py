"""
dmc_generator.py - DMC/Transcript Generation (Data Science - Pandas)
-Generate Detailed Marks Certificate
-Create student transcript
-Calculate semester-wise performance
-Export to PDF/HTML format
"""

import pandas as pd
from models import db, Student, Registration, Course
from datetime import datetime
from flask import current_app
import json

def get_student_transcript(student_id):
    """
    Generate complete academic transcript for a student
    
    Args:
        student_id: Student's database ID
    
    Returns:
        Dictionary with transcript data
    """
    try:
        student = Student.query.get(student_id)
        if not student:
            return None
        
        # Get all completed registrations
        registrations = Registration.query.filter_by(
            student_id=student_id
        ).join(Course).order_by(Course.semester.asc()).all()
        
        if not registrations:
            return {
                'student': student,
                'courses': [],
                'semester_data': {},
                'cgpa': 0.0,
                'total_credits': 0
            }
        
        # Organize by semester
        semester_data = {}
        all_courses = []
        
        for reg in registrations:
            semester = reg.course.semester
            
            if semester not in semester_data:
                semester_data[semester] = {
                    'courses': [],
                    'total_credits': 0,
                    'gpa': 0.0
                }
            
            course_info = {
                'code': reg.course.course_code,
                'name': reg.course.course_name,
                'credits': reg.course.credit_hours,
                'marks': reg.marks_obtained,
                'grade': reg.grade,
                'gpa': reg.gpa,
                'status': reg.status
            }
            
            semester_data[semester]['courses'].append(course_info)
            semester_data[semester]['total_credits'] += reg.course.credit_hours
            all_courses.append(course_info)
        
        # Calculate semester GPAs
        from functions.grading_system import get_semester_gpa, get_cumulative_gpa
        
        for semester in semester_data:
            semester_data[semester]['gpa'] = get_semester_gpa(student_id, semester)
        
        # Calculate CGPA
        cgpa = get_cumulative_gpa(student_id)
        total_credits = sum(c['credits'] for c in all_courses if c['status'] == 'completed')
        
        transcript = {
            'student': student,
            'courses': all_courses,
            'semester_data': semester_data,
            'cgpa': cgpa,
            'total_credits': total_credits,
            'generated_at': datetime.now()
        }
        
        print(f"[DMC] Generated transcript for {student.student_id}: {len(all_courses)} courses, CGPA {cgpa}")
        return transcript
        
    except Exception as e:
        print(f"[Transcript Error] {e}")
        return None

def generate_dmc(student_id, format='html'):
    """
    Generate Detailed Marks Certificate
    
    Args:
        student_id: Student's database ID
        format: 'html' or 'dict'
    
    Returns:
        HTML string or dictionary
    """
    try:
        transcript = get_student_transcript(student_id)
        
        if not transcript:
            return None
        
        student = transcript['student']
        semester_data = transcript['semester_data']
        cgpa = transcript['cgpa']
        total_credits = transcript['total_credits']
        
        if format == 'dict':
            return transcript
        
        # Generate HTML DMC
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>DMC - {student.student_id}</title>
    <style>
        body {{
            font-family: 'Times New Roman', serif;
            max-width: 800px;
            margin: 30px auto;
            padding: 20px;
            background: white;
        }}
        .header {{
            text-align: center;
            border-bottom: 3px solid #333;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .university-name {{
            font-size: 24px;
            font-weight: bold;
            color: #1a1d35;
            margin-bottom: 5px;
        }}
        .document-title {{
            font-size: 18px;
            font-weight: bold;
            color: #7269E3;
            margin-top: 10px;
        }}
        .student-info {{
            margin: 20px 0;
            background: #f9f9f9;
            padding: 15px;
            border-left: 4px solid #7269E3;
        }}
        .info-row {{
            display: flex;
            justify-content: space-between;
            margin: 5px 0;
        }}
        .label {{
            font-weight: bold;
            color: #333;
        }}
        .semester-section {{
            margin: 30px 0;
            page-break-inside: avoid;
        }}
        .semester-header {{
            background: #7269E3;
            color: white;
            padding: 10px;
            font-weight: bold;
            font-size: 16px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }}
        th {{
            background: #2d3250;
            color: white;
            padding: 10px;
            text-align: left;
            font-size: 14px;
        }}
        td {{
            padding: 8px;
            border-bottom: 1px solid #ddd;
            font-size: 13px;
        }}
        tr:hover {{
            background: #f5f5f5;
        }}
        .semester-gpa {{
            text-align: right;
            font-weight: bold;
            margin-top: 10px;
            padding: 10px;
            background: #e8f5e9;
            border-left: 4px solid #98DEA3;
        }}
        .final-summary {{
            margin-top: 40px;
            padding: 20px;
            background: linear-gradient(135deg, #7269E3, #8379e8);
            color: white;
            border-radius: 10px;
        }}
        .summary-row {{
            display: flex;
            justify-content: space-between;
            margin: 10px 0;
            font-size: 16px;
        }}
        .cgpa-display {{
            font-size: 32px;
            font-weight: bold;
            text-align: center;
            margin: 20px 0;
        }}
        .footer {{
            margin-top: 50px;
            padding-top: 20px;
            border-top: 2px solid #333;
            text-align: center;
            font-size: 12px;
            color: #666;
        }}
        @media print {{
            body {{
                margin: 0;
                padding: 20px;
            }}
            .no-print {{
                display: none;
            }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="university-name">{current_app.config.get('UNIVERSITY_NAME', 'University Name')}</div>
        <div>Student Success Management System</div>
        <div class="document-title">DETAILED MARKS CERTIFICATE (DMC)</div>
    </div>
    
    <div class="student-info">
        <div class="info-row">
            <span class="label">Student ID:</span>
            <span>{student.student_id}</span>
        </div>
        <div class="info-row">
            <span class="label">Email:</span>
            <span>{student.email}</span>
        </div>
        <div class="info-row">
            <span class="label">Current Semester:</span>
            <span>{student.current_semester}</span>
        </div>
        <div class="info-row">
            <span class="label">Enrollment Year:</span>
            <span>{student.enrollment_year or 'N/A'}</span>
        </div>
        <div class="info-row">
            <span class="label">Generated On:</span>
            <span>{datetime.now().strftime('%B %d, %Y')}</span>
        </div>
    </div>
"""
        
        # Add semester-wise data
        for semester in sorted(semester_data.keys()):
            data = semester_data[semester]
            
            html += f"""
    <div class="semester-section">
        <div class="semester-header">Semester {semester}</div>
        <table>
            <thead>
                <tr>
                    <th>Course Code</th>
                    <th>Course Name</th>
                    <th>Credits</th>
                    <th>Marks</th>
                    <th>Grade</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
"""
            
            for course in data['courses']:
                status_color = '#98DEA3' if course['status'] == 'completed' else '#FDB022'
                html += f"""
                <tr>
                    <td>{course['code']}</td>
                    <td>{course['name']}</td>
                    <td>{course['credits']}</td>
                    <td>{course['marks'] if course['marks'] is not None else 'N/A'}</td>
                    <td><strong>{course['grade'] or 'N/A'}</strong></td>
                    <td style="color: {status_color};">{course['status'].upper()}</td>
                </tr>
"""
            
            html += f"""
            </tbody>
        </table>
        <div class="semester-gpa">
            Semester Credits: {data['total_credits']} | 
            Semester GPA: <strong>{data['gpa']:.2f}</strong>
        </div>
    </div>
"""
        
        # Final summary
        html += f"""
    <div class="final-summary">
        <div class="summary-row">
            <span>Total Credits Completed:</span>
            <span><strong>{total_credits}</strong></span>
        </div>
        <div class="cgpa-display">
            Cumulative GPA (CGPA): {cgpa:.2f}
        </div>
    </div>
    
    <div class="footer">
        <p>This is a computer-generated document from SSMS.</p>
        <p>Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}</p>
    </div>
    
    <div class="no-print" style="text-align: center; margin-top: 30px;">
        <button onclick="window.print()" style="padding: 10px 30px; background: #7269E3; color: white; border: none; border-radius: 5px; cursor: pointer; font-size: 16px;">
            Print DMC
        </button>
    </div>
</body>
</html>
"""
        
        print(f"[DMC] Generated HTML DMC for {student.student_id}")
        return html
        
    except Exception as e:
        print(f"[DMC Generation Error] {e}")
        return None

def export_transcript_to_csv(student_id, filepath=None):
    """
    Export transcript to CSV file
    
    Returns:
        CSV file path
    """
    try:
        transcript = get_student_transcript(student_id)
        
        if not transcript:
            return None
        
        # Convert to DataFrame
        courses_data = []
        for course in transcript['courses']:
            courses_data.append(course)
        
        df = pd.DataFrame(courses_data)
        
        if filepath is None:
            student = transcript['student']
            filepath = f"transcript_{student.student_id}_{datetime.now().strftime('%Y%m%d')}.csv"
        
        df.to_csv(filepath, index=False)
        print(f"[DMC] Exported transcript to {filepath}")
        return filepath
        
    except Exception as e:
        print(f"[CSV Export Error] {e}")
        return None

def get_semester_summary(student_id, semester):
    """
    Get summary for a specific semester
    
    Returns:
        Dictionary with semester data
    """
    try:
        transcript = get_student_transcript(student_id)
        
        if not transcript or semester not in transcript['semester_data']:
            return None
        
        return transcript['semester_data'][semester]
        
    except Exception as e:
        print(f"[Semester Summary Error] {e}")
        return None