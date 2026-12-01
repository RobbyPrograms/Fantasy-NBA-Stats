"""SMTP email delivery (Gmail app password) with PNG attachments + inline parts."""

from __future__ import annotations

import mimetypes
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from fantasy_recap.config import Settings


def send_recap_email(
    settings: Settings,
    *,
    period: int,
    body_text: str,
    image_paths: list[Path],
) -> None:
    if not settings.smtp_user or not settings.smtp_pass or not settings.email_to:
        raise SystemExit("SMTP_USER / SMTP_PASS / EMAIL_TO required to send email.")

    subject = f"Week {period} Fantasy Recap"
    msg = MIMEMultipart("related")
    msg["Subject"] = subject
    msg["From"] = settings.smtp_user
    msg["To"] = settings.email_to

    alt = MIMEMultipart("alternative")
    msg.attach(alt)
    alt.attach(MIMEText(body_text, "plain", "utf-8"))

    html_parts = [
        "<html><body><pre style='font-family:Menlo,Consolas,monospace;font-size:13px'>",
        body_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        "</pre>",
    ]
    for idx, path in enumerate(image_paths):
        cid = f"image{idx}"
        html_parts.append(f'<p><img src="cid:{cid}" alt="{path.name}" style="max-width:100%"/></p>')
    html_parts.append("</body></html>")
    alt.attach(MIMEText("".join(html_parts), "html", "utf-8"))

    for idx, path in enumerate(image_paths):
        data = path.read_bytes()
        subtype = mimetypes.guess_type(path.name)[0] or "image/png"
        maintype, _, rest = subtype.partition("/")
        img = MIMEImage(data, _subtype=rest or "png")
        img.add_header("Content-ID", f"<image{idx}>")
        img.add_header("Content-Disposition", "inline", filename=path.name)
        msg.attach(img)
        # Also attach as a regular downloadable file.
        att = MIMEImage(data, _subtype=rest or "png")
        att.add_header("Content-Disposition", "attachment", filename=path.name)
        msg.attach(att)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(settings.smtp_user, settings.smtp_pass)
        smtp.sendmail(settings.smtp_user, [settings.email_to], msg.as_string())


def send_failure_email(settings: Settings, *, subject: str, body: str) -> None:
    """Notify that the recap failed — never attach a partial/wrong recap."""
    if not settings.smtp_user or not settings.smtp_pass or not settings.email_to:
        print("[email] Cannot send failure email; SMTP credentials missing.")
        print(body)
        return

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_user
    msg["To"] = settings.email_to
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=60) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_user, settings.smtp_pass)
            smtp.sendmail(settings.smtp_user, [settings.email_to], msg.as_string())
    except Exception as exc:  # noqa: BLE001
        print(f"[email] Failure-notification send also failed: {exc}")
        print(body)