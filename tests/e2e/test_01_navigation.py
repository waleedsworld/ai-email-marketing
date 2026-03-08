"""
E2E Test 01 — Navigation & Layout
===================================
Verifies all pages load without errors, sidebar navigation works,
and the layout is consistent across all pages.
"""

import pytest
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


class TestAllPagesLoad:
    """Every page should load without 500 errors or JS crashes."""

    PAGES = [
        ("/", "Dashboard"),
        ("/leads", "Leads"),
        ("/leads/new", "New Lead"),
        ("/campaigns", "Campaigns"),
        ("/campaigns/new", "New Campaign"),
        ("/drafts", "Drafts"),
        ("/outbox", "Outbox"),
        ("/templates", "Templates"),
        ("/templates/new", "New Template"),
        ("/tools/chat", "AI Chat"),
        ("/tools/jina", "Jina Reader"),
        ("/tools/linkedin", "LinkedIn"),
        ("/settings", "Settings"),
        ("/businesses", "Businesses"),
        ("/businesses/new", "New Business"),
        ("/assets", "Assets"),
    ]

    @pytest.mark.parametrize("path,name", PAGES, ids=[p[1] for p in PAGES])
    def test_page_loads_without_error(self, helper: SeleniumHelper, seeded_data, path, name):
        """Each page should load without a 500 error."""
        helper.go(path)
        source = helper.page_source()
        assert "Server Error" not in source, f"{name} page ({path}) returned a server error"
        assert "Traceback" not in source, f"{name} page ({path}) shows a Python traceback"
        assert "500" not in helper.title(), f"{name} page ({path}) has 500 in title"

    def test_404_page(self, helper: SeleniumHelper, seeded_data):
        """Non-existent page should show 404."""
        helper.go("/this-page-does-not-exist-at-all")
        source = helper.page_source()
        assert "404" in source or "Not Found" in source


class TestSidebarNavigation:
    """Sidebar should be present and all links should work."""

    SIDEBAR = (By.CSS_SELECTOR, "aside")
    NAV_LINKS = (By.CSS_SELECTOR, "aside nav a")

    def test_sidebar_visible(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        assert helper.exists(self.SIDEBAR), "Sidebar should be visible on dashboard"

    def test_sidebar_has_all_nav_links(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        links = helper.find_all(self.NAV_LINKS)
        hrefs = [l.get_attribute("href") for l in links]
        href_paths = [h.split(helper.base_url)[-1] if helper.base_url in h else h for h in hrefs]

        expected = ["/", "/leads", "/campaigns", "/drafts", "/outbox", "/templates", "/assets"]
        for exp in expected:
            assert any(exp in h for h in href_paths), f"Sidebar missing link to {exp}"

    def test_sidebar_dashboard_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/leads")
        helper.click((By.CSS_SELECTOR, "aside a[href='/']"))
        helper.wait_url_contains("/")
        assert helper.current_path() == "/" or "Dashboard" in helper.title()

    def test_sidebar_leads_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/leads']"))
        helper.wait_url_contains("/leads")

    def test_sidebar_campaigns_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/campaigns']"))
        helper.wait_url_contains("/campaigns")

    def test_sidebar_templates_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/templates']"))
        helper.wait_url_contains("/templates")

    def test_sidebar_drafts_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/drafts']"))
        helper.wait_url_contains("/drafts")

    def test_sidebar_outbox_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/outbox']"))
        helper.wait_url_contains("/outbox")

    def test_sidebar_settings_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/settings']"))
        helper.wait_url_contains("/settings")

    def test_sidebar_assets_link(self, helper: SeleniumHelper, seeded_data):
        helper.go("/")
        helper.click((By.CSS_SELECTOR, "aside a[href='/assets']"))
        helper.wait_url_contains("/assets")

    def test_sidebar_tools_expandable(self, helper: SeleniumHelper, seeded_data):
        """Tools section should expand to show sub-links."""
        helper.go("/")
        # Click the Tools button to expand
        tools_btn = (By.XPATH, "//aside//button[contains(., 'Tools')]")
        if helper.exists(tools_btn):
            helper.click(tools_btn)
            helper.sleep(0.5)
            # Check sub-links appear
            assert helper.exists((By.CSS_SELECTOR, "aside a[href='/tools/chat']"))
            assert helper.exists((By.CSS_SELECTOR, "aside a[href='/tools/jina']"))
            assert helper.exists((By.CSS_SELECTOR, "aside a[href='/tools/linkedin']"))


class TestBusinessSwitcher:
    """Business switcher in sidebar should work."""

    def test_business_switcher_visible(self, helper: SeleniumHelper, seeded_data):
        """After seeding, business switcher should show the business name."""
        helper.go("/")
        source = helper.page_source()
        assert "E2E Test Corp" in source or "Select Business" in source or "Add Your First Business" in source

