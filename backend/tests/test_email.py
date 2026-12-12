from app.core.config import Settings
from app.email.base import EmailMessage
from app.email.providers import InMemoryEmailProvider, SMTPEmailProvider, get_email_provider


def test_in_memory_provider_keeps_messages():
    provider = InMemoryEmailProvider()
    provider.send(EmailMessage(to="student@example.com", subject="Reset", text_body="Link"))
    assert [m.to for m in provider.outbox] == ["student@example.com"]


def test_factory_follows_settings():
    assert isinstance(get_email_provider(Settings(email_backend="memory")), InMemoryEmailProvider)
    assert isinstance(get_email_provider(Settings(email_backend="smtp")), SMTPEmailProvider)
