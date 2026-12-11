"""Email adapter for notification system (SRS v1.1).

Handles SMTP-based email delivery for notification templates,
including PDF receipt attachments for payment confirmations.
"""

import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from email.header import Header
from email.utils import formataddr, formatdate, make_msgid
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


def _message_domain(address: str) -> Optional[str]:
    if "@" not in address:
        return None
    domain = address.rsplit("@", 1)[1].strip()
    return domain or None


class EmailAdapter:
    """Email delivery adapter using SMTP."""

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str,
        smtp_password: str,
        smtp_use_tls: bool = True,
        from_email: str = "noreply@schoolsystem.local",
        from_name: str = "CBS School Management",
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_username = smtp_username
        self.smtp_password = smtp_password
        self.smtp_use_tls = smtp_use_tls
        self.from_email = from_email
        self.from_name = from_name

    def send(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        attachment: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send an email via SMTP.

        Args:
            to_email: Recipient email address
            subject: Email subject
            body_text: Plain text body
            body_html: Optional HTML body
            attachment: Optional dict with keys 'filename', 'content' (bytes), 'mime_type'

        Returns True if sent successfully, False otherwise.
        """
        try:
            msg = MIMEMultipart("mixed")
            domain = _message_domain(self.from_email)
            msg["Date"] = formatdate(localtime=False)
            msg["Message-ID"] = make_msgid(domain=domain) if domain else make_msgid()
            msg["From"] = formataddr((self.from_name, self.from_email))
            msg["To"] = to_email
            msg["Reply-To"] = self.from_email
            msg["Subject"] = Header(subject, "utf-8")

            alternative = MIMEMultipart("alternative")
            alternative.attach(MIMEText(body_text, "plain", "utf-8"))
            if body_html:
                alternative.attach(MIMEText(body_html, "html", "utf-8"))
            msg.attach(alternative)

            # Attachment (PDF receipt, etc.)
            if attachment:
                attachment_part = MIMEApplication(attachment["content"], _subtype="pdf")
                attachment_part.add_header(
                    "Content-Disposition",
                    f"attachment; filename={attachment['filename']}",
                )
                msg.attach(attachment_part)

            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30) as server:
                if self.smtp_use_tls:
                    server.starttls()
                if self.smtp_username and self.smtp_password:
                    server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)

            return True

        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")
            return False

    def send_with_pdf_attachment(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        pdf_bytes: bytes,
        pdf_filename: str,
        body_html: Optional[str] = None,
    ) -> bool:
        """Send an email with a PDF attachment (e.g., receipt).

        The PDF is generated in memory, attached, sent, and then
        automatically garbage-collected - no file is stored on disk.

        Returns True if sent successfully.
        """
        return self.send(
            to_email=to_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
            attachment={
                "filename": pdf_filename,
                "content": pdf_bytes,
                "mime_type": "application/pdf",
            },
        )


class EmailNotificationAdapter:
    """High-level email notification adapter that renders templates and sends emails."""

    def __init__(self, adapter: EmailAdapter):
        self.adapter = adapter

    def send_notification(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
    ) -> bool:
        """Send a notification email.

        Returns True if sent successfully.
        """
        return self.adapter.send(to_email, subject, body_text, body_html)

    def send_templated(
        self,
        to_email: str,
        subject: str,
        template_text: str,
        variables: Optional[Dict[str, Any]] = None,
        template_html: Optional[str] = None,
        variables_html: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send a templated email with variable substitution.

        Replaces {{variable_name}} placeholders in templates.
        """
        variables = variables or {}
        variables_html = variables_html or variables

        text_body = self._render_template(template_text, variables)
        html_body = self._render_template(template_html or template_text, variables_html) if template_html else None

        return self.adapter.send(to_email, subject, text_body, html_body)

    def _render_template(self, template: str, variables: Dict[str, Any]) -> str:
        """Replace {{variable_name}} placeholders with values."""
        result = template
        for key, value in variables.items():
            result = result.replace("{" + key + "}", str(value))
        return result
