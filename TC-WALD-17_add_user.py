from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException
from datetime import datetime
import csv
import time

# ==========================================
# SCENARIO 2: ADD A USER (TC-WALD-17)
# ==========================================

EMAIL = "bsit3c@gmail.com"
PASSWORD = "ABCabc123!"
WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

FULLNAME = "Gwyneth Flores"
EMAIL_USER = "gwynethmallari801@gmail.com"
PASSWORD_USER = "Password123!"
ROLE_USER = "Telemarketer"

TYPING_DELAY = 0.2  # seconds per character in the search box

UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"

results = []
run_start = time.perf_counter()

driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 60)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def elapsed():
    return f"{time.perf_counter() - run_start:.1f}s"


def type_slowly(element, text, delay=TYPING_DELAY):
    for char in text:
        element.send_keys(char)
        time.sleep(delay)


def text_has(word):
    """XPath that matches only the element holding the message text (not the whole page)."""
    return f"//*[contains(translate(text(), '{UPPER}', '{LOWER}'), '{word}')]"


def run_step(step_name, field_label, description, action):
    print(f"\n[{elapsed()}] === {step_name} ===")
    print(description)
    try:
        ok, actual = action()
        status = "PASS" if ok else "FAIL"
    except Exception as exc:
        status, actual = "FAIL", f"{type(exc).__name__}: {exc}"

    receipt = f"{'Passed' if status == 'PASS' else 'Failed'}: {field_label}"
    results.append(
        {
            "Test Scenario": "Scenario 2 - Add User",
            "Step": step_name,
            "Receipt": receipt,
            "Description": description,
            "Actual Result": actual,
            "Status": status,
        }
    )
    print("Receipt:", receipt)
    print("Status:", status)
    return status == "PASS"


# ==========================================
# STEP ACTIONS
# ==========================================

def fill_fullname():
    field = wait.until(EC.visibility_of_element_located(
        (By.XPATH, "//input[@placeholder='Full Name' or @name='fullName']")))
    field.send_keys(FULLNAME)
    return field.get_attribute("value") == FULLNAME, "Full Name entered."


def fill_email():
    field = wait.until(EC.visibility_of_element_located(
        (By.XPATH, "(//input[@type='email'])[last()]")))
    field.send_keys(EMAIL_USER)
    return field.get_attribute("value") == EMAIL_USER, "Email entered."


def fill_password():
    field = wait.until(EC.visibility_of_element_located(
        (By.XPATH, "(//input[@type='password'])[last()]")))
    field.send_keys(PASSWORD_USER)
    return field.get_attribute("value") == PASSWORD_USER, "Password entered."


def select_role():
    dropdown = wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, "div[role='combobox']")))
    dropdown.click()
    wait.until(EC.element_to_be_clickable(
        (By.XPATH, f"//li[normalize-space()='{ROLE_USER}']"))).click()
    time.sleep(0.5)
    shown = dropdown.text.strip()
    return ROLE_USER.lower() in shown.lower(), f"Role selected: {shown}"


def add_user_and_verify():
    # Submit
    wait.until(EC.element_to_be_clickable(
        (By.XPATH, "//button[@type='submit' and normalize-space()='Add New User']"))).click()

    # Success popup (specific message only)
    popup = WebDriverWait(driver, 30).until(
        EC.visibility_of_element_located((By.XPATH, text_has("successfully"))))
    popup_text = popup.text.strip()
    print("Popup:", popup_text)

    # Close popup
    try:
        WebDriverWait(driver, 3).until(EC.element_to_be_clickable(
            (By.XPATH, "//button[normalize-space()='OK' or normalize-space()='Close']"))).click()
    except TimeoutException:
        driver.find_element(By.TAG_NAME, "body").click()

    # Open Users page
    users_xpath = "//span[contains(@class,'ps-menu-label') and normalize-space()='Users']"
    users_label = wait.until(EC.presence_of_element_located((By.XPATH, users_xpath)))
    try:
        wait.until(EC.element_to_be_clickable((By.XPATH, users_xpath))).click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", users_label)

    # Search (visible typing)
    search_box = wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, "input[placeholder='Search'][type='text']")))
    search_box.click()
    search_box.clear()
    time.sleep(1)
    type_slowly(search_box, FULLNAME)
    time.sleep(2)

    # Verify the user is listed
    try:
        WebDriverWait(driver, 20).until(EC.visibility_of_element_located(
            (By.XPATH, f"//*[normalize-space()='{FULLNAME}' or normalize-space()='{EMAIL_USER}']")))
        return True, f"{popup_text} User found in Users list."
    except TimeoutException:
        return False, f"{popup_text} But user NOT found in Users list."


# ==========================================
# MAIN TEST EXECUTION
# ==========================================

try:
    print(f"[{elapsed()}] === SCENARIO 2: ADD A NEW USER ===")

    driver.get(WEBSITE)
    wait.until(EC.visibility_of_element_located(
        (By.CSS_SELECTOR, 'input[type="email"]'))).send_keys(EMAIL)
    wait.until(EC.visibility_of_element_located(
        (By.CSS_SELECTOR, 'input[type="password"]'))).send_keys(PASSWORD)
    wait.until(EC.element_to_be_clickable(
        (By.XPATH, "//button[normalize-space()='Log In']"))).click()
    wait.until(EC.visibility_of_element_located(
        (By.XPATH, "//*[normalize-space()='DASHBOARD']")))
    print(f"[{elapsed()}] Login successful.")

    wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, "a[href='/AdminSignup']"))).click()
    print(f"[{elapsed()}] Add New User page opened.")

    if run_step("1. Full Name", "Full Name", "Enter the new user's full name.", fill_fullname) \
       and run_step("2. Email", "Email", "Enter the new user's email.", fill_email) \
       and run_step("3. Password", "Password", "Enter the new user's password.", fill_password) \
       and run_step("4. Role", "Role", f"Select the role '{ROLE_USER}'.", select_role):
        run_step(
            "5. Add New User",
            "Add New User",
            "Submit the form, confirm the success popup, then search the Users list.",
            add_user_and_verify,
        )

    # ==========================================
    # TEST RECEIPTS & CSV EXPORT
    # ==========================================
    print("\n==========================================")
    print("TEST RECEIPTS")
    print("==========================================")
    for item in results:
        print(item["Receipt"])

    filename = "TC_WALD_17_Report_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
    with open(filename, "w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=[
            "Test Scenario", "Step", "Receipt", "Description", "Actual Result", "Status"])
        writer.writeheader()
        writer.writerows(results)

    passed = sum(1 for r in results if r["Status"] == "PASS")
    failed = sum(1 for r in results if r["Status"] == "FAIL")

    print("\n==========================================")
    print(f"COMPLETED IN {elapsed()}")
    print("==========================================")
    print("Total Checks:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Not Verified: 0")
    print("CSV Report:", filename)
    print("==========================================")

except Exception as error:
    print(f"\n[{elapsed()}] SCENARIO 2: TEST FAILED - {type(error).__name__}: {error}")
    try:
        driver.save_screenshot("scenario2_error.png")
    except Exception:
        pass

finally:
    time.sleep(3)  # short pause so you can see the final screen
    try:
        driver.quit()
    except Exception:
        pass
    print("Browser closed.")