from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
)
import time

# ==========================================
# TC-WALD-08: VERIFY 10 ASSIGNED LEADS
# Module: Telemarketer Module - Update All Distribution of 10 Leads
# Goal: Confirm that 10 leads are correctly assigned, distributed, and visible
#       on the telemarketer's dashboard without duplicates, overlaps, or missing entries.
# ==========================================

# TEST ACCOUNT CREDENTIALS (Designated Telemarketer Account)
EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"
EXPECTED_LEAD_COUNT = 10
ZOOM_LEVEL = 0.5  # 50% browser zoom

# Locators (aligned with TC-WALD-08 and the lesson guide)
ROW_SELECTOR = 'div[role="row"][data-rowindex]'
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)

# ==========================================
# CONFIGURE CHROME
# ==========================================
options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-extensions")
options.add_argument("--no-first-run")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)

results = []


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


try:
    print()
    print("==========================================")
    print("TC-WALD-08: VERIFY 10 ASSIGNED LEADS")
    print("==========================================")

    # ==========================================
    # STEP 1: LOG IN USING DESIGNATED TELEMARKETER ACCOUNT
    # ==========================================
    print("\nStep 1: Opening application and logging in...")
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

    # Confirm redirect to Telemarketer dashboard
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )
    set_zoom()
    results.append(("Step 1: Login", "PASSED", "Redirected to Telemarketer dashboard."))
    print("TEST PASSED: Redirected to Telemarketer dashboard.")

    # ==========================================
    # STEP 2: GO TO THE ASSIGNED LEADS SECTION
    # ==========================================
    print("\nStep 2: Navigating to Assigned Leads section...")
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
    results.append(("Step 2: Assigned Leads", "PASSED", "Assigned Leads table is displayed."))
    print("TEST PASSED: Assigned Leads table is displayed.")

    # ==========================================
    # STEP 3: VIEW AND CHECK DISTRIBUTED LEADS RECORD
    # (DETAILS, UNIQUENESS, AND BATCH COUNT)
    # ==========================================
    print("\nStep 3: Checking lead details, uniqueness, and batch count...")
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
        detail_msg = " ".join(problems)
        results.append(("Step 3: Batch Check", "FAILED", detail_msg))
        raise Exception(detail_msg)

    results.append(
        (
            "Step 3: Batch Check",
            "PASSED",
            f"Precisely {actual_count} unique, properly formatted leads displayed.",
        )
    )

    print("\n===================================")
    print("TC-WALD-08 SUMMARY")
    print("===================================")
    for step_name, status, note in results:
        print(f"{status:<8} | {step_name:<22} | {note}")
    print("-----------------------------------")
    print("TC-WALD-08: TEST PASSED")
    print("===================================")

except TimeoutException:
    print("\n==========================================")
    print("TC-WALD-08: TEST FAILED")
    print("A required element or table row did not appear in time.")
    print("Current URL:", driver.current_url)
    print("==========================================")

except WebDriverException as error:
    if "invalid session id" in str(error).lower() or "disconnected" in str(error).lower():
        print("-----------------------------------")
        print("The Chrome window was closed or crashed during the test.")
        print("Do not close the browser while the script is running.")
        print("-----------------------------------")
    else:
        print("An unexpected error occurred:")
        print(error)

except Exception as error:
    print("\n===================================")
    print("TC-WALD-08 SUMMARY")
    print("===================================")
    for step_name, status, note in results:
        print(f"{status:<8} | {step_name:<22} | {note}")
    print("-----------------------------------")
    print("TC-WALD-08: TEST FAILED")
    print("Reason:", error)
    print("===================================")

finally:
    input("\nPress Enter to close the browser...")
    try:
        driver.quit()
    except Exception:
        pass