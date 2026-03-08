"""
Sidebar Component — Page Object for the sidebar navigation.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class SidebarComponent(BasePage):
    """Page Object for the sidebar navigation component."""

    # Locators
    SIDEBAR = (By.CSS_SELECTOR, "aside, nav, [class*='sidebar'], [class*='w-56'], [class*='w-60']")
    NAV_LINKS = (By.CSS_SELECTOR, "aside a, nav a")
    DASHBOARD_LINK = (By.CSS_SELECTOR, "a[href='/']")
    LEADS_LINK = (By.CSS_SELECTOR, "a[href='/leads']")
    CAMPAIGNS_LINK = (By.CSS_SELECTOR, "a[href='/campaigns']")
    DRAFTS_LINK = (By.CSS_SELECTOR, "a[href='/drafts']")
    OUTBOX_LINK = (By.CSS_SELECTOR, "a[href='/outbox']")
    TEMPLATES_LINK = (By.CSS_SELECTOR, "a[href='/templates']")
    SETTINGS_LINK = (By.CSS_SELECTOR, "a[href='/settings']")
    TOOLS_CHAT_LINK = (By.CSS_SELECTOR, "a[href='/tools/chat']")
    TOOLS_JINA_LINK = (By.CSS_SELECTOR, "a[href='/tools/jina']")
    TOOLS_LINKEDIN_LINK = (By.CSS_SELECTOR, "a[href='/tools/linkedin']")

    def sidebar_is_visible(self) -> bool:
        return self.exists(self.SIDEBAR)

    def get_nav_links(self) -> list:
        return self.find_all(self.NAV_LINKS)

    def go_to_dashboard(self):
        self.click(self.DASHBOARD_LINK)

    def go_to_leads(self):
        self.click(self.LEADS_LINK)

    def go_to_campaigns(self):
        self.click(self.CAMPAIGNS_LINK)

    def go_to_drafts(self):
        self.click(self.DRAFTS_LINK)

    def go_to_outbox(self):
        self.click(self.OUTBOX_LINK)

    def go_to_templates(self):
        self.click(self.TEMPLATES_LINK)

    def go_to_settings(self):
        self.click(self.SETTINGS_LINK)

    def go_to_tools_chat(self):
        self.click(self.TOOLS_CHAT_LINK)

    def go_to_tools_jina(self):
        self.click(self.TOOLS_JINA_LINK)

    def go_to_tools_linkedin(self):
        self.click(self.TOOLS_LINKEDIN_LINK)

