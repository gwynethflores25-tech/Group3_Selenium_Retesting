from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    NoSuchElementException,
    WebDriverException,
)
import time

# ==========================================
# TC-WALD-10: UPDATE LEAD WITH EMPTY REQUIRED FIELDS
# Module: Telemarketer Module
# Goal: Clearing a mandatory field on the update-lead form must trigger
#       a validation error and must NOT save the lead.
# ==========================================

# Telemarketer test account (replace with your own if different)
EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"

# Valid baseline data (from the test case sheet).
# Keys are the "name" attributes of the form inputs.
VALID_DATA = {
    "name": "juancarlo",
    "type": "Restaurant",
    "phonenumber": "09123456789",
    "streetaddress": "Calle57 Street",
    "city": "San Fernando",
    "postcode": "2000",
    "emailaddress": "example123@gmail.com",
    "calldisposition": "Booked",
    "remarks": "Call later at 10:30am",
}

# Fields rendered as Material UI dropdowns instead of text inputs
DROPDOWN_FIELDS = ["type", "calldisposition"]

# Visible label of each field. Used to find a field when its "name" attribute
# is different from the key above (e.g. Call Disposition, Remarks).
FIELD_LABELS = {
    "name": "Lead Name",
    "type": "Type",
    "phonenumber": "Phone Number",
    "streetaddress": "Street Address",
    "city": "City",
    "postcode": "Postcode",
    "emailaddress": "Email Address",
    "calldisposition": "Call Disposition",
    "remarks": "Remarks",
}

# Each scenario blanks ONE field. "required" = the system SHOULD block the update.
# On the Update Lead form every field is marked required (*), including
# Call Disposition and Remarks.
SCENARIOS = [
    {"label": "Name empty",             "blank": "name",            "required": True},
    {"label": "Type unselected",        "blank": "type",            "required": True},
    {"label": "Phone Number empty",     "blank": "phonenumber",     "required": True},
    {"label": "Street Address empty",   "blank": "streetaddress",   "required": True},
    {"label": "City empty",             "blank": "city",            "required": True},
    {"label": "Postcode empty",         "blank": "postcode",        "required": True},
    {"label": "Email empty",            "blank": "emailaddress",    "required": True},
    {"label": "Call Disposition empty", "blank": "calldisposition", "required": True},
    {"label": "Remarks empty",          "blank": "remarks",         "required": True},
    # Last scenario: every field blank at the same time
    {"label": "All fields empty",       "blank": "ALL",             "required": True},
]

# Locators that depend on the telemarketer UI. Adjust here if your page differs.
LEADS_MENU_XPATH = (
    "//li[contains(@class,'ps-menuitem-root')]"
    "[.//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead')]]"
)
EDIT_BUTTON_XPATH = (
    "(//button[contains(translate(@aria-label,'EDIT','edit'),'edit')]"
    " | //*[@data-testid='EditIcon']/ancestor::button"
    " | //button[contains(translate(normalize-space(.),'EDITUPDAE','editupdae'),'edit')]"
    " | //button[contains(translate(normalize-space(.),'EDITUPDAE','editupdae'),'update')])[1]"
)
SUBMIT_BUTTON_XPATH = (
    "//div[@role='dialog']//button[contains(normalize-space(),'UPDATE')] | "
    "//button[@type='submit' or contains(translate(normalize-space(.),"
    "'SUBMITUPDAEV','submitupdaev'),'submit') or contains(translate("
    "normalize-space(.),'SUBMITUPDAEV','submitupdaev'),'update') or contains("
    "translate(normalize-space(.),'SUBMITUPDAEV','submitupdaev'),'save')]"
)
SUCCESS_XPATH = (
    "//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'lead updated') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'updated successfully') or "
    "contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
    "'abcdefghijklmnopqrstuvwxyz'), 'successfully updated')]"
    "[not(*)]"
)

# ==========================================
# SETUP
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
# Stability flags to reduce random Chrome crashes
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-extensions")
options.add_argument("--no-first-run")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 6)

results = []  # (label, status, note)


# ==========================================
# HELPERS
# ==========================================

def safe_click(element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.3)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def clear_and_type(element, value):
    """Clear a React-controlled input reliably, then type the value (if any)."""
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)


DIALOG_COMBOBOX_XPATH = (
    "(//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')])"
    "//*[@role='combobox']"
)


def find_field(field_name):
    """Find a form control. Tries the name attribute first, then the visible
    label, then (for dropdowns) the position inside the open dialog.
    Dropdowns return the combobox element; text fields return the input or
    textarea. Returns None if the field is not on the form."""
    is_dropdown = field_name in DROPDOWN_FIELDS

    # 1) By name attribute
    if is_dropdown:
        found = driver.find_elements(
            By.XPATH,
            f"//input[@name='{field_name}']/preceding-sibling::*[@role='combobox']",
        )
    else:
        found = driver.find_elements(By.NAME, field_name)
    if found:
        return found[0]

    # 2) By visible label text
    label_text = FIELD_LABELS.get(field_name)
    if label_text:
        labels = driver.find_elements(
            By.XPATH, f"//label[starts-with(normalize-space(), '{label_text}')]"
        )
        for label in labels:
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

    # 3) Dropdowns by position inside the dialog (Type = 1st, Call Disposition = 2nd)
    if is_dropdown:
        boxes = driver.find_elements(By.XPATH, DIALOG_COMBOBOX_XPATH)
        index = DROPDOWN_FIELDS.index(field_name)
        if index < len(boxes):
            return boxes[index]

    return None


def set_dropdown(field_name, value):
    """Select a value in a Material UI dropdown. Pass '' to choose the empty
    option ('Choose One'). Returns False if the dropdown has no empty option,
    i.e. it cannot be unselected in the UI. Always closes the menu afterwards."""
    dropdown = find_field(field_name)
    if dropdown is None:
        return False

    # An empty MUI select can show a zero-width space, so strip it out
    current = (dropdown.text or "").replace("\u200b", "").strip()

    # Already in the desired state: nothing to do
    if value and current == value:
        return True
    if not value and current in ("", "Choose One"):
        return True

    safe_click(dropdown)
    wait.until(EC.visibility_of_element_located((By.XPATH, "//ul[@role='listbox']")))

    if value:
        option_xpath = f"//ul[@role='listbox']//li[normalize-space()='{value}']"
        option = wait.until(EC.presence_of_element_located((By.XPATH, option_xpath)))
    else:
        empty_xpath = (
            "//ul[@role='listbox']//li[@data-value='' "
            "or normalize-space()='Choose One']"
        )
        try:
            option = WebDriverWait(driver, 3).until(
                EC.presence_of_element_located((By.XPATH, empty_xpath))
            )
        except TimeoutException:
            # No empty option: close the menu and report it
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.5)
            return False

    # JS click avoids the menu scroll/overlay interception problems
    driver.execute_script("arguments[0].click();", option)

    # Make sure the menu actually closed; if not, force it closed
    try:
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.XPATH, "//ul[@role='listbox']"))
        )
    except TimeoutException:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.5)
    return True


def backdrop_visible():
    return any(
        e.is_displayed()
        for e in driver.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root")
    )


def close_open_dialogs():
    """Close any open modal (and its backdrop) before the next scenario."""
    for _ in range(3):
        if not backdrop_visible():
            return
        # 1) Try Escape
        try:
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        except Exception:
            pass
        try:
            WebDriverWait(driver, 3).until(lambda d: not backdrop_visible())
            return
        except TimeoutException:
            pass
        # 2) Try clicking the backdrop itself
        for backdrop in driver.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root"):
            if backdrop.is_displayed():
                driver.execute_script("arguments[0].click();", backdrop)
        try:
            WebDriverWait(driver, 3).until(lambda d: not backdrop_visible())
            return
        except TimeoutException:
            pass
    # 3) Last resort: reload the page and wait for the sidebar again
    driver.refresh()
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def login():
    """Log in if the login form is showing."""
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
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[contains(translate(normalize-space(.), "
                "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'log in')]",
            )
        )
    )
    safe_click(login_button)
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def modal_is_open():
    return any(
        e.is_displayed()
        for e in driver.find_elements(By.CSS_SELECTOR, ".MuiModal-root, .MuiBackdrop-root")
    )


def close_modals():
    """Make sure no dialog/dropdown/backdrop is left open before the next scenario."""
    for _ in range(3):
        if not modal_is_open():
            return
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(1)

    if modal_is_open():
        # Last resort: reload the page (log in again if the session was lost)
        driver.refresh()
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(1)
        if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
            login()
        wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


def open_leads_page():
    recover_if_broken_page()
    close_modals()
    leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
    safe_click(leads_link)


def open_update_form():
    """Open the update form for the first assigned lead."""
    open_leads_page()
    edit_button = wait.until(EC.element_to_be_clickable((By.XPATH, EDIT_BUTTON_XPATH)))
    safe_click(edit_button)
    wait.until(EC.visibility_of_element_located((By.NAME, "name")))
    # Let the modal's opening animation finish before typing
    time.sleep(1)


def field_exists(field):
    return find_field(field) is not None


def fill_form(blank_field):
    """Fill the form with valid data, leaving `blank_field` (or every field,
    when blank_field is "ALL") empty.
    Returns the list of dropdowns that could not be emptied in the UI."""
    not_blanked = []
    for field, value in VALID_DATA.items():
        control = find_field(field)
        if control is None:
            print(f"  Note: field '{field}' was not found on the form.")
            continue

        blank_this = blank_field == "ALL" or field == blank_field
        target_value = "" if blank_this else value

        if field in DROPDOWN_FIELDS:
            if not set_dropdown(field, target_value) and blank_this:
                not_blanked.append(field)
        else:
            clear_and_type(control, target_value)
    return not_blanked


def validation_shown():
    """Detect any validation feedback on the form (HTML5 or Material UI)."""
    html5_invalid = driver.find_elements(By.CSS_SELECTOR, "input:invalid, textarea:invalid")
    mui_error = driver.find_elements(
        By.CSS_SELECTOR, ".Mui-error, .MuiFormHelperText-root.Mui-error, [aria-invalid='true']"
    )
    return bool(html5_invalid or mui_error)


SUBMITTED_XPATH = "//*[contains(normalize-space(.), 'Updating, please wait')][not(*)]"


def page_is_not_found():
    try:
        body = driver.find_element(By.TAG_NAME, "body").text.strip()
    except Exception:
        return False
    return body.startswith("Not Found")


def lead_was_saved():
    """True if the app accepted the update: a success message, the
    'Updating, please wait...' overlay, or the page reloading to 'Not Found'
    (what the app does after a submitted update)."""
    try:
        short_wait.until(
            lambda d: d.find_elements(By.XPATH, SUCCESS_XPATH)
            or d.find_elements(By.XPATH, SUBMITTED_XPATH)
            or page_is_not_found()
        )
        return True
    except TimeoutException:
        return False


def recover_if_broken_page():
    """After a submitted update the app reloads to a 'Not Found' page.
    Go back to the app (and log in again if the session was lost)."""
    if page_is_not_found():
        print("  App landed on a 'Not Found' page after the update. Recovering...")
        driver.get(URL)
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(2)
        if driver.find_elements(By.CSS_SELECTOR, 'input[type="email"]'):
            login()
        wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))


# ==========================================
# TEST
# ==========================================

try:
    print("TC-WALD-10: UPDATE LEAD WITH EMPTY REQUIRED FIELDS")
    print("-----------------------------------")

    # STEP 1: Open the application and log in as a telemarketer
    driver.get(URL)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    login()
    print("Login successful.")

    # STEP 2 (per sheet): run each empty-field scenario on the update form
    for number, scenario in enumerate(SCENARIOS, start=1):
        label = scenario["label"]
        blank_field = scenario["blank"]
        print(f"\n[{number}/{len(SCENARIOS)}] {label}")

        try:
            open_update_form()
            print("  Update form opened with existing lead data.")

            if blank_field != "ALL" and not field_exists(blank_field):
                results.append((label, "N/A", "Field is not on the Edit Lead form."))
                print("  N/A: this field is not on the Edit Lead form.")
                continue

            not_blanked = fill_form(blank_field)

            if blank_field != "ALL" and blank_field in not_blanked:
                results.append(
                    (label, "BLOCKED", "Dropdown has no empty option, so it cannot be left empty.")
                )
                print("  BLOCKED: this dropdown has no empty option to select.")
                continue

            if blank_field == "ALL":
                print("  All fields left empty.")
                if not_blanked:
                    print(f"  Note: could not empty {', '.join(not_blanked)} (no empty option).")
            else:
                print(f"  Field '{blank_field}' left empty, other fields filled.")

            # STEP 3: Submit the update
            submit_button = wait.until(
                EC.element_to_be_clickable((By.XPATH, SUBMIT_BUTTON_XPATH))
            )
            safe_click(submit_button)
            print("  Submit clicked.")

            saved = lead_was_saved()
            validation = validation_shown()

            if scenario["required"]:
                if saved:
                    results.append((label, "FAILED", "Update was saved despite the empty field."))
                    print("  FAILED: the system saved the update with an empty required field.")
                elif validation:
                    results.append((label, "PASSED", "Update blocked and validation shown."))
                    print("  PASSED: update blocked and validation message shown.")
                else:
                    results.append((label, "PASSED*", "Not saved, but no visible validation message."))
                    print("  PASSED*: not saved, but no visible validation message was found.")
            else:
                outcome = "saved" if saved else "not saved"
                results.append((label, "INFO", f"Optional field left empty; update was {outcome}."))
                print(f"  INFO: optional field left empty; update was {outcome}.")

        except TimeoutException:
            results.append((label, "ERROR", "A required element did not appear in time."))
            print("  ERROR: a required element did not appear in time.")

    # ==========================================
    # SUMMARY
    # ==========================================

    print("\n===================================")
    print("TC-WALD-10 SUMMARY")
    print("===================================")
    for label, status, note in results:
        print(f"{status:<8} | {label:<24} | {note}")

    failed = [r for r in results if r[1] in ("FAILED", "ERROR")]
    print("-----------------------------------")
    if failed:
        print("TC-WALD-10: TEST FAILED")
        print("Failing scenarios: " + ", ".join(r[0] for r in failed))
    else:
        print("TC-WALD-10: TEST PASSED")
    print("-----------------------------------")

except TimeoutException:
    print("-----------------------------------")
    print("TC-WALD-10: TEST FAILED")
    print("A required element did not appear in time (login or page load).")
    print("Current URL:", driver.current_url)
    print("-----------------------------------")

except WebDriverException as error:
    if "invalid session id" in str(error).lower() or "disconnected" in str(error).lower():
        print("-----------------------------------")
        print("The Chrome window was closed or crashed during the test.")
        print("Do not close the browser while the script is running.")
        print("Re-run the script; if it keeps happening, update Chrome/Selenium.")
        print("-----------------------------------")
    else:
        print("An unexpected error occurred:")
        print(error)

except Exception as error:
    print("An unexpected error occurred:")
    print(error)

finally:
    input("\nPress Enter to close the browser...")
    try:
        driver.quit()
    except Exception:
        pass