"""
Selenium Test Suite — Shared Fixtures
======================================
Starts the Flask app in a background thread and provides
a Selenium WebDriver for each test session.
"""

import importlib.util
import os
import sys
import time
import threading
import shutil
import pytest

# Ensure project root is on path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# Selenium is only required by the browser-driven suites. It is imported
# lazily inside the fixtures below so that the pure-Python unit tests under
# tests/unit/ can be collected and run in any environment (including CI
# without a browser). When Selenium is not installed we skip collecting the
# e2e / page-object suites entirely rather than crashing the whole session.
_HAS_SELENIUM = importlib.util.find_spec("selenium") is not None

if not _HAS_SELENIUM:
    collect_ignore = ["e2e", "page_objects"]
    collect_ignore_glob = ["test_0*.py"]

BASE_URL = "http://127.0.0.1:5099"
SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")


@pytest.fixture(scope="session")
def flask_server():
    """Start the Flask app on a test port in a daemon thread."""
    # Use a separate data directory for tests to avoid polluting real data
    test_data_dir = os.path.join(PROJECT_ROOT, "data_test")
    os.makedirs(test_data_dir, exist_ok=True)

    # Patch settings path
    import app as flask_app_module
    flask_app_module.DATA_DIR = test_data_dir
    flask_app_module.SETTINGS_PATH = os.path.join(test_data_dir, "settings.json")

    # Re-initialize settings
    flask_app_module._save_settings({
        "mock_email": True,
        "ai_features": True,
        "ai_email_writing": True,
        "auto_linkedin_scrape": False,
        "auto_website_fetch": False,
        "send_throttle_seconds": 0,
        "default_sender_name": "Test Sender",
        "default_sender_email": "test@example.com",
    })

    app = flask_app_module.app
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    server_thread = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=5099, debug=False, use_reloader=False),
        daemon=True,
    )
    server_thread.start()

    # Wait for server to be ready
    import urllib.request
    for _ in range(30):
        try:
            urllib.request.urlopen(BASE_URL + "/")
            break
        except Exception:
            time.sleep(0.3)
    else:
        pytest.fail("Flask server did not start in time")

    yield BASE_URL

    # Cleanup test data
    if os.path.exists(test_data_dir):
        shutil.rmtree(test_data_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def driver(flask_server):
    """Create a Selenium WebDriver for the test session."""
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService
    from selenium.webdriver.chrome.options import Options as ChromeOptions

    options = ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")

    try:
        from webdriver_manager.chrome import ChromeDriverManager
        service = ChromeService(ChromeDriverManager().install())
        browser = webdriver.Chrome(service=service, options=options)
    except Exception:
        # Fallback: try system Chrome/Chromium
        browser = webdriver.Chrome(options=options)

    browser.implicitly_wait(5)
    browser.set_page_load_timeout(30)

    yield browser

    browser.quit()


@pytest.fixture(scope="session")
def base_url(flask_server):
    """Return the base URL of the running Flask server."""
    return flask_server


@pytest.fixture(autouse=True)
def screenshot_on_failure(request):
    """Take a screenshot if a browser-driven test fails.

    Only tests that actually request the ``driver`` fixture trigger a
    screenshot; pure unit tests never spin up a browser.
    """
    yield
    if "driver" not in request.fixturenames:
        return
    rep_call = getattr(request.node, "rep_call", None)
    if rep_call and rep_call.failed:
        driver = request.getfixturevalue("driver")
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        name = request.node.name.replace("/", "_").replace("::", "_")
        path = os.path.join(SCREENSHOTS_DIR, f"FAIL_{name}.png")
        driver.save_screenshot(path)


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Attach test result to the request node for screenshot fixture."""
    import pluggy
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

