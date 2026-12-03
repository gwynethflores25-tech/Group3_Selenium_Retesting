import csv
import time
from datetime import datetime

from selenium import webdriver
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ==========================================
# TC-WALD-08: VERIFY 10 ASSIGNED LEADS
# Module: Telemarketer Module - Update All Distribution of 10 Leads

# ==========================================

TEST_ID = "TC_WALD_08"
EMAIL = "gwynethmallari80@gmail.com"
PASSWORD = "Password123!"
URL = "https://sortrleaddistribution-client.onrender.com/"
EXPECTED_LEAD_COUNT = 10
ZOOM_LEVEL = 1.0  # 100% browser zoom

# The website is slow (Render cold start), so every wait is 4 minutes.
WAIT_TIMEOUT = 240       # seconds (4 minutes) for every element/page wait
PAGE_LOAD_TIMEOUT = 240  # seconds (4 minutes) for the page to load

# Locators (aligned with TC-WALD-08 and the lesson guide)
ROW_SELECTOR = 'div[role="row"][data-rowindex]'
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)

# ==========================================
# TEST RECEIPT HELPERS
# ==========================================

CHECK_NAMES = [
    "Login",
    "Assigned Leads Section",
    "Batch Check",
]

results = []  # list of (check name, status, detail)


def record(name, status, detail=""):
    results.append((name, status, detail))
    print(f"[{status.upper()}] {name}" + (f" - {detail}" if detail else ""))


def run_check(name, action):
    """Run one check. Returns True if it passed, False if it failed."""
    try:
        action()
        record(name, "Passed")
        return True
    except Exception as error:
        reason = type(error).__name__
        message = str(error).strip().splitlines()[0] if str(error).strip() else ""
        record(name, "Failed", f"{reason}: {message}" if message else reason)
        return False


def print_receipt(started_at):
    elapsed = time.time() - started_at
    done = {name for name, _, _ in results}
    for name in CHECK_NAMES:
        if name not in done:
            results.append((name, "Skipped", "Not run because an earlier check failed"))

    passed = sum(1 for _, s, _ in results if s == "Passed")
    failed = sum(1 for _, s, _ in results if s == "Failed")
    skipped = sum(1 for _, s, _ in results if s == "Skipped")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_name = f"{TEST_ID}_Report_{stamp}.csv"

    with open(csv_name, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Test ID", "Check", "Status", "Detail"])
        for name, status, detail in results:
            writer.writerow([TEST_ID, name, status, detail])

    line = "=" * 42
    print()
    print(line)
    print("TEST RECEIPTS")
    print(line)
    for name, status, _ in results:
        print(f"{status}: {name}")
    print()
    print(line)
    print(f"COMPLETED IN: {elapsed:.1f}s")
    print(line)
    print(f"Total Checks: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")
    print(f"CSV Report: {csv_name}")
    print(line)
    print(f"OVERALL RESULT: {'PASSED' if failed == 0 and skipped == 0 else 'FAILED'}")
    print(line)


# ==========================================
# CONFIGURE CHROME
# ==========================================

started_at = time.time()
options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-extensions")
options.add_argument("--no-first-run")

driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
wait = WebDriverWait(driver, WAIT_TIMEOUT)


def set_zoom(zoom_level=ZOOM_LEVEL):
    """Set browser page zoom (e.g., 0.5 for 50%)."""
    driver.execute_script(f"document.body.style.zoom = '{zoom_level}';")


def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.3)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def lead_key(row):
    return row.get_attribute("data-id") or f"rowindex-{row.get_attribute('data-rowindex')}"


def lead_summary(row):
    parts = [p.strip() for p in row.text.split("\n") if p.strip()]
    return " | ".join(parts[:3])


# ==========================================
# CHECK FUNCTIONS
# ==========================================


def check_login():
    print(f"(Waiting up to {WAIT_TIMEOUT}s per step in case the Render app is waking up)")
    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    set_zoom()

    email_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    )
    email_field.clear()
    email_field.send_keys(EMAIL)

    password_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    )
    password_field.clear()
    password_field.send_keys(PASSWORD)

    login_button = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    )
    safe_click(login_button)

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )
    set_zoom()


def check_assigned_leads_section():
    leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
    safe_click(leads_link)

    wait.until(
        EC.visibility_of_element_located(
            (
                By.XPATH,
                "//*[normalize-space()='ASSIGNED LEADS' or normalize-space()='LEADS']",
            )
        )
    )
    set_zoom()


def check_batch_leads():
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ROW_SELECTOR)))
    time.sleep(2)  # let all rows finish rendering

    rows = driver.find_elements(By.CSS_SELECTOR, ROW_SELECTOR)
    leads = [(lead_key(r), lead_summary(r)) for r in rows]
    keys = [k for k, _ in leads]
    summaries = [s for _, s in leads if s]

    actual_count = len(leads)
    unique_key_count = len(set(keys))
    unique_content_count = len(set(summaries))

    print(f"Expected assigned leads : {EXPECTED_LEAD_COUNT}")
    print(f"Actual assigned leads   : {actual_count}")
    print(f"Unique row IDs          : {unique_key_count}")
    print(f"Unique lead entries     : {unique_content_count}")

    print("\nLeads found in table:")
    for idx, (_, summary) in enumerate(leads, start=1):
        print(f"  {idx}. {summary}")

    problems = []
    if unique_key_count != actual_count or unique_content_count != actual_count:
        problems.append(
            f"Duplicate leads found ({actual_count} rows, {unique_content_count} unique)."
        )
    if len(summaries) != actual_count:
        problems.append("One or more lead rows are blank or improperly formatted.")
    if actual_count != EXPECTED_LEAD_COUNT:
        problems.append(
            f"Expected {EXPECTED_LEAD_COUNT} leads, but only {actual_count} were displayed."
        )

    if problems:
        raise Exception(" ".join(problems))


# ==========================================
# RUN THE TEST
# ==========================================

steps = [
    ("Login", check_login),
    ("Assigned Leads Section", check_assigned_leads_section),
    ("Batch Check", check_batch_leads),
]

try:
    print("==========================================")
    print(f"{TEST_ID}: VERIFY 10 ASSIGNED LEADS")
    print("==========================================")
    for step_name, step_action in steps:
        if not run_check(step_name, step_action):
            print("Current URL:", driver.current_url)
            break
finally:
    print_receipt(started_at)
    input("\nPress Enter to close the browser...")
    try:
        driver.quit()
    except Exception:
        pass