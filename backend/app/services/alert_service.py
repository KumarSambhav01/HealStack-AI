import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Dict, List, Optional

import requests
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.alert import Alert
from backend.app.models.computer import LOCAL_COMPUTER_ID, Computer
from backend.app.models.endpoint import Endpoint, Outage
from backend.app.models.incident import Incident
from backend.app.models.user import User

TELEGRAM_API = "https://api.telegram.org"

MAX_ATTEMPTS = 5

TIMEOUT_SECONDS = 15

# For a backend that keeps failing and recovering
MAX_ALERTS_PER_DAY = 30


class DeliveryError(Exception):
    pass


def configured_channels() -> List[str]:
    channels = []

    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID:
        channels.append("TELEGRAM")

    if settings.SMTP_HOST and settings.ALERT_EMAIL_TO:
        channels.append("EMAIL")

    return channels


def queue_alert(
    db: Session,
    incident: Incident,
    subject: str,
    lines: List[str]
):
    """
    Store the alert for every channel; the sender loop delivers it. This must
    never disturb the monitoring, so problems are only printed.
    """
    try:
        channels = configured_channels()

        if not channels:
            return

        if incident.computer_id != LOCAL_COMPUTER_ID:
            computer = db.get(Computer, incident.computer_id)
            lines = [f"Computer: {computer.name}", *lines]

        body = "\n".join([
            *(line for line in lines if line),
            "",
            f"{settings.ALLOWED_ORIGINS[0]}/incidents/{incident.id}"
        ])

        db.add_all(
            Alert(
                incident_id=incident.id,
                channel=channel,
                subject=subject[:255],
                body=body
            )
            for channel in channels
        )
        db.commit()

    except Exception as e:
        db.rollback()
        print(f"[ALERT ERROR] {e}")


def alert_opened(db: Session, incident: Incident):
    cause = incident.root_cause
    queue_alert(db, incident, f"New incident: {incident.title}", [
        incident.description or "",
        f"Likely cause: {cause.cause}." if cause else ""
    ])


def alert_healed(
    db: Session,
    incident: Incident,
    is_fixed: bool,
    details: str,
    gives_up: bool
):
    if is_fixed:
        queue_alert(db, incident, f"Fixed: {incident.title}", [details])
        return

    queue_alert(db, incident, f"Healing did not help: {incident.title}", [
        details,
        "HealStack has stopped trying. This incident needs a person."
        if gives_up else ""
    ])


# Alerts to the people whose backends are checked


def user_channels(user: User) -> Dict[str, str]:
    """
    Where a user gets alerts. An owner without own addresses gets them where
    the settings in .env say.
    """
    channels = {}

    email = user.username if "@" in user.username else None
    if email is None and user.is_admin:
        email = settings.ALERT_EMAIL_TO
    if email and user.email_alerts and settings.SMTP_HOST:
        channels["EMAIL"] = email

    chat = user.telegram_chat_id
    if chat is None and user.is_admin:
        chat = settings.TELEGRAM_CHAT_ID
    if chat and settings.TELEGRAM_BOT_TOKEN:
        channels["TELEGRAM"] = chat

    return channels


def queue_user_alert(
    db: Session,
    endpoint: Endpoint,
    outage: Outage,
    subject: str,
    lines: List[Optional[str]]
):
    try:
        channels = user_channels(endpoint.user)

        today = (
            db.query(Alert)
            .join(Outage, Alert.outage_id == Outage.id)
            .join(Endpoint, Outage.endpoint_id == Endpoint.id)
            .filter(
                Endpoint.user_id == endpoint.user_id,
                Alert.created_at
                > datetime.now(timezone.utc) - timedelta(days=1)
            )
            .count()
        )
        if today >= MAX_ALERTS_PER_DAY:
            return

        body = "\n".join([
            endpoint.url,
            "",
            *(line for line in lines if line),
            "",
            f"{settings.ALLOWED_ORIGINS[0]}/backends/{endpoint.id}"
        ])
        db.add_all(
            Alert(
                outage_id=outage.id,
                channel=channel,
                recipient=recipient,
                subject=subject[:255],
                body=body
            )
            for channel, recipient in channels.items()
        )
        db.commit()

    except Exception as e:
        db.rollback()
        print(f"[ALERT ERROR] {e}")


def alert_outage_started(
    db: Session, endpoint: Endpoint, outage: Outage, cause: str, advice: str
):
    queue_user_alert(db, endpoint, outage, f"{endpoint.name} is down", [
        f"{cause}.", advice, outage.evidence
    ])


def alert_outage_ended(db: Session, endpoint: Endpoint, outage: Outage):
    seconds = (outage.ended_at - outage.started_at).total_seconds()
    minutes = max(round(seconds / 60), 1)
    hours, rest = divmod(minutes, 60)
    lasted = f"{hours} h {rest} min" if hours else f"{minutes} min"
    queue_user_alert(db, endpoint, outage, f"{endpoint.name} works again", [
        f"It was down for {lasted}."
    ])


# Delivery


def deliver(
    channel: str, subject: str, body: str, recipient: Optional[str] = None
):
    """
    Without a recipient the message goes to the owner. Raises DeliveryError
    with a message that is safe to show.
    """
    try:
        if channel == "TELEGRAM":
            _send_telegram(
                recipient or settings.TELEGRAM_CHAT_ID, subject, body
            )
        else:
            _send_email(recipient or settings.ALERT_EMAIL_TO, subject, body)
    except DeliveryError:
        raise
    except (requests.RequestException, smtplib.SMTPException, OSError) as e:
        # Error texts can contain the address, and with it the bot token.
        message = str(e) or type(e).__name__
        for secret in (settings.TELEGRAM_BOT_TOKEN, settings.SMTP_PASSWORD):
            if secret:
                message = message.replace(secret, "***")
        raise DeliveryError(message[:500])


def _send_telegram(chat_id: str, subject: str, body: str):
    response = requests.post(
        f"{TELEGRAM_API}/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": f"{subject}\n\n{body}"[:4000],
            "disable_web_page_preview": True
        },
        timeout=TIMEOUT_SECONDS
    )

    if response.status_code != 200:
        try:
            reason = response.json()["description"]
        except (ValueError, KeyError, TypeError):
            reason = f"status {response.status_code}"
        raise DeliveryError(f"Telegram refused the message: {reason}")


def _send_email(recipient: str, subject: str, body: str):
    message = EmailMessage()
    # A line break in a header would be an error, so it becomes a space.
    message["Subject"] = " ".join(f"[HealStack] {subject}".split())
    message["From"] = settings.ALERT_EMAIL_FROM or settings.SMTP_USER
    message["To"] = recipient
    message.set_content(body)

    context = ssl.create_default_context()
    options = {"timeout": TIMEOUT_SECONDS}

    if settings.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(
            settings.SMTP_HOST, 465, context=context, **options
        )
    else:
        server = smtplib.SMTP(
            settings.SMTP_HOST, settings.SMTP_PORT, **options
        )

    with server:
        if settings.SMTP_PORT != 465 and settings.SMTP_STARTTLS:
            server.starttls(context=context)
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(message)


def send_pending_alerts(db: Session) -> int:
    """Returns how many were sent."""
    now = datetime.now(timezone.utc)
    sent = 0

    pending = (
        db.query(Alert)
        .filter(Alert.status == "PENDING", Alert.next_attempt_at <= now)
        .order_by(Alert.id)
        .limit(20)
        .all()
    )

    for alert in pending:
        alert.attempts += 1

        try:
            deliver(
                alert.channel, alert.subject, alert.body, alert.recipient
            )
            alert.status = "SENT"
            alert.error = None
            alert.sent_at = datetime.now(timezone.utc)
            sent += 1
        except DeliveryError as e:
            alert.error = str(e)

            if alert.attempts >= MAX_ATTEMPTS:
                alert.status = "FAILED"
            else:
                # 1, 2, 4 and 8 minutes
                wait = timedelta(minutes=2 ** (alert.attempts - 1))
                alert.next_attempt_at = now + wait

            print(f"[ALERT ERROR] {alert.channel}: {e}")

        db.commit()

    return sent


def send_test(channels: Dict[str, Optional[str]]) -> Dict[str, str]:
    """Send now to every channel. Returns "" or the problem for each."""
    results = {}

    for channel, recipient in channels.items():
        try:
            deliver(
                channel,
                "Test message",
                "Alerts from HealStack will arrive here.",
                recipient
            )
            results[channel] = ""
        except DeliveryError as e:
            results[channel] = str(e)

    return results
