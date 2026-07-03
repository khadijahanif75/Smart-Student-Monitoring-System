"""
security_manager.py - IP Tracking & Security (Computer Networks)
-Log user sessions with IP and device info
-Detect IP changes
-Track suspicious login patterns
Get device and location information
"""

from flask import request
from datetime import datetime, timedelta
from models import db, SessionLog
import re

def get_device_info():
    """Extract device information from User-Agent header"""
    try:
        user_agent = request.headers.get('User-Agent', 'Unknown')
        
        # Parse browser
        browser = 'Unknown'
        if 'Chrome' in user_agent:
            browser = 'Chrome'
        elif 'Firefox' in user_agent:
            browser = 'Firefox'
        elif 'Safari' in user_agent and 'Chrome' not in user_agent:
            browser = 'Safari'
        elif 'Edge' in user_agent:
            browser = 'Edge'
        elif 'MSIE' in user_agent or 'Trident' in user_agent:
            browser = 'Internet Explorer'
        
        # Parse OS
        os_name = 'Unknown'
        if 'Windows' in user_agent:
            os_name = 'Windows'
        elif 'Mac OS' in user_agent:
            os_name = 'MacOS'
        elif 'Linux' in user_agent:
            os_name = 'Linux'
        elif 'Android' in user_agent:
            os_name = 'Android'
        elif 'iPhone' in user_agent or 'iPad' in user_agent:
            os_name = 'iOS'
        
        return f"{browser} on {os_name}"
    except Exception as e:
        print(f"[Device Info Error] {e}")
        return "Unknown Device"

def get_location_from_ip(ip_address):
    """
    Get approximate location from IP address (optional - requires external API)
    For basic version, return None. Can be enhanced with IP geolocation API.
    """
    return None

def log_session(user_id, ip_address=None, device_info=None):
    """Log user session with IP and device information"""
    try:
        if ip_address is None:
            ip_address = request.remote_addr or 'Unknown'
        
        if device_info is None:
            device_info = get_device_info()
        
        location = get_location_from_ip(ip_address)
        
        # Create session log
        session_log = SessionLog(
            user_id=user_id,
            ip_address=ip_address,
            device_info=device_info,
            location=location,
            login_time=datetime.utcnow(),
            is_suspicious=False
        )
        
        db.session.add(session_log)
        db.session.commit()
        
        print(f"[Security] Session logged: User {user_id} from {ip_address} ({device_info})")
        return session_log
        
    except Exception as e:
        print(f"[Session Log Error] {e}")
        db.session.rollback()
        return None

def check_ip_change(user_id, current_ip):
    """
    Check if user's IP has changed from last login
    Returns: (has_changed: bool, old_ip: str, should_alert: bool)
    """
    try:
        # Get last session (excluding current one)
        last_session = SessionLog.query.filter_by(
            user_id=user_id
        ).order_by(
            SessionLog.login_time.desc()
        ).offset(1).first()
        
        if not last_session:
            # First time login
            return False, None, False
        
        old_ip = last_session.ip_address
        
        if old_ip != current_ip:
            print(f"[Security] IP change detected for User {user_id}: {old_ip} → {current_ip}")
            return True, old_ip, True
        
        return False, old_ip, False
        
    except Exception as e:
        print(f"[IP Check Error] {e}")
        return False, None, False

def is_suspicious_login(user_id, lookback_hours=1):
    """
    Detect suspicious login patterns
    Returns True if user logged in from multiple different IPs recently
    """
    try:
        from flask import current_app
        threshold = current_app.config.get('MAX_SUSPICIOUS_LOGINS', 3)
        
        # Get recent sessions
        since_time = datetime.utcnow() - timedelta(hours=lookback_hours)
        recent_sessions = SessionLog.query.filter(
            SessionLog.user_id == user_id,
            SessionLog.login_time >= since_time
        ).all()
        
        # Count unique IPs
        unique_ips = set(session.ip_address for session in recent_sessions)
        
        if len(unique_ips) >= threshold:
            print(f"[Security] ⚠️ Suspicious activity detected for User {user_id}: {len(unique_ips)} different IPs in {lookback_hours}h")
            return True
        
        return False
        
    except Exception as e:
        print(f"[Suspicious Login Check Error] {e}")
        return False

def mark_session_suspicious(session_id):
    """Mark a session as suspicious"""
    try:
        session = SessionLog.query.get(session_id)
        if session:
            session.is_suspicious = True
            db.session.commit()
            print(f"[Security] Session {session_id} marked as suspicious")
            return True
        return False
    except Exception as e:
        print(f"[Mark Suspicious Error] {e}")
        db.session.rollback()
        return False
    
def send_suspicious_login_email(recipient_email, username, new_ip):
    """
    Send email alert for suspicious login from new IP
    """
    try:
        from flask import current_app
        from flask_mail import Message, Mail
        
        mail = Mail(current_app)
        
        msg = Message(
            subject='🔐 Security Alert: New Login from Different Location',
            recipients=[recipient_email],
            html=f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; background: #f5f5f5;">
                <div style="background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <h1 style="color: #FF6B6B; margin: 0;">🔐 Security Alert</h1>
                    </div>
                    
                    <div style="background: #fff3cd; border-left: 4px solid #FDB022; padding: 15px; margin-bottom: 20px;">
                        <p style="margin: 0; color: #856404;">
                            <strong>⚠️ Warning:</strong> Your account was accessed from a new location or device.
                        </p>
                    </div>
                    
                    <div style="margin-bottom: 20px;">
                        <p style="color: #333; line-height: 1.6;">
                            Hello <strong>{username}</strong>,
                        </p>
                        <p style="color: #333; line-height: 1.6;">
                            We detected a login to your account from a <strong>new IP address</strong>:
                        </p>
                    </div>
                    
                    <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin-bottom: 20px;">
                        <p style="margin: 5px 0; color: #555;">
                            <strong>📍 IP Address:</strong> {new_ip}
                        </p>
                        <p style="margin: 5px 0; color: #555;">
                            <strong>⏰ Time:</strong> Just now
                        </p>
                    </div>
                    
                    <div style="background: #d4edda; border-left: 4px solid #28a745; padding: 15px; margin-bottom: 20px;">
                        <p style="margin: 0; color: #155724;">
                            <strong>✅ Was this you?</strong><br>
                            If you recognize this activity, you can safely ignore this email.
                        </p>
                    </div>
                    
                    <div style="background: #f8d7da; border-left: 4px solid #dc3545; padding: 15px; margin-bottom: 20px;">
                        <p style="margin: 0; color: #721c24;">
                            <strong>🚨 Not you?</strong><br>
                            Someone else may have accessed your account. Please change your password immediately and contact support.
                        </p>
                    </div>
                    
                    <div style="text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd;">
                        <p style="color: #888; font-size: 12px; margin: 0;">
                            This is an automated security alert from Student Success Management System.
                        </p>
                    </div>
                </div>
            </div>
            """
        )
        
        mail.send(msg)
        print(f"[SECURITY] ✅ Suspicious login email sent to {recipient_email}")
        return True
        
    except Exception as e:
        print(f"[SECURITY] ❌ Email failed: {e}")
        return False