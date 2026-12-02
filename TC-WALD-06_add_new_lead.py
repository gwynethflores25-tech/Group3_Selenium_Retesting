import csv
import time
from datetime import datetime

from selenium import webdriver
from selenium.common.exceptions import ElementClickInterceptedException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# ==========================================
# SCENARIO 1: ADD A NEW LEAD
# ==========================================

TEST_ID = "TC_WALD_06"  
EMAIL = "gwynethflores25@gmail.com"
PASSWORD = "groupthree123"

LEAD_NAME = "Cadiente, Jenzen"
LEAD_TYPE = "Brewery"
PHONE = "0412 345 678"
STREET = "San Nicolas Street"
CITY = "San Fernando"
POSTCODE = "2000"
LEAD_EMAIL = "jayrich10123@gmail.com"

# ==========================================
# TEST RECEIPT HELPERS
# ==========================================

# Every check, in the order it runs. If one fails, the rest are marked Skipped.
CHECK_NAMES = [
    "Login",
    "Add New Lead Page",
    "Lead Name",
    "Lead Type",
    "Phone Number",
    "Street Address",
    "City",
    "Postcode",
    "Lead Email",
    "Submit Form",
    "Success Message",
    "Leads Page",
    "Lead Record Verified",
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
        # Keep only the first line of the error so the CSV stays readable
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
# OPEN CHROME
# ==========================================

started_at = time.time()
driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 60)

# ==========================================
# CHECK FUNCTIONS
# ==========================================


def check_login():
    driver.get("https://sortrleaddistribution-client.onrender.com/")
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    ).send_keys(PASSWORD)
    wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    ).click()
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )


def check_add_lead_page():
    wait.until(
        EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Add New Lead']"))
    ).click()
    wait.until(EC.visibility_of_element_located((By.NAME, "name")))


def check_lead_name():
    field = wait.until(EC.visibility_of_element_located((By.NAME, "name")))
    field.send_keys(LEAD_NAME)
    assert field.get_attribute("value"), "Lead name is still empty after typing"


def check_lead_type():
    type_dropdown = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, '[role="combobox"]'))
    )
    type_dropdown.click()

    option_locator = (By.CSS_SELECTOR, f'li[role="option"][data-value="{LEAD_TYPE}"]')
    type_option = wait.until(EC.visibility_of_element_located(option_locator))
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});", type_option
    )

    try:
        wait.until(EC.element_to_be_clickable(option_locator)).click()
    except ElementClickInterceptedException:
        # Fall back to keyboard selection
        type_dropdown = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, '[role="combobox"]'))
        )
        type_dropdown.click()
        type_dropdown.send_keys(LEAD_TYPE)
        type_dropdown.send_keys(Keys.ENTER)

    # Verify the selected value
    wait.until(
        lambda d: (
            LEAD_TYPE
            in [
                e.get_attribute("data-value")
                for e in d.find_elements(
                    By.CSS_SELECTOR, '[role="option"][aria-selected="true"]'
                )
            ]
            or LEAD_TYPE
            in [
                e.get_attribute("value")
                for e in d.find_elements(By.CSS_SELECTOR, '[role="combobox"]')
            ]
            or any(
                LEAD_TYPE in (e.text or "")
                for e in d.find_elements(By.CSS_SELECTOR, '[role="combobox"]')
            )
        )
    )


def fill_field(name_attr, value):
    field = wait.until(EC.visibility_of_element_located((By.NAME, name_attr)))
    field.send_keys(value)
    # Some inputs reformat what is typed (masks, spaces, country codes),
    # so only confirm the field is no longer empty.
    assert field.get_attribute("value"), f"'{name_attr}' is still empty after typing"


def check_submit():
    wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[type="submit"]'))
    ).click()


def check_success_message():
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='New lead added!']")
        )
    )
    # Wait for the popup to close so it does not block the next click
    wait.until(
        EC.invisibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='New lead added!']")
        )
    )
    wait.until(
        EC.invisibility_of_element_located((By.CSS_SELECTOR, ".MuiBackdrop-root"))
    )


def check_leads_page():
    wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//li[contains(@class,'ps-menuitem-root')]"
                "[.//*[normalize-space()='Leads']]",
            )
        )
    ).click()


def check_lead_record():
    created_lead = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, f"//*[normalize-space()='{LEAD_NAME}']")
        )
    )
    assert created_lead.is_displayed(), "Lead is not visible on the Leads page"


# ==========================================
# RUN THE TEST (stops at the first failure)
# ==========================================

steps = [
    ("Login", check_login),
    ("Add New Lead Page", check_add_lead_page),
    ("Lead Name", check_lead_name),
    ("Lead Type", check_lead_type),
    ("Phone Number", lambda: fill_field("phonenumber", PHONE)),
    ("Street Address", lambda: fill_field("streetaddress", STREET)),
    ("City", lambda: fill_field("city", CITY)),
    ("Postcode", lambda: fill_field("postcode", POSTCODE)),
    ("Lead Email", lambda: fill_field("emailaddress", LEAD_EMAIL)),
    ("Submit Form", check_submit),
    ("Success Message", check_success_message),
    ("Leads Page", check_leads_page),
    ("Lead Record Verified", check_lead_record),
]

try:
    print("SCENARIO 1: ADD A NEW LEAD")
    print("-----------------------------------")
    for step_name, step_action in steps:
        if not run_check(step_name, step_action):
            print("Current URL:", driver.current_url)
            break
finally:
    print_receipt(started_at)
    input("\nPress Enter to close the browser...")
    driver.quit()
