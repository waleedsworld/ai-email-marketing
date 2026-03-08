"""
Test Suite 01 — Navigation & Layout
====================================
Verifies that all pages load, the sidebar is present,
and navigation links work correctly.
"""

import pytest
from tests.page_objects.base_page import BasePage
from tests.page_objects.components.sidebar import SidebarComponent
from tests.page_objects.dashboard_page import DashboardPage


class TestNavigation:
    """Test basic navigation across all pages."""

    def test_dashboard_loads(self, driver, base_url):
        page = DashboardPage(driver, base_url).open()
        assert page.is_loaded(), "Dashboard page did not load"

    def test_sidebar_visible_on_dashboard(self, driver, base_url):
        DashboardPage(driver, base_url).open()
        sidebar = SidebarComponent(driver, base_url)
        assert sidebar.sidebar_is_visible(), "Sidebar is not visible"

    def test_sidebar_has_nav_links(self, driver, base_url):
        DashboardPage(driver, base_url).open()
        sidebar = SidebarComponent(driver, base_url)
        links = sidebar.get_nav_links()
        assert len(links) >= 5, f"Expected at least 5 nav links, got {len(links)}"

    def test_navigate_to_leads(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_leads()
        sidebar.wait_for_url_contains("/leads")
        assert "/leads" in driver.current_url

    def test_navigate_to_campaigns(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_campaigns()
        sidebar.wait_for_url_contains("/campaigns")
        assert "/campaigns" in driver.current_url

    def test_navigate_to_drafts(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_drafts()
        sidebar.wait_for_url_contains("/drafts")
        assert "/drafts" in driver.current_url

    def test_navigate_to_outbox(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_outbox()
        sidebar.wait_for_url_contains("/outbox")
        assert "/outbox" in driver.current_url

    def test_navigate_to_templates(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_templates()
        sidebar.wait_for_url_contains("/templates")
        assert "/templates" in driver.current_url

    def test_navigate_to_settings(self, driver, base_url):
        sidebar = SidebarComponent(driver, base_url)
        sidebar.navigate("/")
        sidebar.go_to_settings()
        sidebar.wait_for_url_contains("/settings")
        assert "/settings" in driver.current_url

    def test_all_pages_return_200(self, driver, base_url):
        """Verify all main pages load without errors (no 500 page)."""
        pages = [
            "/", "/leads", "/leads/new", "/campaigns", "/campaigns/new",
            "/drafts", "/outbox", "/templates", "/templates/new",
            "/tools/chat", "/tools/jina", "/tools/linkedin", "/settings",
        ]
        for path in pages:
            page = BasePage(driver, base_url)
            page.navigate(path)
            assert "500" not in driver.title, f"Page {path} returned 500 error"
            assert "Server Error" not in driver.page_source, f"Page {path} has server error"

    def test_404_page(self, driver, base_url):
        page = BasePage(driver, base_url)
        page.navigate("/this-page-does-not-exist")
        assert "404" in driver.page_source or "Not Found" in driver.page_source

