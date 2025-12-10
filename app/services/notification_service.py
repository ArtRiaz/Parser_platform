"""Notification service for sending emails and Slack messages"""

from typing import Dict, Any, List
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import httpx

from app.core.config import get_settings
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)


class NotificationService:
    """Service for sending notifications via email and Slack"""
    
    def __init__(self):
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD
        self.from_email = settings.NOTIFICATION_FROM_EMAIL
        
        self.slack_webhook_url = settings.SLACK_WEBHOOK_URL
        
        self.email_enabled = settings.NOTIFICATION_EMAIL_ENABLED
        self.slack_enabled = settings.NOTIFICATION_SLACK_ENABLED
    
    # ==================== Email ====================
    
    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        html: bool = False
    ) -> bool:
        """Send email notification"""
        
        if not self.email_enabled:
            logger.debug("Email notifications disabled")
            return False
        
        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = self.from_email
            msg['To'] = to
            msg['Subject'] = subject
            
            if html:
                msg.attach(MIMEText(body, 'html'))
            else:
                msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            
            logger.info(
                "Email sent successfully",
                extra={"to": to, "subject": subject}
            )
            return True
        
        except Exception as e:
            logger.error(
                "Failed to send email",
                exc_info=True,
                extra={"to": to, "error": str(e)}
            )
            return False
    
    # ==================== Slack ====================
    
    def send_slack(self, message: str, blocks: List[Dict] = None) -> bool:
        """Send Slack notification"""
        
        if not self.slack_enabled:
            logger.debug("Slack notifications disabled")
            return False
        
        try:
            payload = {"text": message}
            if blocks:
                payload["blocks"] = blocks
            
            response = httpx.post(
                self.slack_webhook_url,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            logger.info("Slack notification sent successfully")
            return True
        
        except Exception as e:
            logger.error(
                "Failed to send Slack notification",
                exc_info=True,
                extra={"error": str(e)}
            )
            return False
    
    # ==================== High-level helpers ====================
    
    def notify_proforma_completed(
        self,
        proforma_id: str,
        filename: str,
        status: str,
        user_email: str
    ) -> None:
        """Notify user that proforma processing completed"""
        
        subject = f"Проформа обработана: {filename}"
        body = f"""
Привет!

Проформа "{filename}" успешно обработана.

Статус: {status}
ID: {proforma_id}

Вы можете просмотреть результаты в системе.
"""
        
        self.send_email(user_email, subject, body)
        
        # Slack notification
        slack_message = f"✅ Проформа обработана: {filename} (статус: {status})"
        self.send_slack(slack_message)
    
    def notify_proforma_failed(
        self,
        proforma_id: str,
        filename: str,
        error: str,
        user_email: str
    ) -> None:
        """Notify user that proforma processing failed"""
        
        subject = f"Ошибка обработки проформы: {filename}"
        body = f"""
Привет!

При обработке проформы "{filename}" произошла ошибка.

ID: {proforma_id}
Ошибка: {error}

Пожалуйста, проверьте файл и попробуйте снова.
"""
        
        self.send_email(user_email, subject, body)
        
        # Slack notification
        slack_message = f"❌ Ошибка обработки проформы: {filename}\nОшибка: {error}"
        self.send_slack(slack_message)


__all__ = ["NotificationService"]