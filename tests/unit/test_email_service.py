"""
Unit tests for services.email_service.EmailService.send_email.

Verifies the mock-mode short-circuit (no network) and the request-payload
shape, plus graceful failure handling when the HTTP call raises. All network
access is stubbed.
"""

import pytest

import services.email_service as es_module
from services.email_service import EmailService

pytestmark = pytest.mark.unit


def test_mock_mode_returns_success_without_network(monkeypatch):
    monkeypatch.setattr(EmailService, "_get_settings", staticmethod(lambda: {"mock_email": True}))

    # Any accidental network call should blow up loudly, proving mock skips it.
    def _boom(*a, **k):
        raise AssertionError("network should not be called in mock mode")
    monkeypatch.setattr(es_module.requests, "post", _boom)

    result = EmailService.send_email(
        "lead@example.com", "Lead", "Subject line", "<p>Body</p>",
        sender_name="Acme", sender_email="hi@acme.com",
    )
    assert result["success"] is True
    assert result["error"] is None
    assert result["http_status"] == 200
    assert result["message_id"].startswith("mock-")
    payload = result["request_payload"]
    assert payload["sender"] == {"name": "Acme", "email": "hi@acme.com"}
    assert payload["to"] == [{"email": "lead@example.com", "name": "Lead"}]
    assert payload["subject"] == "Subject line"
    assert payload["htmlContent"] == "<p>Body</p>"


def test_live_success(monkeypatch):
    monkeypatch.setattr(EmailService, "_get_settings", staticmethod(lambda: {"mock_email": False}))

    class FakeResp:
        status_code = 201
        content = b"{}"

        def json(self):
            return {"messageId": "brevo-123"}

    monkeypatch.setattr(es_module.requests, "post", lambda *a, **k: FakeResp())

    result = EmailService.send_email("a@b.com", "A", "S", "<p>x</p>")
    assert result["success"] is True
    assert result["message_id"] == "brevo-123"
    assert result["http_status"] == 201


def test_live_http_error_surfaces_message(monkeypatch):
    monkeypatch.setattr(EmailService, "_get_settings", staticmethod(lambda: {"mock_email": False}))

    class FakeResp:
        status_code = 400
        content = b"{}"

        def json(self):
            return {"message": "Invalid sender"}

    monkeypatch.setattr(es_module.requests, "post", lambda *a, **k: FakeResp())

    result = EmailService.send_email("a@b.com", "A", "S", "<p>x</p>")
    assert result["success"] is False
    assert result["error"] == "Invalid sender"
    assert result["http_status"] == 400


def test_network_exception_is_caught(monkeypatch):
    monkeypatch.setattr(EmailService, "_get_settings", staticmethod(lambda: {"mock_email": False}))

    def _raise(*a, **k):
        raise es_module.requests.ConnectionError("down")
    monkeypatch.setattr(es_module.requests, "post", _raise)
    # Swallow the error-log side effect so the test stays hermetic.
    monkeypatch.setattr(es_module.EventService, "log_error", lambda *a, **k: None)

    result = EmailService.send_email("a@b.com", "A", "S", "<p>x</p>")
    assert result["success"] is False
    assert result["http_status"] == 0
    assert "down" in result["error"]
