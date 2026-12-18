"""Send a plain-text email over SMTP. All settings come from environment variables."""
import os
import smtplib
from email.message import EmailMessage


def send_email(subject: str, body: str):
    smtp_host = os.getenv("SMTP_HOST", "localhost")
    smtp_port = int(os.getenv("SMTP_PORT", "1025"))

    mail_user = os.getenv("MAIL_USER")  # required: sender address
    mail_to = os.getenv("MAIL_TO")      # required: comma-separated recipients
    mail_pass = os.getenv("MAIL_PASS")  # required for real SMTP servers; optional for a local test server

    if not mail_user or not mail_to:
        raise RuntimeError("Missing environment variables MAIL_USER / MAIL_TO (or run with --dry-run).")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_user
    msg["To"] = mail_to
    msg.set_content(body)

    # Port 465 uses implicit SSL; other ports (587, or 1025 for a local test server) use plain SMTP.
    if smtp_port == 465:
        if not mail_pass:
            raise RuntimeError("MAIL_PASS is required for SMTP over SSL (port 465).")
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
            server.login(mail_user, mail_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            if smtp_port == 587:
                server.starttls()
            if mail_pass:
                server.login(mail_user, mail_pass)
            server.send_message(msg)
