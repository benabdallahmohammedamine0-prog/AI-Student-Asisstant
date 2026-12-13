"""Phase 8 hardening: production settings guard, verified SMTP TLS, security headers."""

import ssl

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, check_production, production_problems
from app.email.base import EmailMessage
from app.email.providers import SMTPEmailProvider

SAFE = dict(
    environment="production",
    session_cookie_secure=True,
    web_url="https://study.example.com",
    cors_origins=["https://study.example.com"],
    database_url="postgresql+psycopg://study:long-random@db:5432/study",
    ai_provider="gemini",
    gemini_api_key="server-side-key",
    embedding_provider="bge-m3",
    storage_backend="s3",
    email_backend="smtp",
    smtp_host="smtp-relay.brevo.com",
    smtp_port=587,
    smtp_use_tls=True,
    smtp_username="login@smtp-brevo.com",
    smtp_password="smtp-key",
    rate_limit_backend="redis",
)


def test_development_is_never_blocked():
    assert production_problems(Settings(environment="development")) == []


def test_a_complete_production_setup_passes():
    check_production(Settings(**SAFE))


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        ({"session_cookie_secure": False}, "SESSION_COOKIE_SECURE"),
        ({"web_url": "http://study.example.com"}, "WEB_URL"),
        ({"cors_origins": ["http://localhost:8081"]}, "CORS_ORIGINS"),
        ({"database_url": "postgresql+psycopg://study:study@db/study"}, "DATABASE_URL"),
        ({"ai_provider": "mock"}, "AI_PROVIDER=mock"),
        ({"gemini_api_key": None}, "GEMINI_API_KEY"),
        ({"embedding_provider": "mock"}, "EMBEDDING_PROVIDER"),
        ({"storage_backend": "local"}, "STORAGE_BACKEND"),
        ({"smtp_host": "mailpit"}, "SMTP_HOST"),
        ({"smtp_use_tls": False}, "SMTP_USE_TLS"),
        ({"smtp_password": None}, "SMTP_PASSWORD"),
        ({"rate_limit_backend": "memory"}, "RATE_LIMIT_BACKEND"),
    ],
)
def test_each_unsafe_setting_is_named(change, fragment):
    with pytest.raises(RuntimeError, match=fragment):
        check_production(Settings(**{**SAFE, **change}))


class FakeSMTP:
    calls: list = []

    def __init__(self, host, port, timeout=None, context=None):
        FakeSMTP.calls.append(("connect", type(self).__name__, host, port, context))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        FakeSMTP.calls.append(("starttls", context))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user))

    def send_message(self, mime):
        FakeSMTP.calls.append(("send", mime["To"]))


class FakeSMTPSSL(FakeSMTP):
    pass


def _send(monkeypatch, **settings):
    FakeSMTP.calls = []
    monkeypatch.setattr("smtplib.SMTP", FakeSMTP)
    monkeypatch.setattr("smtplib.SMTP_SSL", FakeSMTPSSL)
    provider = SMTPEmailProvider(Settings(**settings))
    provider.send(EmailMessage(to="eleve@example.com", subject="Lien", text_body="..."))
    return FakeSMTP.calls


def test_brevo_starttls_verifies_the_certificate(monkeypatch):
    calls = _send(
        monkeypatch,
        smtp_host="smtp-relay.brevo.com",
        smtp_port=587,
        smtp_use_tls=True,
        smtp_username="login",
        smtp_password="key",
    )
    assert calls[0][:4] == ("connect", "FakeSMTP", "smtp-relay.brevo.com", 587)
    context = calls[1][1]
    assert calls[1][0] == "starttls" and isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert calls[2:] == [("login", "login"), ("send", "eleve@example.com")]


def test_implicit_tls_on_port_465(monkeypatch):
    calls = _send(monkeypatch, smtp_host="smtp.example.com", smtp_port=465, smtp_ssl=True)
    assert calls[0][1] == "FakeSMTPSSL" and calls[0][4].verify_mode == ssl.CERT_REQUIRED
    assert not any(c[0] == "starttls" for c in calls)


def test_mailpit_in_development_stays_plain(monkeypatch):
    calls = _send(monkeypatch, smtp_host="localhost", smtp_port=1025)
    assert [c[0] for c in calls] == ["connect", "send"]


def test_api_responses_carry_security_headers(client):
    r = client.get("/api/v1/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert "strict-transport-security" not in r.headers  # only in production
    # Refusals produced by middleware are covered too.
    refused = client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert refused.status_code == 403 and refused.headers["x-frame-options"] == "DENY"


def test_docs_keep_working_in_development(client):
    r = client.get("/docs")
    assert r.status_code == 200 and "content-security-policy" not in r.headers


def test_production_hides_docs_and_sends_hsts(monkeypatch):
    from app import main
    from app.core import config

    monkeypatch.setattr(config, "get_settings", lambda: Settings(**SAFE))
    monkeypatch.setattr(main, "get_settings", lambda: Settings(**SAFE))
    prod = TestClient(main.create_app())  # no `with`: skips the lifespan (BGE-M3 warm-up)
    assert prod.get("/docs").status_code == 404
    assert prod.get("/openapi.json").status_code == 404
    r = prod.get("/api/v1/health")
    assert r.headers["strict-transport-security"].startswith("max-age=31536000")
