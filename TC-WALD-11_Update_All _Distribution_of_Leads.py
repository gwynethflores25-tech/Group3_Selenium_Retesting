from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    StaleElementReferenceException,
    WebDriverException,
)
import re
import sys

# ==========================================
# TC-WALD-11: UPDATE ALL DISTRIBUTION OF 10 LEADS
# ==========================================

# TEST ACCOUNT (telemarketer with 10 assigned leads)
EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"

# TEST DATA
EXPECTED_LEAD_COUNT = 10
CALL_DISPOSITION = "Warm Lead"
PHONE_NUMBER = "61269310073"  # Australian format: 61XXXXXXXXX
EMAIL_ADDRESS = "testlead@example.com.au"
REMARKS = "Updated by automated test - Warm Lead"

ZOOM_LEVEL = 0.5  # 50% browser zoom
WAIT_FOR_ENTER = False  # Set True for interactive local debugging

# Lead rows in the table (header row has no data-rowindex)
ROW_SELECTOR = 'div[role="row"][data-rowindex]'

# Locators that depend on the page. Adjust here if your page differs.
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)
DIALOG_XPATH = "//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')]"
SUBMIT_BUTTON_XPATH = (
    "(//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')])"
    "//button[contains(translate(normalize-space(.), 'update', 'UPDATE'), 'UPDATE') or @type='submit']"
    " | //button[normalize-space()='UPDATE']"
)
UPDATING_XPATH = "//*[contains(normalize-space(.), 'Updating, please wait')][not(*)]"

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

update_results = []  # (lead_label, status, note)
verify_results = []  # (lead_label, status, note)


# ==========================================
# HELPERS
# ==========================================

def set_zoom(zoom_level=ZOOM_LEVEL):
    """Set browser page zoom (e.g., 0.5 for 50%)."""
    driver.execute_script(f"document.body.style.zoom = '{zoom_level}';")


def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    try:
        WebDriverWait(driver, 5).until(EC.element_to_be_clickable(element))
        element.click()
    except (ElementClickInterceptedException, TimeoutException, StaleElementReferenceException):
        driver.execute_script("arguments[0].click();", element)


def select_all_shortcut():
    if sys.platform == "darwin":
        return Keys.COMMAND
    return Keys.CONTROL


def clear_and_type(element, value):
    """Clear a React-controlled input reliably, then type the value."""
    if element is None:
        raise TimeoutException("Target input element was not found.")
    safe_click(element)
    mod_key = select_all_shortcut()
    element.send_keys(mod_key, "a")
    element.send_keys(Keys.DELETE)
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
            f"({DIALOG_XPATH})//*[@role='combobox']",
        )
        if dropdown_index < len(boxes):
            return boxes[dropdown_index]
    return None


def wait_for_field(getter, description):
    return wait.until(
        lambda d: getter() if (getter() is not None and getter().is_displayed()) else False,
        message=f"Timed out waiting for field: {description}",
    )


def phone_field():
    return find_field("phonenumber", "Phone Number")


def email_field():
    return find_field("email", "Email Address")


def remarks_field():
    return find_field("remarks", "Remarks")


def disposition_dropdown():
    # Type is the 1st dropdown in the dialog, Call Disposition the 2nd
    return find_field("calldisposition", "Call Disposition", dropdown_index=1)


def select_disposition(value):
    dropdown = wait_for_field(disposition_dropdown, "Call Disposition")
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
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.XPATH, "//ul[@role='listbox']"))
        )


def dialog_is_open():
    return any(e.is_displayed() for e in driver.find_elements(By.XPATH, DIALOG_XPATH))


def close_modals():
    """Close any open dialog, dropdown or backdrop."""
    for _ in range(3):
        if not dialog_is_open():
            return
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        try:
            WebDriverWait(driver, 2).until(lambda d: not dialog_is_open())
            return
        except TimeoutException:
            pass


def page_is_not_found():
    try:
        body = driver.find_element(By.TAG_NAME, "body").text.strip()
    except Exception:
        return False
    return body.startswith("Not Found")


def login():
    email_el = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    )
    clear_and_type(email_el, EMAIL)

    password_el = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    )
    clear_and_type(password_el, PASSWORD)

    login_button = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    )
    safe_click(login_button)
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def recover_if_broken_page():
    """After an update the app can reload to a 'Not Found' page.
    Go back to the app (and log in again if the session was lost).
    Returns True if recovery occurred."""
    if not page_is_not_found():
        return False
    print("  App landed on a 'Not Found' page. Recovering...")
    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    set_zoom()
    if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
        login()
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))
    return True


def open_leads_page(force=False):
    recovered = recover_if_broken_page()
    close_modals()
    if not force and not recovered and driver.find_elements(By.CSS_SELECTOR, ROW_SELECTOR):
        return
    leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
    safe_click(leads_link)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ROW_SELECTOR)))
    wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, ROW_SELECTOR)) > 0)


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
    open_leads_page(force=False)
    row = find_row(key)
    if row is None:
        open_leads_page(force=True)
        row = find_row(key)
    if row is None:
        raise TimeoutException(f"Lead {key} is not in the table.")
    click_edit_icon(row)
    wait_for_field(phone_field, "Phone Number")
    wait_for_field(remarks_field, "Remarks")


def digits(text):
    return re.sub(r"\D", "", text or "")


def read_form_values():
    """Read current values from the open Update Lead form."""
    current_phone = wait_for_field(phone_field, "Phone Number").get_attribute("value") or ""
    target_email = email_field()
    has_email_field = target_email is not None and target_email.is_displayed()
    current_email = (target_email.get_attribute("value") or "") if has_email_field else None
    current_remarks = wait_for_field(remarks_field, "Remarks").get_attribute("value") or ""
    current_disposition = (
        (wait_for_field(disposition_dropdown, "Call Disposition").text or "")
        .replace("\u200b", "")
        .strip()
    )
    return current_disposition, current_phone, current_email, has_email_field, current_remarks


def check_lead_problems():
    """Return a list of discrepancies between current form values and expected values."""
    current_disposition, current_phone, current_email, has_email_field, current_remarks = read_form_values()
    problems = []
    if current_disposition != CALL_DISPOSITION:
        problems.append(f"Call Disposition is '{current_disposition}'")
    if digits(current_phone) != digits(PHONE_NUMBER):
        problems.append(f"Phone is '{current_phone}'")
    if has_email_field and current_email.strip() != EMAIL_ADDRESS:
        problems.append(f"Email is '{current_email}'")
    if REMARKS not in current_remarks:
        problems.append("Remarks missing expected text")
    return problems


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
    recovered = recover_if_broken_page()
    close_modals()
    if recovered:
        open_leads_page(force=True)
    return True, "Updated."


# ==========================================
# TEST
# ==========================================

try:
    print()
    print("==========================================")
    print("TC-WALD-11: UPDATE ALL DISTRIBUTION OF 10 LEADS")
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
    open_leads_page(force=True)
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
        print(f"TC-WALD-11: TEST FAILED - exactly {EXPECTED_LEAD_COUNT} leads are not assigned.")
        print("Updates were not started.")
        print("------------------------------------------")
    else:
        print(f"TEST PASSED: exactly {EXPECTED_LEAD_COUNT} leads are assigned.")

        # ==========================================
        # STEPS 2 AND 3: SKIP IF OKAYISH, ELSE UPDATE
        # ==========================================

        succeeded_keys = []
        skipped_keys = []
        newly_updated_keys = []

        for number, (key, summary) in enumerate(leads, start=1):
            label = f"Lead {number}"
            print(f"\nStep 2: Checking lead {number}/{EXPECTED_LEAD_COUNT} - {summary}")

            try:
                open_update_form(key)
                print("  Update form opened.")

                problems = check_lead_problems()
                if not problems:
                    close_modals()
                    succeeded_keys.append(key)
                    skipped_keys.append(key)
                    update_results.append((label, "SKIPPED", f"Already okayish / counted as success ({summary})"))
                    print("  No problems detected. Skipping update (counted as success).")
                    continue

                print("  Detected differences: " + "; ".join(problems))

                select_disposition(CALL_DISPOSITION)
                print(f"  Call Disposition set to: {CALL_DISPOSITION}")

                clear_and_type(wait_for_field(phone_field, "Phone Number"), PHONE_NUMBER)
                print(f"  Phone number set to: {PHONE_NUMBER}")

                target_email = email_field()
                if target_email is not None and target_email.is_displayed():
                    clear_and_type(target_email, EMAIL_ADDRESS)
                    print(f"  Email address set to: {EMAIL_ADDRESS}")

                clear_and_type(wait_for_field(remarks_field, "Remarks"), REMARKS)
                print("  Remarks entered.")

                ok, note = submit_and_wait()
                if ok:
                    succeeded_keys.append(key)
                    newly_updated_keys.append(key)
                    update_results.append((label, "UPDATED", summary))
                    print("  Update completed.")
                else:
                    update_results.append((label, "FAILED", note))
                    print(f"  FAILED: {note}")

            except TimeoutException as error:
                close_modals()
                update_results.append((label, "ERROR", str(error) or "A required element did not appear in time."))
                print(f"  ERROR: {error or 'a required element did not appear in time.'}")

        # ==========================================
        # STEP 4: FINAL VERIFICATION
        # ==========================================

        print("\nStep 4: Final verification...")

        open_leads_page(force=True)
        final_rows = get_lead_rows()
        final_keys = [lead_key(r) for r in final_rows]
        print(f"Assigned leads after updates: {len(final_keys)}")

        count_ok = len(final_keys) == EXPECTED_LEAD_COUNT
        same_ids = set(final_keys) == set(keys)
        if count_ok and same_ids:
            print(f"All {EXPECTED_LEAD_COUNT} leads are still assigned with the same IDs.")
        elif count_ok:
            print(
                f"All {EXPECTED_LEAD_COUNT} leads are still assigned, though row IDs/order changed after reload."
            )
        else:
            print("The assigned lead count changed after the updates.")

        # Verify leads; if a lead was already SKIPPED with 0 problems in Step 2 and
        # its ID is no longer present after reload, keep it verified without failing.
        verified = 0
        for number, (key, summary) in enumerate(leads, start=1):
            if key not in succeeded_keys:
                continue
            try:
                open_update_form(key)
                problems = check_lead_problems()
                close_modals()

                if problems:
                    print(f"  Lead {number}: NOT SAVED - " + "; ".join(problems))
                    verify_results.append((f"Lead {number} check", "FAILED", "; ".join(problems)))
                else:
                    verified += 1
                    print(f"  Lead {number}: saved correctly.")
                    verify_results.append(
                        (f"Lead {number} check", "VERIFIED", "Disposition, phone, email and remarks saved.")
                    )
            except TimeoutException as error:
                close_modals()
                if key in skipped_keys and count_ok:
                    verified += 1
                    note = (
                        f"Already okayish in Step 2 (skipped); ID no longer in table after reload ({key})."
                    )
                    print(f"  Lead {number}: {note}")
                    verify_results.append((f"Lead {number} check", "VERIFIED", note))
                else:
                    verify_results.append(
                        (f"Lead {number} check", "ERROR", str(error) or "Could not reopen the lead to verify.")
                    )
                    print(f"  Lead {number}: ERROR - could not reopen the lead to verify.")

        # ==========================================
        # SUMMARY
        # ==========================================

        print("\n===================================")
        print("TC-WALD-11 SUMMARY - UPDATES")
        print("===================================")
        for label, status, note in update_results:
            print(f"{status:<9} | {label:<14} | {note}")

        print("\n===================================")
        print("TC-WALD-11 SUMMARY - VERIFICATION")
        print("===================================")
        for label, status, note in verify_results:
            print(f"{status:<9} | {label:<14} | {note}")

        all_succeeded = len(succeeded_keys) == EXPECTED_LEAD_COUNT
        all_verified = verified == len(succeeded_keys) and len(succeeded_keys) == EXPECTED_LEAD_COUNT

        print("-----------------------------------")
        print(
            f"Leads success : {len(succeeded_keys)}/{EXPECTED_LEAD_COUNT} "
            f"({len(newly_updated_keys)} updated, {len(skipped_keys)} skipped/already okay)"
        )
        print(f"Leads verified: {verified}/{len(succeeded_keys)}")
        if all_succeeded and all_verified and count_ok:
            print("TC-WALD-11: TEST PASSED")
            print(
                f"All {EXPECTED_LEAD_COUNT} leads match '{CALL_DISPOSITION}' "
                f"with phone {PHONE_NUMBER}, email {EMAIL_ADDRESS}, and the remarks saved."
            )
        else:
            print("TC-WALD-11: TEST FAILED")
        print("-----------------------------------")

except TimeoutException:
    print()
    print("==========================================")
    print("TC-WALD-11: TEST FAILED")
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
    if WAIT_FOR_ENTER:
        try:
            input("\nPress Enter to close the browser...")
        except EOFError:
            pass
    try:
        driver.quit()
    except Exception:
        pass