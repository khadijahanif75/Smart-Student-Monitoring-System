"""
Announcement System - FIXED VERSION
✅ Create announcements
✅ Target specific audiences
✅ Send email notifications
✅ Handle result announcements
✅ Better debugging and error handling
"""

from models import db, Announcement, Student, Course, Registration, Teacher
from functions.email_service import send_result_announcement, send_announcement_notification
from datetime import datetime, timedelta
from flask import current_app

def create_announcement(creator_id, creator_type, title, content, 
                       target_audience='all', course_id=None, semester=None,
                       is_result_announcement=False, priority='normal'):
    """
    Create a new announcement
    
    Args:
        creator_id: User ID of creator
        creator_type: 'teacher' or 'admin'
        title: Announcement title
        content: Announcement content
        target_audience: 'all', 'course', or 'semester'
        course_id: Course ID if targeting specific course
        semester: Semester number if targeting specific semester
        is_result_announcement: Boolean
        priority: 'normal', 'high', or 'urgent'
    
    Returns:
        Announcement object
    """
    try:
        # Calculate expiry date
        expiry_days = current_app.config.get('ANNOUNCEMENT_EXPIRY_DAYS', 30)
        utc_time = datetime.utcnow()
        pk_time = utc_time + timedelta(hours=5)
        expires_at = pk_time + timedelta(days=expiry_days)
        
        # Get teacher_id if creator is teacher
        teacher_id = None
        if creator_type == 'teacher':
            teacher = Teacher.query.filter_by(user_id=creator_id).first()
            if teacher:
                teacher_id = teacher.id
        
        announcement = Announcement(
            creator_id=creator_id,
            creator_type=creator_type,
            teacher_id=teacher_id,
            title=title,
            content=content,
            target_audience=target_audience,
            course_id=course_id,
            semester=semester,
            is_result_announcement=is_result_announcement,
            priority=priority,
            expires_at=expires_at,
            is_active=True
        )
        
        db.session.add(announcement)
        db.session.commit()
        
        print(f"[Announcement] ✅ Created: '{title}' for {target_audience}")
        return announcement
        
    except Exception as e:
        print(f"[Announcement Creation Error] ❌ {e}")
        db.session.rollback()
        return None

def get_student_announcements(student_id, include_expired=False):
    """
    Get all announcements relevant to a student
    
    Args:
        student_id: Student's database ID
        include_expired: Include expired announcements
    
    Returns:
        List of Announcement objects
    """
    try:
        student = Student.query.get(student_id)
        if not student:
            print(f"[Announcement] ⚠️ Student {student_id} not found")
            return []
        
        # Get student's courses
        registrations = Registration.query.filter_by(student_id=student_id).all()
        course_ids = [reg.course_id for reg in registrations]
        
        # Build query
        query = Announcement.query.filter(Announcement.is_active == True)
        
        if not include_expired:
            query = query.filter(
                db.or_(
                    Announcement.expires_at == None,
                    Announcement.expires_at > datetime.utcnow()
                )
            )
        
        # Filter by target audience
        query = query.filter(
            db.or_(
                Announcement.target_audience == 'all',
                db.and_(
                    Announcement.target_audience == 'course',
                    Announcement.course_id.in_(course_ids)
                ),
                db.and_(
                    Announcement.target_audience == 'semester',
                    Announcement.semester == student.current_semester
                )
            )
        )
        
        announcements = query.order_by(
            Announcement.priority.desc(),
            Announcement.created_at.desc()
        ).all()
        
        print(f"[Announcement] Found {len(announcements)} announcements for student {student.student_id}")
        return announcements
        
    except Exception as e:
        print(f"[Get Announcements Error] ❌ {e}")
        return []

def send_announcement_emails(announcement_id):
    """
    Send email notifications for an announcement
    ✅ FIXED: Better debugging and error handling
    
    Args:
        announcement_id: Announcement database ID
    
    Returns:
        Number of emails sent
    """
    try:
        print(f"[Announcement] 📧 Starting email send for announcement #{announcement_id}")
        
        announcement = Announcement.query.get(announcement_id)
        if not announcement:
            print(f"[Announcement] ❌ Announcement #{announcement_id} not found")
            return 0
        
        # Determine recipients
        recipients = []
        
        if announcement.target_audience == 'all':
            # All active students
            students = Student.query.filter_by(is_active=True).all()
            recipients = [(s.email, s.student_id) for s in students if s.email]
            print(f"[Announcement] 📋 Target: ALL students → {len(recipients)} recipients")
            
        elif announcement.target_audience == 'course':
            # Students in specific course
            if announcement.course_id:
                registrations = Registration.query.filter_by(
                    course_id=announcement.course_id,
                    status='active'
                ).all()
                
                print(f"[Announcement] 📋 Found {len(registrations)} registrations for course #{announcement.course_id}")
                
                for reg in registrations:
                    student = reg.student
                    if student and student.email and student.is_active:
                        recipients.append((student.email, student.student_id))
                
                print(f"[Announcement] 📋 Target: COURSE → {len(recipients)} recipients")
            else:
                print(f"[Announcement] ⚠️ No course_id specified for course announcement")
                
        elif announcement.target_audience == 'semester':
            # Students in specific semester
            if announcement.semester:
                students = Student.query.filter_by(
                    current_semester=announcement.semester,
                    is_active=True
                ).all()
                recipients = [(s.email, s.student_id) for s in students if s.email]
                print(f"[Announcement] 📋 Target: SEMESTER {announcement.semester} → {len(recipients)} recipients")
            else:
                print(f"[Announcement] ⚠️ No semester specified for semester announcement")
        
        if not recipients:
            print(f"[Announcement] ⚠️ No recipients found for '{announcement.title}'")
            return 0
        
        # Send emails
        sent_count = 0
        failed_count = 0
        
        if announcement.is_result_announcement:
            # ✅ FIXED: Better result announcement handling
            course = Course.query.get(announcement.course_id) if announcement.course_id else None
            course_name = course.course_name if course else "Course"
            
            print(f"[Announcement] 📊 Sending RESULT announcements for {course_name}")
            
            for email, student_name in recipients:
                try:
                    # Get student's result for this course
                    student = Student.query.filter_by(student_id=student_name).first()
                    if not student:
                        print(f"[Announcement] ⚠️ Student {student_name} not found")
                        failed_count += 1
                        continue
                    
                    # ✅ FIXED: Better grade calculation
                    registration = Registration.query.filter_by(
                        student_id=student.id,
                        course_id=announcement.course_id
                    ).first()
                    
                    if not registration:
                        print(f"[Announcement] ⚠️ No registration found for {student_name}")
                        failed_count += 1
                        continue
                    
                    # ✅ Calculate marks and grade
                    marks = registration.marks_obtained if registration.marks_obtained else 0
                    
                    # Calculate grade if not set
                    if not registration.grade:
                        if marks >= 90:
                            grade = 'A+'
                        elif marks >= 85:
                            grade = 'A'
                        elif marks >= 80:
                            grade = 'A-'
                        elif marks >= 75:
                            grade = 'B+'
                        elif marks >= 70:
                            grade = 'B'
                        elif marks >= 65:
                            grade = 'B-'
                        elif marks >= 60:
                            grade = 'C+'
                        elif marks >= 55:
                            grade = 'C'
                        elif marks >= 50:
                            grade = 'C-'
                        else:
                            grade = 'F'
                    else:
                        grade = registration.grade
                    
                    # Send result email
                    success = send_result_announcement(
                        email,
                        student_name,
                        course_name,
                        marks,
                        grade,
                        announcement.content
                    )
                    
                    if success:
                        sent_count += 1
                        print(f"[Announcement] ✅ Result sent to {student_name} ({email})")
                    else:
                        failed_count += 1
                        print(f"[Announcement] ❌ Failed to send to {student_name}")
                        
                except Exception as e:
                    failed_count += 1
                    print(f"[Announcement] ❌ Error sending to {student_name}: {e}")
        else:
            # ✅ FIXED: Better general announcement handling
            print(f"[Announcement] 📢 Sending GENERAL announcements")
            
            for email, student_name in recipients:
                try:
                    success = send_announcement_notification(
                        email,
                        student_name,
                        announcement.title,
                        announcement.content,
                        announcement.priority
                    )
                    
                    if success:
                        sent_count += 1
                        print(f"[Announcement] ✅ Sent to {student_name} ({email})")
                    else:
                        failed_count += 1
                        print(f"[Announcement] ❌ Failed to send to {student_name}")
                        
                except Exception as e:
                    failed_count += 1
                    print(f"[Announcement] ❌ Error sending to {student_name}: {e}")
        
        # Final summary
        print(f"[Announcement] 📊 Summary for '{announcement.title}':")
        print(f"  ✅ Sent: {sent_count}")
        print(f"  ❌ Failed: {failed_count}")
        print(f"  📋 Total Recipients: {len(recipients)}")
        
        return sent_count
        
    except Exception as e:
        print(f"[Send Announcement Emails Error] ❌ {e}")
        import traceback
        traceback.print_exc()
        return 0

def mark_announcement_as_read(announcement_id, student_id):
    """
    Mark announcement as read by student (future enhancement)
    Can be extended to track read status
    """
    # TODO: Implement read tracking if needed
    pass

def delete_expired_announcements():
    """
    Clean up expired announcements
    
    Returns:
        Number of announcements deleted
    """
    try:
        expired = Announcement.query.filter(
            Announcement.expires_at < datetime.utcnow(),
            Announcement.is_active == True
        ).all()
        
        count = len(expired)
        
        for announcement in expired:
            announcement.is_active = False
        
        db.session.commit()
        
        print(f"[Announcement] 🗑️ Marked {count} announcements as inactive")
        return count
        
    except Exception as e:
        print(f"[Delete Expired Error] ❌ {e}")
        db.session.rollback()
        return 0

def get_course_announcements(course_id, active_only=True):
    """
    Get all announcements for a specific course
    
    Returns:
        List of Announcement objects
    """
    try:
        query = Announcement.query.filter_by(
            course_id=course_id,
            target_audience='course'
        )
        
        if active_only:
            query = query.filter(Announcement.is_active == True)
        
        announcements = query.order_by(Announcement.created_at.desc()).all()
        
        print(f"[Announcement] Found {len(announcements)} announcements for course #{course_id}")
        return announcements
        
    except Exception as e:
        print(f"[Course Announcements Error] ❌ {e}")
        return []