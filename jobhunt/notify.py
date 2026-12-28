"""Messages to you, and only to you: every address comes from .env, never from a job posting or a model."""
import re
import smtplib
from email.message import EmailMessage
from urllib.parse import quote, urlsplit

from .config import UserError, secret
from .net import NetError, fetch


def whatsapp(message):
    """Through a self-hosted OpenWA gateway: https://github.com/rmyndharis/OpenWA"""
    fetch(f"{secret('OPENWA_URL').rstrip('/')}/api/sessions/{quote(secret('OPENWA_SESSION_ID'))}/messages/send-text",
          body={"chatId": secret("OPENWA_CHAT_ID"), "text": message}, headers={"X-API-Key": secret("OPENWA_API_KEY")})


def telegram(message):
    fetch(f"https://api.telegram.org/bot{secret('TELEGRAM_BOT_TOKEN')}/sendMessage",
          body={"chat_id": secret("TELEGRAM_CHAT_ID"), "text": message})


def webhook(message):
    """A Slack or Discord incoming webhook."""
    url = secret("WEBHOOK_URL")
    fetch(url, body={"content" if "discord" in urlsplit(url).netloc else "text": message})


def email(message):
    mail = EmailMessage()
    mail["From"], mail["To"] = secret("SMTP_USER"), secret("EMAIL_TO")
    mail["Subject"] = message.splitlines()[0][:80]
    mail.set_content(message)
    with smtplib.SMTP_SSL(secret("SMTP_HOST"), 465, timeout=60) as server:
        server.login(secret("SMTP_USER"), secret("SMTP_PASSWORD"))
        server.send_message(mail)


CHANNELS = {"whatsapp": whatsapp, "telegram": telegram, "webhook": webhook, "email": email}


def send(cfg, message):
    """Try each channel in order until one works. Returns (channel or None, problems)."""
    clean = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", message)[:900]
    problems = []
    for name in cfg["notify"].get("channels", []):
        try:
            if name not in CHANNELS:
                raise UserError(f"unknown channel; use {', '.join(CHANNELS)}")
            CHANNELS[name](clean)
            return name, problems
        except (UserError, NetError, smtplib.SMTPException, OSError) as e:
            problems.append(f"{name}: {e}")
    return None, problems


def send_or_keep(cfg, db, message):
    """Send, or keep the message for the next run if every channel failed."""
    if not cfg["notify"].get("channels"):
        return
    sent, problems = send(cfg, message)
    for problem in problems:
        print(f"  notification failed, {problem}")
    if not sent:
        with db:
            db.execute("INSERT INTO outbox(message) VALUES(?)", (message,))


def flush(cfg, db):
    for row in db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
        if not send(cfg, row["message"])[0]:
            return
        with db:
            db.execute("DELETE FROM outbox WHERE id=?", (row["id"],))
