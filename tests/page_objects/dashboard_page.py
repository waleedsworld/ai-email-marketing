"""
Dashboard Page Object
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class DashboardPage(BasePage):
    """Page Object for the Dashboard page."""

    URL = "/"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Dashboard') or contains(text(), 'dashboard')]")
    KPI_CARDS = (By.CSS_SELECTOR, "[class*='rounded-xl'], [class*='shadow-card']")
    TOTAL_LEADS = (By.XPATH, "//*[contains(text(), 'Total Leads') or contains(text(), 'total leads')]")
    TOTAL_SENT = (By.XPATH, "//*[contains(text(), 'Sent') or contains(text(), 'sent')]")
    ACTIVE_CAMPAIGNS = (By.XPATH, "//*[contains(text(), 'Active Campaign') or contains(text(), 'campaign')]")
    RECENT_ACTIVITY = (By.XPATH, "//*[contains(text(), 'Recent') or contains(text(), 'Activity')]")

    def open(self):
        self.navigate(self.URL)
        # Allow extra time for first page load (CDN scripts, etc.)
        import time
        time.sleep(2)
        return self

    def is_loaded(self) -> bool:
        return "Dashboard" in self.get_title() or "AI Based" in self.get_title()

    def get_kpi_cards(self) -> list:
        return self.find_all(self.KPI_CARDS)

    def has_total_leads_kpi(self) -> bool:
        return self.exists(self.TOTAL_LEADS)

    def has_recent_activity(self) -> bool:
        return self.exists(self.RECENT_ACTIVITY)

