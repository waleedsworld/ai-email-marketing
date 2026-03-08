"""
Test Suite 02 — Dashboard
==========================
Verifies dashboard KPIs, recent activity, and quick actions.
"""

import pytest
from tests.page_objects.dashboard_page import DashboardPage


class TestDashboard:
    """Test the Dashboard page."""

    def test_dashboard_title(self, driver, base_url):
        page = DashboardPage(driver, base_url).open()
        title = page.get_title()
        assert "Dashboard" in title or "AI Based" in title

    def test_dashboard_has_kpi_section(self, driver, base_url):
        page = DashboardPage(driver, base_url).open()
        # Check that the page contains KPI-related text
        source = page.get_page_source()
        assert any(kw in source for kw in ["Total Leads", "Leads", "leads"]), \
            "Dashboard should display lead count"

    def test_dashboard_has_activity_section(self, driver, base_url):
        page = DashboardPage(driver, base_url).open()
        source = page.get_page_source()
        # The dashboard should have some activity or event section
        assert any(kw in source for kw in ["Recent", "Activity", "Event", "event"]), \
            "Dashboard should have a recent activity section"

    def test_dashboard_has_quick_actions(self, driver, base_url):
        page = DashboardPage(driver, base_url).open()
        source = page.get_page_source()
        # Should have links/buttons for quick actions
        assert any(kw in source for kw in ["/leads", "/campaigns", "Fetch", "New"]), \
            "Dashboard should have quick action links"

