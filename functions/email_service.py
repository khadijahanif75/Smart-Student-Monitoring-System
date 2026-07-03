"""
email_service.py - Email Notification System (Computer Networks - SMTP)
-Password reset emails
-Registration confirmation
-Approval notifications
-IP change alerts
-Result announcements
-General announcements
"""

from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer
from flask import url_for, current_app
from datetime import datetime

mail = Mail()

def init_mail(app):
    """Initialize Flask-Mail"""
    mail.init_app(app)
    print("=" * 70)
    print("SMTP Mail Service Initialized")
    print(f"  Server: {app.config['MAIL_SERVER']}:{app.config['MAIL_PORT']}")
    print("=" * 70)

def generate_reset_token(email):
    """Generate secure token with HMAC"""
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt=current_app.config['SECURITY_PASSWORD_SALT'])

def verify_reset_token(token, max_age=3600):
    """Verify token and check expiry"""
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = serializer.loads(token, salt=current_app.config['SECURITY_PASSWORD_SALT'], max_age=max_age)
        return email
    except Exception as e:
        print(f"[Token Error] {str(e)}")
        return None

def send_reset_email(user_email, reset_url):
    """Send password reset email"""
    try:
        msg = Message(
            subject="🔐 Password Reset - SSMS",
            recipients=[user_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, #7269E3, #8379e8); padding: 30px; text-align: center;">
                <h1 style="color: white; margin: 0; font-size: 28px;">🔐 Password Reset</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Assalam-o-Alaikum,</p>
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 25px 0;">
                    We received a request to reset your SSMS password.
                    Click the button below to reset your password:
                </p>
                <table width="100%" cellpadding="0" cellspacing="0" border="0">
                    <tr>
                        <td align="center" style="padding: 20px 0;">
                            <a href="{reset_url}" style="display: inline-block; padding: 15px 40px; background-color: #7269E3; color: #ffffff; text-decoration: none; font-size: 16px; font-weight: 600; border-radius: 8px;">
                                Reset Password Now
                            </a>
                            <p>
                                <small style="color: #999; font-size: 12px;">This link will expire in 1 hour.</small>
                            </p>
                            <p>
                                Thank you,<br>
                                The SSMS Team
                            </p>
                        </td>
                    </tr>
                </table>
                <p style="color: #666; font-size: 14px; margin: 20px 0 0 0;">
                    Or copy this link: <a href="{reset_url}" style="color: #7269E3; word-break: break-all;">{reset_url}</a>
                </p>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Smart Student Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        msg.body = f"Reset your password: {reset_url}"
        mail.send(msg)
        print(f"[SMTP] ✅ Password reset email sent to {user_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False

def send_registration_email(user_email, student_id):
    """Send registration confirmation email"""
    try:
        msg = Message(
            subject="✅ Registration Received - SSMS",
            recipients=[user_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, #98DEA3, #a8e8b3); padding: 30px; text-align: center;">
                <h1 style="color: #1a1d35; margin: 0; font-size: 28px;">✅ Registration Received!</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Assalam-o-Alaikum,</p>
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">
                    Thank you for registering with <strong>SSMS</strong>!
                </p>
                <table width="100%" cellpadding="15" cellspacing="0" border="0" style="background: #f0f7ff; border-left: 4px solid #7269E3; border-radius: 8px; margin: 20px 0;">
                    <tr>
                        <td>
                            <p style="margin: 0 0 10px 0; color: #333; font-size: 14px;"><strong>📋 Registration Details:</strong></p>
                            <p style="margin: 5px 0; color: #666; font-size: 14px;">
                                <strong>User ID/ Username:</strong> {student_id}<br>
                                <strong>Email:</strong> {user_email}<br>
                                <strong>Status:</strong> <span style="color: #FDB022; font-weight: 600;">Pending Admin Approval</span>
                            </p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Smart Student Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        mail.send(msg)
        print(f"[SMTP] ✅ Registration email sent to {user_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False

def send_approval_email(user_email, student_id):
    """Send approval notification email"""
    try:
        login_url = url_for('login', _external=True)
        
        msg = Message(
            subject="🎉 Account Approved - SSMS",
            recipients=[user_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, #7269E3, #8379e8); padding: 30px; text-align: center;">
                <h1 style="color: white; margin: 0; font-size: 28px;">🎉 Account Approved!</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Assalam-o-Alaikum,</p>
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">
                    Great news! Your <strong>SSMS</strong> account has been approved.
                </p>
                <table width="100%" cellpadding="0" cellspacing="0" border="0">
                    <tr>
                        <td align="center" style="padding: 20px 0;">
                            <a href="{login_url}" style="display: inline-block; padding: 15px 40px; background-color: #7269E3; color: #ffffff; text-decoration: none; font-size: 16px; font-weight: 600; border-radius: 8px;">
                                Login to SSMS Now
                            </a>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Smart Student Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        mail.send(msg)
        print(f"[SMTP] ✅ Approval email sent to {user_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False

def send_ip_change_alert(user_email, username, old_ip, new_ip, device_info):
    """NEW: Send alert when IP address changes (Computer Networks)"""
    try:
        msg = Message(
            subject="🔔 Security Alert: New Login from Different Location - SSMS",
            recipients=[user_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, #FF6B6B, #ff8787); padding: 30px; text-align: center;">
                <h1 style="color: white; margin: 0; font-size: 28px;">🔔 Security Alert</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Assalam-o-Alaikum <strong>{username}</strong>,</p>
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">
                    We detected a login to your SSMS account from a <strong>different IP address</strong>.
                </p>
                <table width="100%" cellpadding="15" cellspacing="0" border="0" style="background: #fff3cd; border-left: 4px solid #FDB022; border-radius: 8px; margin: 20px 0;">
                    <tr>
                        <td>
                            <p style="margin: 0 0 10px 0; color: #333; font-size: 14px;"><strong>🔍 Login Details:</strong></p>
                            <p style="margin: 5px 0; color: #666; font-size: 14px;">
                                <strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br>
                                <strong>Previous IP:</strong> {old_ip}<br>
                                <strong>New IP:</strong> {new_ip}<br>
                                <strong>Device:</strong> {device_info}
                            </p>
                        </td>
                    </tr>
                </table>
                <table width="100%" cellpadding="15" cellspacing="0" border="0" style="background: #ffe6e6; border-left: 4px solid #FF6B6B; border-radius: 4px; margin: 20px 0;">
                    <tr>
                        <td>
                            <p style="margin: 0 0 10px 0; color: #333; font-size: 14px;"><strong>⚠️ Was this you?</strong></p>
                            <p style="margin: 0; color: #666; font-size: 14px;">
                                If this was you, you can ignore this message. If you don't recognize this activity, please change your password immediately and contact your administrator.
                            </p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Student Success Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        mail.send(msg)
        print(f"[SMTP] ✅ IP change alert sent to {user_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False

def send_result_announcement(student_email, student_name, course_name, marks, grade, announcement_content):
    """NEW: Send personalized result announcement to individual student"""
    try:
        msg = Message(
            subject=f"📊 Results Published: {course_name} - SSMS",
            recipients=[student_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER'][1] if isinstance(current_app.config['MAIL_DEFAULT_SENDER'], tuple) else current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, #7269E3, #8379e8); padding: 30px; text-align: center;">
                <h1 style="color: white; margin: 0; font-size: 28px;">📊 Results Published</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Dear <strong>{student_name}</strong>,</p>
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">
                    Your results for <strong>{course_name}</strong> have been published.
                </p>
                <table width="100%" cellpadding="15" cellspacing="0" border="0" style="background: #e8f5e9; border-left: 4px solid #98DEA3; border-radius: 8px; margin: 20px 0;">
                    <tr>
                        <td>
                            <p style="margin: 0 0 10px 0; color: #333; font-size: 14px;"><strong>📈 Your Results:</strong></p>
                            <p style="margin: 5px 0; color: #666; font-size: 14px;">
                                <strong>Course:</strong> {course_name}<br>
                                <strong>Marks Obtained:</strong> {marks}<br>
                                <strong>Grade:</strong> <span style="color: #7269E3; font-weight: 700; font-size: 18px;">{grade}</span>
                            </p>
                        </td>
                    </tr>
                </table>
                <div style="background: #f0f7ff; padding: 15px; border-radius: 8px; margin: 20px 0;">
                    <p style="margin: 0; color: #666; font-size: 14px; line-height: 1.6;">
                        {announcement_content}
                    </p>
                </div>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Student Success Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        mail.send(msg)
        print(f"[SMTP] ✅ Result announcement sent to {student_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False

def send_announcement_notification(recipient_email, recipient_name, title, content, priority='normal'):
    """NEW: Send general announcement notification"""
    try:
        priority_colors = {
            'normal': '#7269E3',
            'high': '#FDB022',
            'urgent': '#FF6B6B'
        }
        
        priority_icons = {
            'normal': '📢',
            'high': '⚠️',
            'urgent': '🚨'
        }
        
        color = priority_colors.get(priority, '#7269E3')
        icon = priority_icons.get(priority, '📢')
        
        msg = Message(
            subject=f"{icon} Announcement: {title} - SSMS",
            recipients=[recipient_email],
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        msg.html = f"""
<!DOCTYPE html>
<html>
<body style="margin: 0; padding: 20px; font-family: Arial, sans-serif; background-color: #f4f4f4;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
        <tr>
            <td style="background: linear-gradient(135deg, {color}, {color}ee); padding: 30px; text-align: center;">
                <h1 style="color: white; margin: 0; font-size: 28px;">{icon} Announcement</h1>
            </td>
        </tr>
        <tr>
            <td style="padding: 40px 30px;">
                <p style="color: #333; font-size: 16px; line-height: 1.6; margin: 0 0 15px 0;">Dear <strong>{recipient_name}</strong>,</p>
                <h2 style="color: {color}; font-size: 20px; margin: 20px 0;">{title}</h2>
                <div style="background: #f9f9f9; padding: 20px; border-radius: 8px; border-left: 4px solid {color};">
                    <p style="margin: 0; color: #333; font-size: 15px; line-height: 1.8;">
                        {content}
                    </p>
                </div>
            </td>
        </tr>
        <tr>
            <td style="background: #f9f9f9; padding: 20px; text-align: center;">
                <p style="margin: 0; color: #999; font-size: 12px;">SSMS - Smart Student Management System</p>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        mail.send(msg)
        print(f"[SMTP] ✅ Announcement sent to {recipient_email}")
        return True
    except Exception as e:
        print(f"[Email Error] ❌ {str(e)}")
        return False