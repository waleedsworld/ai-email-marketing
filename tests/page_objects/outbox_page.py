"""
Outbox Page Object
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class OutboxPage(BasePage):
    """Page Object for the Outbox page."""

    URL = "/outbox"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Outbox') or contains(text(), 'Send')]")
    QUEUE_TAB = (By.XPATH, "//a[contains(@href, 'tab=queue')] | //button[contains(text(), 'Queue')]")
    SENT_TAB = (By.XPATH, "//a[contains(@href, 'tab=sent')] | //button[contains(text(), 'Sent')]")
    SEND_ALL_BTN = (By.CSS_SELECTOR, "form[action*='send-all'] button")
    TABLE_ROWS = (By.CSS_SELECTOR, "table tbody tr")
    EXPORT_BTN = (By.CSS_SELECTOR, "a[href='/outbox/export']")
    EMPTY_STATE = (By.XPATH, "//*[contains(text(), 'No email') or contains(text(), 'empty') or contains(text(), 'No approved')]")

    def open(self):
        self.navigate(self.URL)
        return self

    def open_sent_tab(self):
        self.navigate(f"{self.URL}?tab=sent")
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_row_count(self) -> int:
        rows = self.find_all(self.TABLE_ROWS)
        return len([r for r in rows if "No email" not in r.text and "empty" not in r.text.lower()])

