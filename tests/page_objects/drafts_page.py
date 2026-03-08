"""
Drafts Page Object
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class DraftsPage(BasePage):
    """Page Object for the Drafts page."""

    URL = "/drafts"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Draft')]")
    DRAFTS_TABLE = (By.CSS_SELECTOR, "table")
    TABLE_ROWS = (By.CSS_SELECTOR, "table tbody tr")
    STATUS_FILTER = (By.CSS_SELECTOR, "select[name='status']")
    CAMPAIGN_FILTER = (By.CSS_SELECTOR, "select[name='campaign_id']")
    BULK_APPROVE_BTN = (By.CSS_SELECTOR, "form[action*='bulk-approve'] button")
    EMPTY_STATE = (By.XPATH, "//*[contains(text(), 'No draft')]")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_row_count(self) -> int:
        rows = self.find_all(self.TABLE_ROWS)
        return len([r for r in rows if "No draft" not in r.text])

    def has_empty_state(self) -> bool:
        return self.exists(self.EMPTY_STATE)

