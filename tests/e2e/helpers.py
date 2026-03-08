"""
SeleniumHelper — Robust helper class for E2E testing.
=====================================================
Provides reliable click, fill, wait, screenshot, and JS-error
capture methods that handle common Selenium pitfalls.

When a VideoRecorder is active (set via ``set_recorder``), every
interaction automatically injects bounding-box highlights and action
labels so the recorded video shows exactly what the test is doing.
"""

import os
import time
import json
from typing import Optional

from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, ElementClickInterceptedException,
    StaleElementReferenceException, ElementNotInteractableException,
    JavascriptException,
)

SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Global Recorder Singleton
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_recorder = None


def set_recorder(recorder):
    """Set the global VideoRecorder instance (called once from runner/conftest)."""
    global _recorder
    _recorder = recorder


def get_recorder():
    """Get the global VideoRecorder instance (called from every helper method)."""
    return _recorder


def section_title(title: str, subtitle: str = "", duration: float = 4):
    """Insert a title card into the recording (if active)."""
    rec = get_recorder()
    if rec:
        rec.title_card(title, subtitle, duration)


class SeleniumHelper:
    """Robust Selenium helper with fallback strategies."""

    DEFAULT_TIMEOUT = 10
    LONG_TIMEOUT = 60  # For AI operations

    def __init__(self, driver: WebDriver, base_url: str):
        self.driver = driver
        self.base_url = base_url
        self._console_errors: list[str] = []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Recording Hooks
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def _highlight(self, element, action_text: str = ""):
        """Inject a bounding-box highlight over an element (if recording)."""
        rec = get_recorder()
        if rec and element is not None:
            rec.highlight_element(element, action_text)
            time.sleep(0.8)  # hold long enough for multiple frames at 4 FPS

    def _unhighlight(self):
        """Remove the bounding-box highlight (if recording)."""
        rec = get_recorder()
        if rec:
            time.sleep(0.3)  # brief pause to show the result of the action
            rec.remove_highlight()

    def _add_api_status_overlay(self, message: str, color: str = "#3B82F6"):
        """Show an API status overlay in the recording."""
        rec = get_recorder()
        if rec:
            rec.add_overlay_text(message, color)
            time.sleep(1.0)  # hold for capture
            rec.remove_overlay_text()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Navigation
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def go(self, path: str = "/"):
        """Navigate to a path relative to base_url."""
        url = f"{self.base_url}{path}"
        # Show navigation banner in recording
        rec = get_recorder()
        if rec:
            rec.show_navigation_banner(path)
            time.sleep(0.8)  # hold banner so viewer sees the target
        self.driver.get(url)
        self._wait_for_page_ready()
        if rec:
            rec.remove_navigation_banner()
            time.sleep(0.6)  # pause to let viewer see the loaded page
        return self

    def refresh(self):
        """Refresh the current page."""
        self.driver.refresh()
        self._wait_for_page_ready()
        return self

    def current_url(self) -> str:
        return self.driver.current_url

    def current_path(self) -> str:
        from urllib.parse import urlparse
        return urlparse(self.driver.current_url).path

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Waiting
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def _wait_for_page_ready(self, timeout: int = 10):
        """Wait for the page to be fully loaded."""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
        except TimeoutException:
            pass  # Continue anyway
        # Small delay for Alpine.js / HTMX to initialize
        time.sleep(0.3)

    def wait(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for element to be present in DOM."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.presence_of_element_located(locator)
        )

    def wait_visible(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for element to be visible."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )

    def wait_clickable(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for element to be clickable."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable(locator)
        )

    def wait_gone(self, locator: tuple, timeout: int = None) -> bool:
        """Wait for element to disappear."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.invisibility_of_element_located(locator)
            )
            return True
        except TimeoutException:
            return False

    def wait_url_contains(self, text: str, timeout: int = None):
        """Wait until URL contains text."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        WebDriverWait(self.driver, timeout).until(EC.url_contains(text))

    def wait_text_present(self, locator: tuple, text: str, timeout: int = None):
        """Wait for element to contain specific text."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        WebDriverWait(self.driver, timeout).until(
            EC.text_to_be_present_in_element(locator, text)
        )

    def wait_for_ajax(self, timeout: int = 10):
        """Wait for all AJAX/fetch requests to complete."""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(
                    "return typeof htmx === 'undefined' || htmx.findAll('.htmx-request').length === 0"
                )
            )
        except (TimeoutException, JavascriptException):
            pass

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Finding Elements
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def find(self, locator: tuple) -> WebElement:
        """Find a single element."""
        return self.driver.find_element(*locator)

    def find_all(self, locator: tuple) -> list[WebElement]:
        """Find all matching elements."""
        return self.driver.find_elements(*locator)

    def exists(self, locator: tuple) -> bool:
        """Check if element exists in DOM."""
        try:
            self.driver.find_element(*locator)
            return True
        except NoSuchElementException:
            return False

    def is_visible(self, locator: tuple) -> bool:
        """Check if element exists and is visible."""
        try:
            el = self.driver.find_element(*locator)
            return el.is_displayed()
        except NoSuchElementException:
            return False

    def count(self, locator: tuple) -> int:
        """Count matching elements."""
        return len(self.find_all(locator))

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Clicking — with JS fallback
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def click(self, locator_or_element, timeout: int = None):
        """Click element with fallback to JS click if intercepted."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self._resolve_element(locator_or_element, timeout)

        # Recording highlight
        label = self._element_label(el, "Click")
        self._highlight(el, label)

        try:
            el.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            # Fallback: scroll into view and try JS click
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", el
            )
        finally:
            self._unhighlight()

    def js_click(self, locator_or_element, timeout: int = None):
        """Force click via JavaScript."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self._resolve_element(locator_or_element, timeout)
        self.driver.execute_script("arguments[0].click();", el)

    def double_click(self, locator_or_element, timeout: int = None):
        """Double-click an element."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self._resolve_element(locator_or_element, timeout)
        ActionChains(self.driver).double_click(el).perform()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Filling Forms
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def fill(self, locator: tuple, text: str, clear: bool = True, timeout: int = None):
        """Fill a text input/textarea."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self.wait_visible(locator, timeout)

        # Recording highlight
        display_text = text[:30] + "…" if len(text) > 30 else text
        self._highlight(el, f"Type: {display_text}")

        if clear:
            el.clear()
            # Extra clear for stubborn inputs
            el.send_keys(Keys.CONTROL + "a")
            el.send_keys(Keys.DELETE)
        el.send_keys(text)
        self._unhighlight()

    def fill_by_js(self, locator: tuple, text: str, timeout: int = None):
        """Fill input via JavaScript (for inputs that resist normal typing)."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self.wait(locator, timeout)
        self.driver.execute_script(
            "arguments[0].value = arguments[1]; "
            "arguments[0].dispatchEvent(new Event('input', {bubbles: true})); "
            "arguments[0].dispatchEvent(new Event('change', {bubbles: true}));",
            el, text
        )

    def select(self, locator: tuple, value: str = None, text: str = None, timeout: int = None):
        """Select option from <select> by value or visible text."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self.wait_visible(locator, timeout)

        display = text or value or ""
        self._highlight(el, f"Select: {display}")

        sel = Select(el)
        if value is not None:
            sel.select_by_value(value)
        elif text is not None:
            sel.select_by_visible_text(text)
        self._unhighlight()

    def check(self, locator: tuple, should_be_checked: bool = True, timeout: int = None):
        """Check or uncheck a checkbox."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self.wait_clickable(locator, timeout)

        action = "Check" if should_be_checked else "Uncheck"
        self._highlight(el, action)

        if el.is_selected() != should_be_checked:
            # Use direct click to avoid double-highlight from self.click()
            try:
                el.click()
            except (ElementClickInterceptedException, ElementNotInteractableException):
                self.driver.execute_script("arguments[0].click();", el)
        self._unhighlight()

    def submit_form(self, form_locator: tuple = None, submit_btn_locator: tuple = None):
        """Submit a form by clicking submit button or submitting the form element."""
        if submit_btn_locator:
            self.click(submit_btn_locator)
        elif form_locator:
            form = self.find(form_locator)
            form.submit()
        else:
            raise ValueError("Provide either form_locator or submit_btn_locator")

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Getting Values
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def text(self, locator: tuple, timeout: int = None) -> str:
        """Get element text content."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return self.wait(locator, timeout).text

    def value(self, locator: tuple, timeout: int = None) -> str:
        """Get input value."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return self.wait(locator, timeout).get_attribute("value") or ""

    def attr(self, locator: tuple, attribute: str, timeout: int = None) -> Optional[str]:
        """Get element attribute."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        return self.wait(locator, timeout).get_attribute(attribute)

    def page_source(self) -> str:
        """Get full page source."""
        return self.driver.page_source

    def title(self) -> str:
        """Get page title."""
        return self.driver.title

    def has_text(self, text: str) -> bool:
        """Check if text appears anywhere on the page."""
        return text in self.driver.page_source

    def has_text_in(self, locator: tuple, text: str) -> bool:
        """Check if text appears in a specific element."""
        try:
            el = self.find(locator)
            return text in el.text
        except NoSuchElementException:
            return False

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Alpine.js / Dynamic UI Helpers
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def alpine_set(self, element_locator: tuple, property_name: str, value):
        """Set an Alpine.js data property on an element."""
        el = self.find(element_locator)
        value_js = json.dumps(value)
        self.driver.execute_script(
            f"Alpine.$data(arguments[0]).{property_name} = {value_js};", el
        )
        time.sleep(0.3)  # Let Alpine react

    def alpine_get(self, element_locator: tuple, property_name: str):
        """Get an Alpine.js data property from an element."""
        el = self.find(element_locator)
        return self.driver.execute_script(
            f"return Alpine.$data(arguments[0]).{property_name};", el
        )

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Console Error Capture
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def get_console_errors(self) -> list[str]:
        """Get browser console errors (Chrome only)."""
        try:
            logs = self.driver.get_log("browser")
            errors = [
                log["message"] for log in logs
                if log.get("level") in ("SEVERE", "ERROR")
                and "favicon" not in log.get("message", "").lower()
            ]
            self._console_errors.extend(errors)
            return errors
        except Exception:
            return []

    def assert_no_console_errors(self):
        """Assert there are no severe console errors."""
        errors = self.get_console_errors()
        # Filter out known benign errors
        real_errors = [
            e for e in errors
            if not any(ignore in e for ignore in [
                "favicon", "ERR_CONNECTION_REFUSED", "net::ERR",
                "iconify", "fonts.googleapis", "cdn.tailwindcss",
            ])
        ]
        assert not real_errors, f"Console errors found: {real_errors}"

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Screenshots
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def screenshot(self, name: str):
        """Take a screenshot."""
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        path = os.path.join(SCREENSHOTS_DIR, f"{name}.png")
        self.driver.save_screenshot(path)
        return path

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Toast / Flash Messages
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def wait_for_toast(self, text: str = None, timeout: int = 5) -> bool:
        """Wait for a toast notification to appear."""
        try:
            toast_locator = (By.CSS_SELECTOR, "[class*='toast'], [role='alert'], .flash-message")
            el = WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(toast_locator)
            )
            if text:
                return text.lower() in el.text.lower()
            return True
        except TimeoutException:
            return False

    def has_flash_message(self, text: str = None) -> bool:
        """Check if a flash message is present."""
        source = self.page_source()
        if text:
            return text.lower() in source.lower()
        return "flash" in source.lower() or "toast" in source.lower()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  AJAX / API Calls
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def fetch_json(self, path: str, method: str = "GET", data: dict = None) -> dict:
        """Make a fetch request from the browser and return JSON."""
        if method == "GET":
            script = f"""
                return fetch('{self.base_url}{path}')
                    .then(r => r.json())
                    .catch(e => ({{error: e.message}}));
            """
        else:
            script = f"""
                return fetch('{self.base_url}{path}', {{
                    method: '{method}',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({json.dumps(data or {})})
                }}).then(r => r.json())
                  .catch(e => ({{error: e.message}}));
            """
        return self.driver.execute_async_script(f"""
            var callback = arguments[arguments.length - 1];
            {script.replace('return ', '')}.then(callback);
        """)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Scrolling
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def scroll_to_element(self, locator_or_element, timeout: int = None):
        """Scroll to an element to make it visible."""
        timeout = timeout or self.DEFAULT_TIMEOUT
        el = self._resolve_element(locator_or_element, timeout)
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", el
        )
        self.sleep(0.5)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Internal
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def _resolve_element(self, locator_or_element, timeout: int = None) -> WebElement:
        """Resolve a locator tuple or WebElement to a WebElement."""
        if isinstance(locator_or_element, WebElement):
            return locator_or_element
        return self.wait_clickable(locator_or_element, timeout)

    def _element_label(self, el: WebElement, action: str) -> str:
        """Build a human-readable label for an element (used in recording overlays)."""
        try:
            tag = el.tag_name or ""
            el_id = el.get_attribute("id") or ""
            el_name = el.get_attribute("name") or ""
            el_text = (el.text or "")[:25]
            identifier = el_id or el_name or el_text or tag
            return f"{action}: {identifier}"
        except Exception:
            return action

    def sleep(self, seconds: float = 1):
        """Explicit sleep (use sparingly)."""
        time.sleep(seconds)

