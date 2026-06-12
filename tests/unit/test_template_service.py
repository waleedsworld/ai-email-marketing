"""
Unit tests for services.template_service.TemplateService.

Focuses on the deterministic, offline pieces: variable substitution in
preview rendering and the MJML -> HTML fallback compiler (which is exercised
whenever the mjml CLI is unavailable, e.g. in CI).
"""

import pytest

import services.template_service as ts_module
from services.template_service import TemplateService

pytestmark = pytest.mark.unit


# ── preview_template variable substitution ──

def test_preview_substitutes_known_variables(monkeypatch):
    template = {
        "subject": "Hi {{first_name}} at {{org_name}}",
        "html_body": "<p>Hello {{first_name}} ({{position}})</p>",
        "text_body": "Hello {{first_name}}",
        "template_type": "html",
    }
    monkeypatch.setattr(ts_module.templates_store, "read_one", lambda _id: template)

    result = TemplateService.preview_template("any-id", {
        "first_name": "Jane",
        "org_name": "Acme",
        "position": "CTO",
    })
    assert result["subject"] == "Hi Jane at Acme"
    assert result["html_body"] == "<p>Hello Jane (CTO)</p>"
    assert result["text_body"] == "Hello Jane"


def test_preview_unknown_variable_becomes_bracket_placeholder(monkeypatch):
    template = {"subject": "Hi {{unknown_field}}", "html_body": "", "text_body": ""}
    monkeypatch.setattr(ts_module.templates_store, "read_one", lambda _id: template)

    result = TemplateService.preview_template("id", {"first_name": "Jane"})
    assert result["subject"] == "Hi [unknown_field]"


def test_preview_uses_default_sample_when_none_given(monkeypatch):
    template = {"subject": "{{first_name}} {{org_name}}", "html_body": "", "text_body": ""}
    monkeypatch.setattr(ts_module.templates_store, "read_one", lambda _id: template)

    result = TemplateService.preview_template("id")
    # default sample lead is John Doe @ Acme Corp
    assert result["subject"] == "John Acme Corp"


def test_preview_missing_template(monkeypatch):
    monkeypatch.setattr(ts_module.templates_store, "read_one", lambda _id: None)
    result = TemplateService.preview_template("nope")
    assert "error" in result


# ── _mjml_fallback (pure) ──

def test_mjml_fallback_extracts_text_button_image():
    mjml = (
        '<mjml><mj-body>'
        '<mj-image src="https://cdn/logo.png" width="150px" />'
        '<mj-text>Hello there</mj-text>'
        '<mj-button href="https://acme.com/book">Book a Call</mj-button>'
        '</mj-body></mjml>'
    )
    html = TemplateService._mjml_fallback(mjml)
    assert "<!DOCTYPE html>" in html
    assert "Hello there" in html
    assert "https://acme.com/book" in html
    assert "Book a Call" in html
    assert "https://cdn/logo.png" in html


def test_mjml_fallback_empty_still_valid_html():
    html = TemplateService._mjml_fallback("<mjml><mj-body></mj-body></mjml>")
    assert html.strip().startswith("<!DOCTYPE html>")
    assert "</html>" in html


# ── compile_mjml wraps + always yields HTML ──

def test_compile_mjml_empty_returns_empty():
    assert TemplateService.compile_mjml("") == ""
    assert TemplateService.compile_mjml("   ") == ""


def test_compile_mjml_produces_html(monkeypatch):
    # Force the fallback path so the test does not depend on a system mjml CLI.
    monkeypatch.setattr(ts_module.shutil, "which", lambda _name: None)
    html = TemplateService.compile_mjml("<mj-text>Persuasive copy</mj-text>")
    assert "Persuasive copy" in html
    assert "<html>" in html.lower()
