import smtplib
import ssl
from email.message import EmailMessage as MimeMessage

from app.core.config import Settings, get_settings
from app.email.base import EmailMessage, EmailProvider


class SMTPEmailProvider(EmailProvider):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self.settings.email_from
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text_body)
        if message.html_body:
            mime.add_alternative(message.html_body, subtype="html")

        host, port = self.settings.smtp_host, self.settings.smtp_port
        # A default context verifies the certificate and the host name. Without it,
        # smtplib encrypts but accepts any certificate (man-in-the-middle possible).
        context = ssl.create_default_context()
        if self.settings.smtp_ssl:
            connection: smtplib.SMTP = smtplib.SMTP_SSL(host, port, timeout=10, context=context)
        else:
            connection = smtplib.SMTP(host, port, timeout=10)
        with connection as smtp:
            if self.settings.smtp_use_tls and not self.settings.smtp_ssl:
                smtp.starttls(context=context)
            if self.settings.smtp_username and self.settings.smtp_password:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password)
            smtp.send_message(mime)


class InMemoryEmailProvider(EmailProvider):
    """For tests: keeps sent messages in a list."""

    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)


def get_email_provider(settings: Settings | None = None) -> EmailProvider:
    settings = settings or get_settings()
    if settings.email_backend == "smtp":
        return SMTPEmailProvider(settings)
    return InMemoryEmailProvider()
