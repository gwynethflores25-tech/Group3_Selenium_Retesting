from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
)
import re
import time

# ==========================================
# TC-WALD-08: UPDATE CALL DISPOSITION FOR 10 LEADS
# Module: Telemarketer Module
# Goal: A telemarketer with exactly 10 assigned leads updates the Call
#       Disposition, Phone Number and Remarks of every lead, and all 10
#       updates are saved without skipping or repeating a lead.
# ==========================================

# TEST ACCOUNT (telemarketer with 10 assigned leads)
EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"

# TEST DATA
EXPECTED_LEAD_COUNT = 10
CALL_DISPOSITION = "Warm Lead"
PHONE_NUMBER = "61269310073"  # Australian format: 61XXXXXXXXX
REMARKS = "Updated by automated test - Warm Lead"

ZOOM_LEVEL = 0.5  # 50% browser zoom

# Lead rows in the table (header row has no data-rowindex)
ROW_SELECTOR = 'div[role="row"][data-rowindex]'

# Locators that depend on the page. Adjust here if your page differs.
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)
SUBMIT_BUTTON_XPATH = (
    "//div[@role='dialog']//button[contains(normalize-space(),'UPDATE')] | "
    "//button[normalize-space()='UPDATE'] | //button[@type='submit']"
)
UPDATING_XPATH = "//*[contains(normalize-space(.), 'Updating, please wait')][not(*)]"
DIALOG_XPATH = "//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')]"

# ==========================================
# STEP 1: CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-extensions")
options.add_argument("--no-first-run")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)

results = []  # (lead_label, status, note)


# ==========================================
# HELPERS
# ==========================================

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


def clear_and_type(element, value):
    """Clear a React-controlled input reliably, then type the value."""
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)


def find_field(name, label_text, dropdown_index=None):
    """Find a form control by name attribute, then by visible label, then (for
    dropdowns) by position inside the open dialog. Returns None if not found."""
    is_dropdown = dropdown_index is not None

    if is_dropdown:
        found = driver.find_elements(
            By.XPATH, f"//input[@name='{name}']/preceding-sibling::*[@role='combobox']"
        )
    else:
        found = driver.find_elements(By.NAME, name)
    if found:
        return found[0]

    for label in driver.find_elements(
        By.XPATH, f"//label[starts-with(normalize-space(), '{label_text}')]"
    ):
        if is_dropdown:
            label_id = label.get_attribute("id")
            if label_id:
                boxes = driver.find_elements(
                    By.XPATH,
                    f"//*[@role='combobox'][contains(@aria-labelledby, '{label_id}')]",
                )
                if boxes:
                    return boxes[0]
        else:
            target_id = label.get_attribute("for")
            if target_id:
                inputs = driver.find_elements(By.XPATH, f"//*[@id='{target_id}']")
                if inputs:
                    return inputs[0]

    if is_dropdown:
        boxes = driver.find_elements(
            By.XPATH,
            "(//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')])"
            "//*[@role='combobox']",
        )
        if dropdown_index < len(boxes):
            return boxes[dropdown_index]
    return None


def phone_field():
    return find_field("phonenumber", "Phone Number")


def remarks_field():
    return find_field("remarks", "Remarks")


def disposition_dropdown():
    # Type is the 1st dropdown in the dialog, Call Disposition the 2nd
    return find_field("calldisposition", "Call Disposition", dropdown_index=1)


def select_disposition(value):
    dropdown = wait.until(lambda d: disposition_dropdown())
    current = (dropdown.text or "").replace("\u200b", "").strip()
    if current == value:
        return
    safe_click(dropdown)
    wait.until(EC.visibility_of_element_located((By.XPATH, "//ul[@role='listbox']")))
    option = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, f"//ul[@role='listbox']//li[normalize-space()='{value}']")
        )
    )
    driver.execute_script("arguments[0].click();", option)
    try:
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.XPATH, "//ul[@role='listbox']"))
        )
    except TimeoutException:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.5)


def dialog_is_open():
    return any(e.is_displayed() for e in driver.find_elements(By.XPATH, DIALOG_XPATH))


def close_modals():
    """Close any open dialog, dropdown or backdrop."""
    for _ in range(3):
        if not dialog_is_open():
            return
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(1)


def page_is_not_found():
    try:
        body = driver.find_element(By.TAG_NAME, "body").text.strip()
    except Exception:
        return False
    return body.startswith("Not Found")


def login():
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
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def recover_if_broken_page():
    """After an update the app can reload to a 'Not Found' page.
    Go back to the app (and log in again if the session was lost)."""
    if page_is_not_found():
        print("  App landed on a 'Not Found' page. Recovering...")
        driver.get(URL)
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        set_zoom()
        time.sleep(2)
        if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
            login()
        wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def open_leads_page():
    recover_if_broken_page()
    close_modals()
    leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
    safe_click(leads_link)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ROW_SELECTOR)))
    time.sleep(2)  # let all rows finish rendering


def get_lead_rows():
    return driver.find_elements(By.CSS_SELECTOR, ROW_SELECTOR)


def lead_key(row):
    """Stable identifier of a row: its data-id, else its row index."""
    return row.get_attribute("data-id") or f"rowindex-{row.get_attribute('data-rowindex')}"


def lead_summary(row):
    parts = [p.strip() for p in row.text.split("\n") if p.strip()]
    return " | ".join(parts[:3])


def find_row(key):
    if key.startswith("rowindex-"):
        css = f'div[role="row"][data-rowindex="{key.split("-", 1)[1]}"]'
    else:
        css = f'div[role="row"][data-rowindex][data-id="{key}"]'
    rows = driver.find_elements(By.CSS_SELECTOR, css)
    return rows[0] if rows else None


def click_edit_icon(row):
    """Click the Edit (pencil) icon of one lead row."""
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", row)
    locators = [
        ".//*[@data-testid='EditIcon']/ancestor::*[self::button or self::a or @role='button'][1]",
        ".//*[self::button or self::a][contains(translate(@aria-label,'EDIT','edit'),'edit')]",
        "(.//button[.//*[local-name()='svg']])[last()]",
    ]
    for xpath in locators:
        icons = row.find_elements(By.XPATH, xpath)
        if icons:
            safe_click(icons[0])
            return
    raise TimeoutException("Edit icon not found in the lead row.")


def open_update_form(key):
    """Open the Update Lead form of one lead."""
    open_leads_page()
    row = find_row(key)
    if row is None:
        raise TimeoutException(f"Lead {key} is not in the table.")
    click_edit_icon(row)
    wait.until(lambda d: phone_field() is not None and phone_field().is_displayed())
    time.sleep(1)  # let the dialog's opening animation finish


def submit_and_wait():
    """Click UPDATE and wait for the update to complete.
    Returns (ok, note)."""
    submit_button = wait.until(EC.element_to_be_clickable((By.XPATH, SUBMIT_BUTTON_XPATH)))
    safe_click(submit_button)

    # Wait for the app to accept the update (or for the form to block it)
    try:
        WebDriverWait(driver, 10).until(
            lambda d: d.find_elements(By.XPATH, UPDATING_XPATH)
            or page_is_not_found()
            or not dialog_is_open()
        )
    except TimeoutException:
        invalid = driver.find_elements(By.CSS_SELECTOR, "input:invalid, textarea:invalid")
        close_modals()
        if invalid:
            return False, "Form validation blocked the update (a required field is empty or invalid)."
        return False, "The app did not respond to the UPDATE click."

    # Wait for the 'Updating, please wait...' overlay to finish
    WebDriverWait(driver, 60).until(
        EC.invisibility_of_element_located((By.XPATH, UPDATING_XPATH))
    )
    time.sleep(1)
    recover_if_broken_page()
    close_modals()
    return True, "Updated."


def digits(text):
    return re.sub(r"\D", "", text or "")


# ==========================================
# TEST
# ==========================================

try:
    print()
    print("==========================================")
    print("TC-WALD-08: UPDATE CALL DISPOSITION FOR 10 LEADS")
    print("==========================================")

    # ==========================================
    # LOG IN AND OPEN THE LEADS PAGE
    # ==========================================

    print("\nLogging in...")
    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    set_zoom()
    login()
    print("Login successful.")

    print("\nOpening Leads page...")
    open_leads_page()
    print("Leads page opened.")

    # ==========================================
    # STEP 1: VERIFY ASSIGNED LEADS
    # ==========================================

    print("\nStep 1: Verifying assigned leads...")

    rows = get_lead_rows()
    leads = [(lead_key(r), lead_summary(r)) for r in rows]
    keys = [k for k, _ in leads]

    print(f"Expected assigned leads : {EXPECTED_LEAD_COUNT}")
    print(f"Assigned leads found    : {len(leads)}")

    precondition_ok = len(leads) == EXPECTED_LEAD_COUNT and len(set(keys)) == len(keys)

    if not precondition_ok:
        if len(set(keys)) != len(keys):
            print("Duplicate lead rows were found.")
        print("------------------------------------------")
        print(f"TC-WALD-08: TEST FAILED - exactly {EXPECTED_LEAD_COUNT} leads are not assigned.")
        print("Updates were not started.")
        print("------------------------------------------")
    else:
        print(f"TEST PASSED: exactly {EXPECTED_LEAD_COUNT} leads are assigned.")

        # ==========================================
        # STEPS 2 AND 3: UPDATE EACH LEAD ONCE
        # ==========================================

        updated_keys = []

        for number, (key, summary) in enumerate(leads, start=1):
            label = f"Lead {number}"
            print(f"\nStep 2: Updating lead {number}/{EXPECTED_LEAD_COUNT} - {summary}")

            if key in updated_keys:
                results.append((label, "SKIPPED", "Lead was already updated."))
                print("  Skipped: this lead was already updated.")
                continue

            try:
                open_update_form(key)
                print("  Update form opened.")

                select_disposition(CALL_DISPOSITION)
                print(f"  Call Disposition set to: {CALL_DISPOSITION}")

                clear_and_type(phone_field(), PHONE_NUMBER)
                print(f"  Phone number set to: {PHONE_NUMBER}")

                clear_and_type(remarks_field(), REMARKS)
                print("  Remarks entered.")

                ok, note = submit_and_wait()
                if ok:
                    updated_keys.append(key)
                    results.append((label, "UPDATED", summary))
                    print("  Update completed.")
                else:
                    results.append((label, "FAILED", note))
                    print(f"  FAILED: {note}")

            except TimeoutException as error:
                close_modals()
                results.append((label, "ERROR", str(error) or "A required element did not appear in time."))
                print("  ERROR: a required element did not appear in time.")

        # ==========================================
        # STEP 4: FINAL VERIFICATION
        # ==========================================

        print("\nStep 4: Final verification...")

        open_leads_page()
        final_keys = [lead_key(r) for r in get_lead_rows()]
        print(f"Assigned leads after updates: {len(final_keys)}")

        count_ok = len(final_keys) == EXPECTED_LEAD_COUNT and set(final_keys) == set(keys)
        if count_ok:
            print(f"All {EXPECTED_LEAD_COUNT} leads are still assigned.")
        else:
            print("The assigned leads changed after the updates.")

        # Re-open each updated lead and read the saved values
        verified = 0
        for number, (key, summary) in enumerate(leads, start=1):
            if key not in updated_keys:
                continue
            try:
                open_update_form(key)
                saved_phone = phone_field().get_attribute("value")
                saved_remarks = remarks_field().get_attribute("value")
                saved_disposition = (disposition_dropdown().text or "").replace("\u200b", "").strip()
                close_modals()

                problems = []
                if saved_disposition != CALL_DISPOSITION:
                    problems.append(f"Call Disposition is '{saved_disposition}'")
                if digits(saved_phone) != digits(PHONE_NUMBER):
                    problems.append(f"Phone is '{saved_phone}'")
                if REMARKS not in (saved_remarks or ""):
                    problems.append("Remarks were not saved")

                if problems:
                    print(f"  Lead {number}: NOT SAVED - " + "; ".join(problems))
                    results.append((f"Lead {number} check", "FAILED", "; ".join(problems)))
                else:
                    verified += 1
                    print(f"  Lead {number}: saved correctly.")
                    results.append((f"Lead {number} check", "VERIFIED", "Disposition, phone and remarks saved."))
            except TimeoutException:
                close_modals()
                results.append((f"Lead {number} check", "ERROR", "Could not reopen the lead to verify."))
                print(f"  Lead {number}: ERROR - could not reopen the lead to verify.")

        # ==========================================
        # SUMMARY
        # ==========================================

        print("\n===================================")
        print("TC-WALD-08 SUMMARY")
        print("===================================")
        for label, status, note in results:
            print(f"{status:<9} | {label:<14} | {note}")

        all_updated = len(updated_keys) == EXPECTED_LEAD_COUNT
        all_verified = verified == EXPECTED_LEAD_COUNT

        print("-----------------------------------")
        print(f"Leads updated : {len(updated_keys)}/{EXPECTED_LEAD_COUNT}")
        print(f"Leads verified: {verified}/{EXPECTED_LEAD_COUNT}")
        if all_updated and all_verified and count_ok:
            print("TC-WALD-08: TEST PASSED")
            print(f"All {EXPECTED_LEAD_COUNT} leads were updated to '{CALL_DISPOSITION}' "
                  f"with phone {PHONE_NUMBER} and the remarks saved.")
        else:
            print("TC-WALD-08: TEST FAILED")
        print("-----------------------------------")

except TimeoutException:
    print()
    print("==========================================")
    print("TC-WALD-08: TEST FAILED")
    print("A required element did not appear in time.")
    print("Current URL:", driver.current_url)
    print("Check the last printed step for the failure.")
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
    print("An unexpected error occurred:")
    print("Error type:", type(error).__name__)
    print("Error details:", error)

finally:
    input("\nPress Enter to close the browser...")
    try:
        driver.quit()
    except Exception:
        pass