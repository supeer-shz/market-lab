"""Exercise the exact static build with the runner's Chrome and ChromeDriver."""
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
options.add_argument("--window-size=1360,960")
options.add_argument("--disable-dev-shm-usage")
with webdriver.Chrome(options=options) as driver:
    wait = WebDriverWait(driver, 50)

    def find(selector):
        return driver.find_element(By.CSS_SELECTOR, selector)

    driver.get("http://127.0.0.1:8099/ops.html?lang=ja")
    wait.until(lambda _: find("#snapshot").text == "PostgreSQL #001")
    assert find("#rows").text == "240"
    for num, fault in enumerate(["duplicate", "gap", "none"], start=2):
        find(f'[data-action="{fault}"]').click()
        wait.until(lambda _: find("#total").text == str(num))
        assert find("#snapshot").text == ("PostgreSQL #004" if num == 4 else "PostgreSQL #001")
    assert find("#open").text == "0 OPEN"
    assert find("#failed").text == "2"
    find("#screen").click()
    wait.until(lambda _: len(driver.find_elements(By.CSS_SELECTOR, "#viewer[src]")) > 0)
    driver.switch_to.frame(find("#viewer"))
    wait.until(lambda _: "#4" in find("#source").text)
    assert "4/4" in find("#result").text
    print("Japanese dashboard, drill, recovery and snapshot passed")
