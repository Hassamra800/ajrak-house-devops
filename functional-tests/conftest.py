import os
from pathlib import Path

import pytest
from selenium import webdriver

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
SELENIUM_URL = os.getenv("SELENIUM_URL", "http://localhost:4444")
SHOTS = Path(__file__).parent / "screenshots"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture
def driver():
    opts = webdriver.ChromeOptions()
    for a in ("--headless=new", "--no-sandbox", "--window-size=1366,900"):
        opts.add_argument(a)
    d = webdriver.Remote(command_executor=SELENIUM_URL, options=opts)
    d.implicitly_wait(2)
    yield d
    d.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save a browser screenshot for every failed test, named after the test."""
    outcome = yield
    rep = outcome.get_result()
    d = item.funcargs.get("driver")
    if rep.when == "call" and rep.failed and d:
        SHOTS.mkdir(exist_ok=True)
        path = SHOTS / f"{item.name}.png"
        d.save_screenshot(str(path))
        rep.sections.append(("failure screenshot", str(path)))
