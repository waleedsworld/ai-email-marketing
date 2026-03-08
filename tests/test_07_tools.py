"""
Test Suite 07 — Tools Pages
==============================
Verifies AI Chat, Jina Reader, and LinkedIn Scraper tool pages.
"""

import pytest
from tests.page_objects.tools_page import ToolsChatPage, ToolsJinaPage, ToolsLinkedInPage


class TestToolsChat:
    """Test the AI Chat tool page."""

    def test_chat_page_loads(self, driver, base_url):
        page = ToolsChatPage(driver, base_url).open()
        assert page.is_loaded(), "Chat page did not load"

    def test_chat_page_title(self, driver, base_url):
        page = ToolsChatPage(driver, base_url).open()
        title = page.get_title()
        assert "Chat" in title or "AI" in title

    def test_chat_page_has_input(self, driver, base_url):
        page = ToolsChatPage(driver, base_url).open()
        source = page.get_page_source()
        assert "prompt" in source.lower() or "message" in source.lower(), \
            "Chat page should have a prompt input area"


class TestToolsJina:
    """Test the Jina Reader tool page."""

    def test_jina_page_loads(self, driver, base_url):
        page = ToolsJinaPage(driver, base_url).open()
        assert page.is_loaded(), "Jina page did not load"

    def test_jina_page_title(self, driver, base_url):
        page = ToolsJinaPage(driver, base_url).open()
        assert "Jina" in page.get_title()

    def test_jina_page_has_url_input(self, driver, base_url):
        page = ToolsJinaPage(driver, base_url).open()
        assert page.exists(page.URL_INPUT), "Jina page should have a URL input"

    def test_jina_page_has_fetch_button(self, driver, base_url):
        page = ToolsJinaPage(driver, base_url).open()
        assert page.exists(page.FETCH_BTN), "Jina page should have a Fetch button"


class TestToolsLinkedIn:
    """Test the LinkedIn Scraper tool page."""

    def test_linkedin_page_loads(self, driver, base_url):
        page = ToolsLinkedInPage(driver, base_url).open()
        assert page.is_loaded(), "LinkedIn page did not load"

    def test_linkedin_page_title(self, driver, base_url):
        page = ToolsLinkedInPage(driver, base_url).open()
        assert "LinkedIn" in page.get_title()

    def test_linkedin_page_has_url_input(self, driver, base_url):
        page = ToolsLinkedInPage(driver, base_url).open()
        assert page.exists(page.URL_INPUT), "LinkedIn page should have a URL input"

    def test_linkedin_page_has_scrape_button(self, driver, base_url):
        page = ToolsLinkedInPage(driver, base_url).open()
        assert page.exists(page.SCRAPE_BTN), "LinkedIn page should have a Scrape button"

