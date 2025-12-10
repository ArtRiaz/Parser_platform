from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx
from celery import Task

from app.core.config import get_settings
from app.db.repositories.proforma_repo import SyncProformaRepository
from app.db.session import get_db_context_sync
from app.tasks.celery_app import celery_app
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)


# ============================================================
#   Helpers
# ============================================================

def _to_primitive(obj: Any) -> Any:
    """
    Преобразовать объект в JSON-/log-safe вид:
    - datetime -> isoformat
    - объекты c dict()/model_dump() -> dict
    - list/tuple/set -> рекурсивно
    - dict -> рекурсивно
    """
    if obj is None:
        return None

    if isinstance(obj, (str, int, float, bool)):
        return obj

    if isinstance(obj, datetime):
        return obj.isoformat()

    if isinstance(obj, (list, tuple, set)):
        return [_to_primitive(x) for x in obj]

    if isinstance(obj, dict):
        return {str(k): _to_primitive(v) for k, v in obj.items()}

    # Pydantic v2 / v1
    if hasattr(obj, "model_dump"):
        return _to_primitive(obj.model_dump())
    if hasattr(obj, "dict"):
        return _to_primitive(obj.dict())

    # Fallback
    return str(obj)


def render_email_template(template: str, context: Dict[str, Any]) -> str:
    """Простой плейсхолдер для шаблонов (можно заменить на Jinja2)."""
    ctx = {k: _to_primitive(v) for k, v in (context or {}).items()}

    if template == "processing_result":
        return f"""
        <html>
        <body>
            <h2>Proforma Processing Result</h2>
            <p><strong>Proforma ID:</strong> {ctx.get('proforma_id')}</p>
            <p><strong>Status:</strong> {ctx.get('status')}</p>
            {f"<p><strong>Error:</strong> {ctx.get('error')}</p>" if ctx.get('error') else ""}
        </body>
        </html>
        """

    if template == "daily_report":
        stats = ctx.get("stats", {}) or {}
        return f"""
        <html>
        <body>
            <h2>Daily Report - {ctx.get('date')}</h2>
            <p><strong>Total processed:</strong> {stats.get('total', 0)}</p>
            <p><strong>Success:</strong> {stats.get('success', 0)}</p>
            <p><strong>Failed:</strong> {stats.get('failed', 0)}</p>
            <p><strong>With alerts:</strong> {stats.get('with_alerts', 0)}</p>
        </body>
        </html>
        """

    return "<html><body>Template not found</body></html>"


# ============================================================
#   Base Task
# ============================================================

class NotificationTask(Task):
    """Базовый notification-таск с autoretry и структурным логированием."""

    autoretry_for = (Exception,)
    retry_backoff = True   # exponential backoff
    retry_jitter = True    # jitter, чтобы не стрельнули все разом
    retry_kwargs = {"max_retries": 3}

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error(
            "Notification task failed",
            extra={
                "task_id": task_id,
                "task_name": self.name,
                "error": str(exc),
            },
        )


# ============================================================
#   Processing Notification Aggregator
# ============================================================

@celery_app.task(
    bind=True,
    base=NotificationTask,
    name="app.tasks.notification_tasks.send_processing_notification",
)
def send_processing_notification(
    self,
    proforma_id: str,
    status: str,
    user_id: Optional[str] = None,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
):
    """
    High-level dispatcher результата обработки проформы.
    Фан-аут:
      - email (если включён)
      - Slack (если включён)
      - внешние webhooks (если включены)
    """

    logger.info(
        "Sending processing notification",
        extra={
            "proforma_id": proforma_id,
            "status": status,
            "user_id": user_id,
        },
    )

    safe_result = _to_primitive(result) if result is not None else None

    # Email
    if settings.NOTIFICATION_EMAIL_ENABLED and user_id:
        send_email_notification.delay(
            user_id=user_id,
            subject=f"Proforma Processing {status.title()}",
            template="processing_result",
            context={
                "proforma_id": proforma_id,
                "status": status,
                "result": safe_result,
                "error": error,
            },
        )

    # Slack
    if settings.NOTIFICATION_SLACK_ENABLED and settings.SLACK_WEBHOOK_URL:
        alerts_count = 0
        if isinstance(result, dict):
            alerts = result.get("alerts") or []
            try:
                alerts_count = len(alerts)
            except TypeError:
                alerts_count = 0

        send_slack_notification.delay(
            message=f"🚀 Proforma {proforma_id}: {status}",
            context={
                "proforma_id": proforma_id,
                "status": status,
                "has_errors": error is not None,
                "alerts_count": alerts_count,
            },
        )

    # Webhook
    if settings.WEBHOOK_ENABLED:
        send_webhook_notification.delay(
            event="proforma.processed",
            data={
                "proforma_id": proforma_id,
                "status": status,
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat(),
                "result": safe_result,
                "error": error,
            },
        )

    return {"success": True}


# ============================================================
#   Email Notifications
# ============================================================

@celery_app.task(
    bind=True,
    base=NotificationTask,
    name="app.tasks.notification_tasks.send_email_notification",
)
def send_email_notification(
    self,
    user_id: str,
    subject: str,
    template: str,
    context: Dict[str, Any],
):
    """Отправка email-уведомления через SMTP."""

    if not settings.NOTIFICATION_EMAIL_ENABLED:
        logger.info("Email notifications are disabled")
        return

    # TODO: заменить на реальный поиск пользователя в БД
    user_email = f"user-{user_id}@example.com"

    html_content = render_email_template(template, context)

    try:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.NOTIFICATION_FROM_EMAIL
        msg["To"] = user_email

        msg.attach(MIMEText(html_content, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)

        logger.info(
            "Email notification sent",
            extra={"email": user_email, "subject": subject},
        )
        return {"success": True, "email": user_email}

    except Exception as e:
        logger.error(
            f"Email sending failed: {e}",
            exc_info=True,
            extra={"email": user_email},
        )
        raise


# ============================================================
#   Slack Notifications
# ============================================================

@celery_app.task(
    bind=True,
    base=NotificationTask,
    name="app.tasks.notification_tasks.send_slack_notification",
)
def send_slack_notification(
    self,
    message: str,
    context: Optional[Dict[str, Any]] = None,
    channel: Optional[str] = None,
):
    """Отправка уведомления в Slack через Incoming Webhook."""

    if not settings.NOTIFICATION_SLACK_ENABLED or not settings.SLACK_WEBHOOK_URL:
        logger.info("Slack notifications are disabled or webhook not configured")
        return

    try:
        blocks: List[Dict[str, Any]] = [
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": message},
            }
        ]

        if context:
            safe_ctx = _to_primitive(context)
            if isinstance(safe_ctx, dict):
                fields = [
                    {
                        "type": "mrkdwn",
                        "text": f"*{k}:*\n{v}",
                    }
                    for k, v in safe_ctx.items()
                ]
                if fields:
                    blocks.append({"type": "section", "fields": fields})

        payload: Dict[str, Any] = {
            "blocks": blocks,
            "username": "Proforma Parser Bot",
            "icon_emoji": ":robot_face:",
        }

        # Некоторые incoming webhooks позволяют передать channel
        if channel:
            payload["channel"] = channel

        response = httpx.post(
            settings.SLACK_WEBHOOK_URL,
            json=payload,
            timeout=10,
        )
        response.raise_for_status()

        logger.info("Slack notification sent")
        return {"success": True}

    except Exception as e:
        logger.error("Slack notification failed: %s", e, exc_info=True)
        raise


# ============================================================
#   Webhook Notifications
# ============================================================

@celery_app.task(
    bind=True,
    base=NotificationTask,
    name="app.tasks.notification_tasks.send_webhook_notification",
    retry_kwargs={"max_retries": settings.WEBHOOK_RETRY_ATTEMPTS},
)
def send_webhook_notification(
    self,
    event: str,
    data: Dict[str, Any],
    webhook_url: Optional[str] = None,
):
    """
    Отправка webhook-уведомления.
    Retry'и обрабатываются через autoretry_for + retry_backoff.
    """

    if not settings.WEBHOOK_ENABLED:
        logger.info("Webhooks are disabled")
        return

    url = webhook_url or None
    if not url:
        logger.warning("Webhook URL not configured; skipping webhook send")
        return

    try:
        payload = {
            "event": event,
            "data": _to_primitive(data),
            "timestamp": datetime.utcnow().isoformat(),
        }

        response = httpx.post(
            url,
            json=payload,
            timeout=10,
            headers={
                "Content-Type": "application/json",
                "X-Event-Type": event,
            },
        )
        response.raise_for_status()

        logger.info(
            "Webhook sent",
            extra={"event": event, "url": url, "status_code": response.status_code},
        )
        return {"success": True, "status_code": response.status_code}

    except Exception as e:
        logger.error(
            "Webhook notification failed: %s", e,
            exc_info=True,
            extra={"event": event, "url": url},
        )
        raise


# ============================================================
#   Daily Report
# ============================================================

@celery_app.task(
    bind=True,
    base=NotificationTask,
    name="app.tasks.notification_tasks.send_daily_report",
)
def send_daily_report(self):
    """Сгенерировать и отправить ежедневный отчёт (email + Slack)."""

    logger.info("Generating daily report")

    try:
        with get_db_context_sync() as db:
            repo = SyncProformaRepository(db)

            yesterday = datetime.utcnow() - timedelta(days=1)

            # Важно: здесь ожидается sync-метод репозитория
            stats = repo.get_daily_stats(yesterday)

            safe_stats = _to_primitive(stats)
            date_str = yesterday.strftime("%Y-%m-%d")

            # Email
            if settings.NOTIFICATION_EMAIL_ENABLED:
                send_email_notification.delay(
                    user_id="admin",
                    subject=f"Daily Proforma Report - {date_str}",
                    template="daily_report",
                    context={
                        "date": date_str,
                        "stats": safe_stats,
                    },
                )

            # Slack
            if settings.NOTIFICATION_SLACK_ENABLED and settings.SLACK_WEBHOOK_URL:
                message_lines = [
                    f"📊 *Daily Report - {date_str}*",
                    f"Total processed: {stats.get('total', 0)}",
                    f"✅ Success: {stats.get('success', 0)}",
                    f"❌ Failed: {stats.get('failed', 0)}",
                    f"⚠️ With alerts: {stats.get('with_alerts', 0)}",
                ]
                message = "\n".join(message_lines)

                send_slack_notification.delay(
                    message=message,
                    context=safe_stats,
                )

        return {"success": True}

    except Exception as e:
        logger.error("Daily report generation failed: %s", e, exc_info=True)
        raise




