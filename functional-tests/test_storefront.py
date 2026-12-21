"""End-to-end user journeys through the real frontend, catalog, orders and Postgres containers."""
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def wait(d, cond, t=15):
    return WebDriverWait(d, t).until(cond)


def open_shop(d, base_url):
    d.get(base_url + "/")
    d.execute_script("localStorage.clear()")
    d.get(base_url + "/")
    wait(d, lambda d: len(d.find_elements(By.CSS_SELECTOR, ".piece")) == 8)


def click(d, el):
    # The header is sticky, so bring the element to the middle of the window before clicking.
    d.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", el)
    el.click()


def add(d, name):
    click(d, piece(d, name).find_element(By.CSS_SELECTOR, ".add"))


def text_is(d, element_id, expected):
    """Wait until an element shows the expected text (the bag drawer animates open)."""
    wait(d, lambda d: d.find_element(By.ID, element_id).text == expected)
    return True


def piece(d, name):
    return d.find_element(By.XPATH, f"//li[contains(@class,'piece')][.//h3[normalize-space()='{name}']]")


def stock_of(d, name):
    return int(piece(d, name).find_element(By.CSS_SELECTOR, ".stock").text.split()[0])


def test_home_page_shows_the_catalog(driver, base_url):
    open_shop(driver, base_url)
    assert driver.title == "Ajrak House"
    assert driver.find_element(By.TAG_NAME, "h1").text == "Block-printed by hand in Matiari, Sindh"
    names = [h.text for h in driver.find_elements(By.CSS_SELECTOR, ".piece h3")]
    assert "Classic ajrak shawl" in names and len(names) == 8
    assert driver.find_elements(By.CSS_SELECTOR, ".swatch svg"), "product prints should be drawn"


def test_adding_to_bag_updates_count_and_total(driver, base_url):
    open_shop(driver, base_url)
    add(driver, "Classic ajrak shawl")
    add(driver, "Table runner")
    assert text_is(driver, "bag-count", "2")
    driver.find_element(By.ID, "open-bag").click()
    wait(driver, EC.visibility_of_element_located((By.ID, "checkout")))
    assert len(driver.find_elements(By.CSS_SELECTOR, "#bag-lines .line")) == 2
    assert text_is(driver, "bag-total", "Rs 6,700")


def test_quantity_stepper_changes_total(driver, base_url):
    open_shop(driver, base_url)
    add(driver, "Printed tote bag")
    driver.find_element(By.ID, "open-bag").click()
    wait(driver, EC.visibility_of_element_located((By.ID, "checkout")))
    click(driver, driver.find_element(By.CSS_SELECTOR, "#bag-lines .qty button[data-d='1']"))
    assert text_is(driver, "bag-total", "Rs 3,000")


def test_checkout_places_order_and_reduces_stock(driver, base_url):
    open_shop(driver, base_url)
    before = stock_of(driver, "Indigo dupatta")
    add(driver, "Indigo dupatta")
    driver.find_element(By.ID, "open-bag").click()
    email = f"selenium-{int(time.time())}@example.com"
    driver.find_element(By.ID, "customer").send_keys("Selenium Tester")
    driver.find_element(By.ID, "email").send_keys(email)
    driver.find_element(By.ID, "place-order").click()
    title = wait(driver, EC.visibility_of_element_located((By.ID, "placed-title")))
    assert title.text.startswith("Order ") and title.text.endswith(" placed")
    assert "Rs 3,400" in driver.find_element(By.ID, "placed-text").text
    driver.find_element(By.ID, "close-bag").click()
    wait(driver, lambda d: stock_of(d, "Indigo dupatta") == before - 1)
    assert text_is(driver, "bag-count", "0")


def test_orders_page_finds_order_by_email(driver, base_url):
    open_shop(driver, base_url)
    add(driver, "Table runner")
    driver.find_element(By.ID, "open-bag").click()
    email = f"lookup-{int(time.time())}@example.com"
    driver.find_element(By.ID, "customer").send_keys("Lookup Tester")
    driver.find_element(By.ID, "email").send_keys(email)
    driver.find_element(By.ID, "place-order").click()
    wait(driver, EC.visibility_of_element_located((By.ID, "see-orders"))).click()
    order = wait(driver, EC.visibility_of_element_located((By.CSS_SELECTOR, "#orders-list .order")))
    assert "1 × Table runner, Rs 1,900" in order.text
    assert "Lookup Tester" in order.text


def test_checkout_requires_name_and_email(driver, base_url):
    open_shop(driver, base_url)
    add(driver, "Bedsheet set")
    driver.find_element(By.ID, "open-bag").click()
    driver.find_element(By.ID, "place-order").click()
    # The browser blocks the submit: no order is placed and the name field reports it is missing.
    assert driver.find_element(By.ID, "placed").get_attribute("hidden") is not None
    assert driver.execute_script("return document.getElementById('customer').validity.valueMissing")


def test_empty_bag_explains_what_to_do(driver, base_url):
    open_shop(driver, base_url)
    driver.find_element(By.ID, "open-bag").click()
    msg = wait(driver, EC.visibility_of_element_located((By.ID, "bag-empty")))
    assert "Add a piece from the shop" in msg.text
