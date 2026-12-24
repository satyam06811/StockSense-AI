"""SMTP email delivery service for StockSense AI OTP verification."""

import html
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)

_PLACEHOLDER_PASSWORDS = {
    "",
    "your_google_app_password",
    "changeme",
}
_PLACEHOLDER_EMAILS = {
    "",
    "your_email@gmail.com",
}


class EmailDeliveryError(Exception):
    """Raised when SMTP email configuration is missing or delivery fails."""


def _build_otp_html(full_name: str, otp_code: str, expire_minutes: int) -> str:
    """Render a clean, responsive HTML email containing the 6-digit OTP."""
    safe_name = html.escape(full_name.strip() or "there")
    safe_otp = html.escape(otp_code)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Verify Your StockSense AI Account</title>
</head>
<body style="margin:0;padding:0;background-color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111827;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#F8FAFC;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background-color:#FFFFFF;border:1px solid #E2E8F0;border-radius:16px;overflow:hidden;">
          <tr>
            <td style="background-color:#0B1220;padding:24px 32px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td>
                    <span style="display:inline-block;background-color:#6366F1;color:#FFFFFF;font-weight:700;font-size:13px;padding:6px 10px;border-radius:8px;letter-spacing:0.4px;">SS</span>
                    <span style="color:#FFFFFF;font-size:17px;font-weight:700;margin-left:10px;vertical-align:middle;">StockSense AI</span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:32px;">
              <h1 style="margin:0 0 12px 0;font-size:22px;line-height:1.3;font-weight:700;color:#111827;">
                Verify Your Email Address
              </h1>
              <p style="margin:0 0 20px 0;font-size:14px;line-height:1.6;color:#475569;">
                Hi {safe_name},<br />
                Use the 6-digit verification code below to complete your StockSense AI registration.
              </p>

              <div style="margin:24px 0;padding:20px;background-color:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;text-align:center;">
                <span style="display:block;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:1.2px;color:#64748B;margin-bottom:8px;">
                  One-Time Verification Code
                </span>
                <span style="display:inline-block;font-family:'Courier New',Courier,monospace;font-size:34px;font-weight:700;letter-spacing:8px;color:#111827;">
                  {safe_otp}
                </span>
              </div>

              <p style="margin:0 0 16px 0;font-size:13px;line-height:1.6;color:#475569;">
                This code expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
              </p>

              <div style="margin-top:20px;padding:14px 16px;background-color:#FFF7ED;border:1px solid #FED7AA;border-radius:10px;">
                <p style="margin:0;font-size:12px;line-height:1.5;color:#9A3412;">
                  <strong>Security notice:</strong> Do not share your OTP with anyone. StockSense AI staff will never ask you for this verification code. If you did not request this registration, you can safely ignore this email.
                </p>
              </div>
            </td>
          </tr>
          <tr>
            <td style="padding:18px 32px;background-color:#F8FAFC;border-top:1px solid #E2E8F0;">
              <p style="margin:0;font-size:11px;color:#64748B;">
                StockSense AI &mdash; Smart Retail Demand &amp; Inventory Intelligence
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_otp_email(recipient_email: str, full_name: str, otp_code: str) -> None:
    """Send a 6-digit registration OTP to the user via Gmail SMTP."""
    smtp_host = settings.SMTP_HOST.strip()
    smtp_port = settings.SMTP_PORT
    smtp_username = settings.SMTP_USERNAME.strip()
    smtp_password = settings.SMTP_PASSWORD
    from_email = (settings.SMTP_FROM_EMAIL or smtp_username).strip()
    from_name = settings.SMTP_FROM_NAME.strip() or "StockSense AI"

    if (
        not smtp_host
        or smtp_username in _PLACEHOLDER_EMAILS
        or smtp_password.strip() in _PLACEHOLDER_PASSWORDS
        or from_email in _PLACEHOLDER_EMAILS
    ):
        raise EmailDeliveryError(
            "Email service is not configured. Please set valid Gmail SMTP credentials (SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL) in backend/.env."
        )

    message = MIMEMultipart("alternative")
    message["Subject"] = "Verify Your StockSense AI Account"
    message["From"] = formataddr((from_name, from_email))
    message["To"] = recipient_email

    plain_text = (
        f"Hi {full_name},\n\n"
        f"Your StockSense AI verification code is: {otp_code}\n\n"
        f"This code expires in {settings.OTP_EXPIRE_MINUTES} minutes.\n"
        "Security warning: Do not share your OTP with anyone.\n"
    )
    html_body = _build_otp_html(
        full_name=full_name,
        otp_code=otp_code,
        expire_minutes=settings.OTP_EXPIRE_MINUTES,
    )

    message.attach(MIMEText(plain_text, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_username, smtp_password)
            server.sendmail(from_email, [recipient_email], message.as_string())
    except smtplib.SMTPAuthenticationError as exc:
        logger.warning("SMTP authentication failed during OTP delivery.")
        raise EmailDeliveryError(
            "Gmail SMTP authentication failed. Please verify your Gmail address and Google App Password."
        ) from exc
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("SMTP delivery failed during OTP send: %s", type(exc).__name__)
        raise EmailDeliveryError(
            "Unable to deliver verification email via Gmail SMTP. Please try again shortly."
        ) from exc
