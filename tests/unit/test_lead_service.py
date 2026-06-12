"""
Unit tests for the pure helpers on services.lead_service.LeadService:
URL / domain normalization, rule-based scoring, and raw-lead normalization.
These methods have no store or network dependencies.
"""

import pytest

from services.lead_service import LeadService

pytestmark = pytest.mark.unit


# ── _normalize_linkedin_url ──

def test_normalize_linkedin_strips_query_params():
    out = LeadService._normalize_linkedin_url("https://www.linkedin.com/in/jane?utm=x")
    assert out == "https://www.linkedin.com/in/jane"


def test_normalize_linkedin_strips_trailing_slash():
    out = LeadService._normalize_linkedin_url("https://www.linkedin.com/in/jane/")
    assert out == "https://www.linkedin.com/in/jane"


def test_normalize_linkedin_adds_scheme_and_prefix_for_bare_handle():
    assert LeadService._normalize_linkedin_url("jane-doe") == \
        "https://www.linkedin.com/in/jane-doe"


def test_normalize_linkedin_empty():
    assert LeadService._normalize_linkedin_url("") == ""


# ── _normalize_domain ──

@pytest.mark.parametrize("raw,expected", [
    ("https://www.Acme.com/about", "acme.com"),
    ("http://Example.io", "example.io"),
    ("acme.com", "acme.com"),
    ("www.acme.com/path?q=1", "acme.com"),
])
def test_normalize_domain(raw, expected):
    assert LeadService._normalize_domain(raw) == expected


def test_normalize_domain_empty():
    assert LeadService._normalize_domain("") == ""


# ── compute_score ──

def test_compute_score_empty_lead_is_zero():
    assert LeadService.compute_score({}) == 0


def test_compute_score_accumulates():
    lead = {
        "email": "a@b.com",              # +20
        "email_status": "verified",       # +15
        "linkedin_url": "x",              # +10
        "org_name": "Acme",               # +10
    }
    assert LeadService.compute_score(lead) == 55


def test_compute_score_unverified_email_status_no_bonus():
    lead = {"email": "a@b.com", "email_status": "guessed"}
    assert LeadService.compute_score(lead) == 20


def test_compute_score_capped_at_100():
    lead = {
        "email": "a@b.com", "email_status": "verified", "linkedin_url": "x",
        "org_name": "Acme", "position": "CEO", "country": "US",
        "org_industry": "SaaS", "first_name": "A", "last_name": "B",
        "org_website": "acme.com", "seniority": "c_suite",
        "org_size": "50", "functional": "eng",
    }
    assert LeadService.compute_score(lead) == 100


# ── _normalize_lead ──

def test_normalize_lead_maps_fields_and_builds_full_name():
    raw = {
        "firstName": "  Jane ",
        "lastName": "Doe",
        "linkedinUrl": "https://www.linkedin.com/in/jane?ref=1",
        "contactEmailStatus": "verified",
        "email": "jane@acme.com",
    }
    lead = LeadService._normalize_lead(raw, source="apify")
    assert lead["first_name"] == "Jane"
    assert lead["last_name"] == "Doe"
    assert lead["full_name"] == "Jane Doe"
    assert lead["linkedin_url"] == "https://www.linkedin.com/in/jane"
    assert lead["email_status"] == "verified"
    assert lead["source"] == "apify"
    assert lead["status"] == "new"
    # score is stored as a string and reflects the rule engine
    assert lead["score"] == str(LeadService.compute_score(lead))


def test_normalize_lead_handles_none_values():
    lead = LeadService._normalize_lead({"firstName": None, "lastName": None})
    assert lead["first_name"] == ""
    assert lead["last_name"] == ""
    assert lead["full_name"] == ""
