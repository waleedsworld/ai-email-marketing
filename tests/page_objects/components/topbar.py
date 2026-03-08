"""
Topbar Component — Page Object for the top navigation bar.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class TopbarComponent(BasePage):
    """Page Object for the topbar component."""

    TOPBAR = (By.CSS_SELECTOR, "header, [class*='topbar'], [class*='border-b']")
    SEARCH_INPUT = (By.CSS_SELECTOR, "input[type='search'], input[name='q'], input[placeholder*='Search']")

    def topbar_is_visible(self) -> bool:
        return self.exists(self.TOPBAR)

    def search(self, query: str):
        self.type_text(self.SEARCH_INPUT, query)

