"""
Test Suite 06 — Drafts & Outbox
=================================
Verifies drafts review page and outbox functionality.
"""

import pytest
from tests.page_objects.drafts_page import DraftsPage
from tests.page_objects.outbox_page import OutboxPage


class TestDrafts:
    """Test the Drafts page."""

    def test_drafts_page_loads(self, driver, base_url):
        page = DraftsPage(driver, base_url).open()
        assert page.is_loaded(), "Drafts page did not load"

    def test_drafts_page_title(self, driver, base_url):
        page = DraftsPage(driver, base_url).open()
        assert "Draft" in page.get_title()

    def test_drafts_page_has_content(self, driver, base_url):
        page = DraftsPage(driver, base_url).open()
        source = page.get_page_source()
        # Should show either drafts or empty state
        assert any(kw in source for kw in ["draft", "Draft", "No draft", "pending", "Pending"]), \
            "Drafts page should have draft-related content"


class TestOutbox:
    """Test the Outbox page."""

    def test_outbox_page_loads(self, driver, base_url):
        page = OutboxPage(driver, base_url).open()
        assert page.is_loaded(), "Outbox page did not load"

    def test_outbox_page_title(self, driver, base_url):
        page = OutboxPage(driver, base_url).open()
        assert "Outbox" in page.get_title() or "Send" in page.get_title()

    def test_outbox_has_tabs(self, driver, base_url):
        page = OutboxPage(driver, base_url).open()
        source = page.get_page_source()
        # Should have queue and sent sections
        assert any(kw in source for kw in ["Queue", "queue", "Sent", "sent"]), \
            "Outbox should have queue/sent sections"

    def test_outbox_sent_tab(self, driver, base_url):
        page = OutboxPage(driver, base_url).open_sent_tab()
        source = page.get_page_source()
        assert any(kw in source for kw in ["Sent", "sent", "No email", "email"]), \
            "Sent tab should show sent emails or empty state"

