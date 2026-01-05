import os
import smtplib
from email.message import EmailMessage

def send_email(subject: str, body: str):
    smtp_host = os.getenv("SMTP_HOST", "localhost")
    smtp_port = int(os.getenv("SMTP_PORT", "1025"))

    mail_user = os.getenv("MAIL_USER")   # required
    mail_to   = os.getenv("MAIL_TO")     # required
    mail_pass = os.getenv("MAIL_PASS")   # not required for local testing , but a valid email address is required for actual use.

    if not mail_user or not mail_to:
        raise RuntimeError("Missing environment variable: Please set it: MAIL_USER / MAIL_TO")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_user
    msg["To"] = mail_to
    msg.set_content(body)

    # 465 uses SSL; others (such as 1025) use regular SMTP.
    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
            if not mail_pass:
                raise RuntimeError("Sending from a real email address failed due to missing MAIL_PASS (authorization code).")
            server.login(mail_user, mail_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            # no need to login for local test
            if mail_pass:
                # In case your SMTP server requires authentication on a port other than 465 in the future, this is also supported here.
                server.login(mail_user, mail_pass)
            server.send_message(msg)
