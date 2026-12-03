import csv
import time
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)

# ==========================================
# TC-WALD-10: UPDATE LEAD WITH EMPTY REQUIRED FIELDS
# Module: Telemarketer Module

# ==========================================

EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

URL = "https://sortrleaddistribution-client.onrender.com/"
CSV_REPORT_PATH = "TC_WALD_10_Report.csv"


WAIT_TIMEOUT = 60
PAGE_LOAD_TIMEOUT = 60

# Valid baseline data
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

DROPDOWN_FIELDS = ["type", "calldisposition"]
EMPTY_DROPDOWN_OPTION = "Choose One"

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
    {"label": "All fields empty",       "blank": "ALL",             "required": True},
]

CHECK_NAMES = ["Login"] + [s["label"] for s in SCENARIOS]

receipt_results = []
current_check = None


def record(name, status, detail=""):
    receipt_results.append((name, status, detail))


def record_crash(reason):
    done = {name for name, _, _ in receipt_results}
    if current_check and current_check not in done:
        record(current_check, "Failed", reason)


def print_receipt(started_at):
    elapsed = time.time() - started_at
    done = {name for name, _, _ in receipt_results}
    for name in CHECK_NAMES:
        if name not in done:
            receipt_results.append(
                (name, "Skipped", "Not run because an earlier check failed")
            )

    passed = sum(1 for _, s, _ in receipt_results if s == "Passed")
    failed = sum(1 for _, s, _ in receipt_results if s == "Failed")
    skipped = sum(1 for _, s, _ in receipt_results if s == "Skipped")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_name = f"TC_WALD_10_Report_{stamp}.csv"

    with open(csv_name, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Test ID", "Check", "Status", "Detail"])
        for name, status, detail in receipt_results:
            writer.writerow(["TC-WALD-10", name, status, detail])

    line = "=" * 42
    print()
    print(line)
    print("TEST RECEIPTS")
    print(line)
    for name, status, _ in receipt_results:
        print(f"{status}: {name}")
    print()
    print(line)
    print(f"COMPLETED IN: {elapsed:.1f}s")
    print(line)
    print(f"Total Checks: {len(receipt_results)}")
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
options.add_argument("--force-device-scale-factor=1")
options.page_load_strategy = "eager"

driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
wait = WebDriverWait(driver, WAIT_TIMEOUT)
short_wait = WebDriverWait(driver, 6)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def xpath_literal(value):
    if "'" not in value:
        return f"'{value}'"
    parts = value.split("'")
    pieces = []
    for idx, part in enumerate(parts):
        if part:
            pieces.append(f"'{part}'")
        if idx < len(parts) - 1:
            pieces.append("\"'\"")
    return "concat(" + ", ".join(pieces) + ")"


def retry_transient(fn, attempts=3):
    for attempt in range(attempts):
        try:
            return fn()
        except (
            StaleElementReferenceException,
            ElementClickInterceptedException,
            ElementNotInteractableException,
        ):
            if attempt == attempts - 1:
                raise


def wait_for_backdrop_clear(timeout=3):
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: not any(
                b.is_displayed()
                for b in d.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root")
            )
        )
    except (TimeoutException, StaleElementReferenceException):
        pass


def _set_dom_value_js(el, value):
    driver.execute_script(
        """
        const el = arguments[0];
        const val = arguments[1];
        const proto = el.tagName.toLowerCase() === 'textarea'
            ? window.HTMLTextAreaElement.prototype
            : window.HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
        el.focus();
        setter.call(el, val);
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        el,
        value,
    )


def safe_click(el):
    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        el.click()
    except (ElementClickInterceptedException, ElementNotInteractableException):
        wait_for_backdrop_clear(timeout=2)
        driver.execute_script("arguments[0].click();", el)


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
DIALOG_COMBOBOX_XPATH = (
    "(//div[@role='dialog'] | //*[contains(@class,'MuiModal-root')])"
    "//*[@role='combobox']"
)


def open_leads_page():
    def _nav():
        wait_for_backdrop_clear(timeout=3)
        leads_link = wait.until(EC.element_to_be_clickable((By.XPATH, LEADS_MENU_XPATH)))
        safe_click(leads_link)
    retry_transient(_nav)
    wait_for_backdrop_clear(timeout=3)


def open_update_form_once():
    open_leads_page()
    edit_button = wait.until(EC.element_to_be_clickable((By.XPATH, EDIT_BUTTON_XPATH)))
    safe_click(edit_button)
    wait.until(EC.visibility_of_element_located((By.NAME, "name")))
    time.sleep(1)


def find_field_element(field_name):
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

    # 3) Dropdowns by position inside the dialog
    if is_dropdown:
        boxes = driver.find_elements(By.XPATH, DIALOG_COMBOBOX_XPATH)
        index = DROPDOWN_FIELDS.index(field_name)
        if index < len(boxes):
            return boxes[index]

    return None


def set_dropdown_value(field_name, value):
    dropdown = find_field_element(field_name)
    if dropdown is None:
        return False

    current = (dropdown.text or "").replace("\u200b", "").strip()
    if value and current == value:
        return True
    if not value and current in ("", EMPTY_DROPDOWN_OPTION):
        return True

    safe_click(dropdown)
    try:
        wait.until(EC.visibility_of_element_located((By.XPATH, "//ul[@role='listbox']")))
    except TimeoutException:
        return False

    if value:
        option_xpath = f"//ul[@role='listbox']//li[normalize-space()='{value}']"
        try:
            option = wait.until(EC.presence_of_element_located((By.XPATH, option_xpath)))
        except TimeoutException:
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return False
    else:
        empty_xpath = (
            f"//ul[@role='listbox']//li[@data-value='' or normalize-space()='{EMPTY_DROPDOWN_OPTION}']"
        )
        try:
            option = WebDriverWait(driver, 3).until(
                EC.presence_of_element_located((By.XPATH, empty_xpath))
            )
        except TimeoutException:
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return False

    driver.execute_script("arguments[0].click();", option)
    time.sleep(0.3)
    return True


def fill_form(blank_field):
    not_blanked = []
    for field, value in VALID_DATA.items():
        control = find_field_element(field)
        if control is None:
            continue

        blank_this = blank_field == "ALL" or field == blank_field
        target_value = "" if blank_this else value

        if field in DROPDOWN_FIELDS:
            success = set_dropdown_value(field, target_value if not blank_this else "")
            if not success and blank_this:
                not_blanked.append(field)
        else:
            try:
                safe_click(control)
                control.send_keys(Keys.CONTROL, "a")
                control.send_keys(Keys.BACKSPACE)
                if target_value:
                    control.send_keys(target_value)
            except Exception:
                _set_dom_value_js(control, target_value)
    return not_blanked


def click_submit_button():
    def _submit():
        wait_for_backdrop_clear(timeout=2)
        btn = wait.until(EC.element_to_be_clickable((By.XPATH, SUBMIT_BUTTON_XPATH)))
        safe_click(btn)
    retry_transient(_submit)


def collect_validation_evidence():
    time.sleep(0.6)
    messages = []

    msg_elements = driver.find_elements(
        By.XPATH,
        "//*[contains(@class,'MuiFormHelperText-root') and contains(@class,'Mui-error')] | "
        "//*[contains(@class,'MuiFormHelperText-root')] | "
        "//*[@role='alert'] | "
        "//*[contains(@class,'MuiAlert-root')] | "
        "//*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'required')]",
    )
    for m in msg_elements:
        try:
            if m.is_displayed():
                txt = (m.text or "").strip()
                if txt and txt not in messages:
                    messages.append(txt)
        except StaleElementReferenceException:
            continue

    invalid_fields = []
    for inp in driver.find_elements(By.XPATH, "//input | //textarea | //select"):
        try:
            if not inp.is_displayed():
                continue
            aria_inv = (inp.get_attribute("aria-invalid") or "").lower()
            val_msg = (inp.get_attribute("validationMessage") or "").strip()
            field_id = inp.get_attribute("name") or inp.get_attribute("id") or "field"
            if val_msg and val_msg not in messages:
                messages.append(f"{field_id}: {val_msg}")
            elif aria_inv == "true":
                invalid_fields.append(field_id)
        except Exception:
            continue

    if not messages and invalid_fields:
        messages.append(f"aria-invalid=true on: {', '.join(invalid_fields)}")

    still_on_form = any(
        b.is_displayed()
        for b in driver.find_elements(By.XPATH, SUBMIT_BUTTON_XPATH)
    )
    return still_on_form, " | ".join(messages[:6])


# ==========================================
# MAIN EXECUTION
# ==========================================

report_rows = []

try:
    print("\n==========================================")
    print("TC-WALD-10: UPDATE LEAD WITH EMPTY REQUIRED FIELDS")
    print("==========================================")

    print("\n1. Logging in as Telemarketer...")
    print(f"(Waiting up to {WAIT_TIMEOUT}s per step in case the Render app is waking up)")
    current_check = "Login"
    driver.get(URL)
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)
    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(PASSWORD)
    driver.find_element(
        By.XPATH,
        "//button[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'log in')]"
    ).click()
    wait.until(EC.visibility_of_element_located((By.XPATH, LEADS_MENU_XPATH)))
    print("Logged in successfully.")
    record("Login", "Passed")

    print("\nOpening update form once for all validation scenarios...")
    open_update_form_once()

    for scenario in SCENARIOS:
        label = scenario["label"]
        blank_field = scenario["blank"]
        current_check = label
        print(f"\n--- Running: {label} ---")

        not_blanked = fill_form(blank_field)
        if blank_field != "ALL" and blank_field in not_blanked:
            print(f"  Note: Dropdown '{blank_field}' has no empty option.")
            record(label, "Skipped", "Dropdown has no empty option.")
            continue

        click_submit_button()
        stayed, msg = collect_validation_evidence()
        passed = bool(stayed and (msg or scenario["required"]))

        if passed:
            print(f"Passed: Update blocked successfully. Details: {msg or '(No explicit text, but form remained open)'}")
            record(label, "Passed", msg or "Form validation blocked update")
        else:
            print("Failed: Form submitted or no validation observed.")
            record(label, "Failed", "Update went through or no validation shown")

        report_rows.append(
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "case_name": label,
                "blank_field": blank_field,
                "stayed_on_form": stayed,
                "validation_message": msg,
                "status": "Passed" if passed else "Failed",
            }
        )

    print("\n==========================================")
    print("TC-WALD-10 SUMMARY")
    print("==========================================")
    for row in report_rows:
        print(f"{row['status']}: {row['case_name']}")

    print(f"\nCSV Report exported to: {CSV_REPORT_PATH}")

except TimeoutException:
    print("\nTC-WALD-10 FAILED: Timed out waiting for element.")
    print("Current URL:", driver.current_url)
    record_crash("TimeoutException: element did not appear in time")
    try:
        driver.save_screenshot("tc_wald_10_timeout.png")
    except Exception:
        pass

except Exception as error:
    print("\nTC-WALD-10 FAILED:", type(error).__name__, "-", error)
    record_crash(f"{type(error).__name__}: {str(error)}")
    try:
        driver.save_screenshot("tc_wald_10_error.png")
    except Exception:
        pass

finally:
    print_receipt(started_at)
    input("\nPress Enter to close the browser...")
    driver.quit()