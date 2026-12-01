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
# SCENARIO 2: ADD NEW LEAD - REQUIRED FIELD VALIDATION
# ==========================================

TEST_ID = "TC_WALD_07"  

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"
LGS_EMAIL = "gwynethflores25@gmail.com"
LGS_PASSWORD = "groupthree123"
CSV_REPORT_PATH = "scenario7_add_lead_validation_report.csv"

EMPTY_TYPE_OPTION = "Choose one"

BASE_LEAD_DATA = {
    "Name": "Gwyneth Flores",
    "Type": "Restaurant",
    "Phone Number": "09123456789",
    "Street Address": "Del Rosario",
    "City": "San Fernando",
    "Postcode": "2000",
    "Email Address": "gwen123@gmail.com",
}

VALIDATION_CASES = [
    ("Case 1 - Blank Name", "Name"),
    ("Case 2 - Blank Type", "Type"),
    ("Case 3 - Blank Phone Number", "Phone Number"),
    ("Case 4 - Blank Street Address", "Street Address"),
    ("Case 5 - Blank City", "City"),
    ("Case 6 - Blank Postcode", "Postcode"),
    ("Case 7 - Blank Email Address", "Email Address"),
    ("Case 8 - All Fields Blank", "ALL"),
]

# ==========================================
# TEST RECEIPT HELPERS
# ==========================================

# Every check, in the order it runs. If the script crashes, the rest are marked Skipped.
CHECK_NAMES = ["Login"] + [case_name for case_name, _ in VALIDATION_CASES]

receipt_results = []  # list of (check name, status, detail)
current_check = None  # the check that is running right now


def record(name, status, detail=""):
    receipt_results.append((name, status, detail))


def record_crash(reason):
    """If a check was running when the script crashed, mark it as Failed."""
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
    csv_name = f"{TEST_ID}_Report_{stamp}.csv"

    with open(csv_name, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Test ID", "Check", "Status", "Detail"])
        for name, status, detail in receipt_results:
            writer.writerow([TEST_ID, name, status, detail])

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
wait = WebDriverWait(driver, 30)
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


def open_add_new_lead_form():
    def _nav():
        wait_for_backdrop_clear(timeout=3)
        labels = driver.find_elements(
            By.XPATH,
            "//span[contains(@class,'ps-menu-label') and normalize-space()='Add New Lead'] | "
            "//*[normalize-space()='Add New Lead']",
        )
        target = None
        for lbl in labels:
            try:
                if not lbl.is_displayed():
                    continue
                clickable_ancestors = lbl.find_elements(
                    By.XPATH,
                    "./ancestor::a[1] | ./ancestor::button[1] | ./ancestor::*[@role='button'][1] | ./ancestor::*[contains(@class,'ps-menu-button')][1]",
                )
                candidate = clickable_ancestors[0] if clickable_ancestors else lbl
                if candidate.is_displayed() and candidate.is_enabled():
                    target = candidate
                    break
            except StaleElementReferenceException:
                continue

        if target is None:
            raise Exception("'Add New Lead' sidebar item not found.")
        safe_click(target)

    retry_transient(_nav)
    wait_for_backdrop_clear(timeout=3)
    short_wait.until(
        lambda d: len(
            d.find_elements(
                By.XPATH, "//button[@type='submit'] | //button[normalize-space()='Submit']"
            )
        )
        > 0
    )


def find_field_element(field_label):
    if field_label == "Type":
        type_selectors = [
            "#mui-component-select-type",
            '[id*="mui-component-select-type"]',
            '[aria-labelledby*="type-label"]',
        ]
        for css in type_selectors:
            for el in driver.find_elements(By.CSS_SELECTOR, css):
                try:
                    if el.is_displayed():
                        return el
                except StaleElementReferenceException:
                    continue

    field_specs = {
        "Name": {
            "names": ["name", "leadName", "lead_name", "companyName"],
            "labels": ["Name", "Lead Name", "Company Name"],
        },
        "Type": {
            "names": ["type", "leadType", "lead_type", "category", "industry"],
            "labels": ["Type", "Lead Type", "Category", "Industry"],
        },
        "Phone Number": {
            "names": [
                "phonenumber",
                "phone_number",
                "phoneNumber",
                "phone",
                "mobile",
                "contactNumber",
            ],
            "labels": ["Phone Number", "Phone", "Mobile Number", "Contact Number"],
        },
        "Street Address": {
            "names": [
                "streetaddress",
                "street_address",
                "streetAddress",
                "street",
                "address",
            ],
            "labels": ["Street Address", "Street", "Address"],
        },
        "City": {
            "names": ["city", "suburb", "town"],
            "labels": ["City", "Suburb", "Town"],
        },
        "Postcode": {
            "names": ["postcode", "postalCode", "postal_code", "zip", "zipCode"],
            "labels": ["Postcode", "Postal Code", "Zip Code", "Zip"],
        },
        "Email Address": {
            "names": [
                "emailaddress",
                "email_address",
                "emailAddress",
                "email",
            ],
            "labels": ["Email Address", "Email"],
        },
    }

    spec = field_specs.get(
        field_label,
        {
            "names": [field_label.lower().replace(" ", "")],
            "labels": [field_label],
        },
    )

    # 1. Exact/case-insensitive match on @name for inputs/textareas/selects
    for attr_name in spec["names"]:
        matches = driver.find_elements(
            By.XPATH,
            f"//input[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')={xpath_literal(attr_name.lower())}] | "
            f"//textarea[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')={xpath_literal(attr_name.lower())}] | "
            f"//select[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')={xpath_literal(attr_name.lower())}]",
        )
        for m in matches:
            try:
                if m.is_displayed():
                    return m
            except StaleElementReferenceException:
                continue

    # 2. Match via <label>
    for lbl_text in spec["labels"]:
        lit = xpath_literal(lbl_text)
        labels = driver.find_elements(
            By.XPATH, f"//label[contains(normalize-space(.), {lit})]"
        )
        for lbl in labels:
            try:
                if not lbl.is_displayed():
                    continue
                for_id = lbl.get_attribute("for")
                if for_id:
                    el = driver.find_element(By.ID, for_id)
                    if el.is_displayed():
                        return el
                parent = lbl.find_element(
                    By.XPATH,
                    "./ancestor::div[contains(@class,'MuiFormControl-root') or contains(@class,'MuiInputBase-root')][1]",
                )
                controls = parent.find_elements(
                    By.XPATH, ".//input | .//textarea | .//*[@role='combobox']"
                )
                for c in controls:
                    if c.is_displayed():
                        return c
            except Exception:
                continue

    # 3. Fallback match on placeholder or aria-label
    for lbl_text in spec["labels"]:
        low = xpath_literal(lbl_text.lower())
        attr_matches = driver.find_elements(
            By.XPATH,
            f"//input[contains(translate(@placeholder,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), {low}) or "
            f"contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), {low})]",
        )
        for m in attr_matches:
            try:
                if m.is_displayed():
                    return m
            except StaleElementReferenceException:
                continue

    raise Exception(f"Form field not found for: {field_label!r}")


def select_type_empty_option(options):
    target_labels = [EMPTY_TYPE_OPTION.lower(), "choose one", "select", "none"]
    for opt in options:
        txt = " ".join((opt.text or "").split()).strip().lower()
        data_val = (opt.get_attribute("data-value") or "").strip().lower()
        if txt in target_labels or data_val in ("", "none", "null", "choose one"):
            return opt
    return None


def resolve_case_field_value(field_label, default_val, blank_field):
    if field_label == "Type":
        if blank_field in ("Type", "ALL"):
            return EMPTY_TYPE_OPTION
        if not default_val or not str(default_val).strip():
            raise Exception(
                "BASE_LEAD_DATA['Type'] must have a non-empty value when Type is not being checked."
            )
        return str(default_val).strip()

    return "" if (blank_field in ("ALL", field_label)) else default_val


def set_field_value(field_label, value):
    def _fill():
        wait_for_backdrop_clear(timeout=2)
        el = find_field_element(field_label)
        role = (el.get_attribute("role") or "").lower()
        tag = (el.tag_name or "").lower()

        if role == "combobox" or field_label == "Type":
            safe_click(el)
            time.sleep(0.3)

            def _get_visible_options(d):
                found = []
                seen_ids = set()
                selectors = [
                    "//*[@role='option']",
                    "//ul[contains(@class,'MuiMenu-list')]//li",
                    "//div[contains(@class,'MuiPopover-root')]//li",
                ]
                for xp in selectors:
                    for item in d.find_elements(By.XPATH, xp):
                        try:
                            if item.is_displayed():
                                item_id = item.id
                                if item_id not in seen_ids:
                                    seen_ids.add(item_id)
                                    found.append(item)
                        except StaleElementReferenceException:
                            continue
                return found

            options = short_wait.until(_get_visible_options)

            if not value or value.strip().lower() == EMPTY_TYPE_OPTION.lower():
                chosen = select_type_empty_option(options)
                if chosen is None:
                    avail = [
                        " ".join((o.text or o.get_attribute("data-value") or "").split()).strip()
                        for o in options
                    ]
                    raise Exception(
                        f"Empty/placeholder option {EMPTY_TYPE_OPTION!r} not found in {field_label!r} dropdown. Available: {avail}"
                    )
                safe_click(chosen)
                return

            target_low = value.strip().lower()
            chosen = None
            for o in options:
                txt = " ".join((o.text or "").split()).strip().lower()
                dval = (o.get_attribute("data-value") or "").strip().lower()
                if txt == target_low or dval == target_low:
                    chosen = o
                    break
            if chosen is None:
                for o in options:
                    txt = " ".join((o.text or "").split()).strip().lower()
                    dval = (o.get_attribute("data-value") or "").strip().lower()
                    if target_low in txt or target_low in dval:
                        chosen = o
                        break

            if chosen is None:
                avail = [
                    " ".join((o.text or o.get_attribute("data-value") or "").split()).strip()
                    for o in options
                ]
                raise Exception(
                    f"Option {value!r} not found in {field_label!r} dropdown. Available options: {avail}"
                )

            safe_click(chosen)
            return

        if tag in ["input", "textarea"]:
            try:
                safe_click(el)
                el.send_keys(Keys.CONTROL, "a")
                el.send_keys(Keys.BACKSPACE)
                if value:
                    el.send_keys(value)
            except (ElementNotInteractableException, ElementClickInterceptedException):
                _set_dom_value_js(el, value or "")

    retry_transient(_fill)


def click_submit_button():
    def _submit():
        wait_for_backdrop_clear(timeout=2)
        btns = driver.find_elements(
            By.XPATH,
            "//button[@type='submit'] | //button[normalize-space()='Submit']",
        )
        btn = next(
            (b for b in btns if b.is_displayed() and b.is_enabled()),
            None,
        )
        if btn is None:
            raise Exception("Submit button not found or not enabled.")
        safe_click(btn)

    retry_transient(_submit)


def collect_validation_evidence(blank_field):
    time.sleep(0.5)
    still_on_form = any(
        b.is_displayed()
        for b in driver.find_elements(
            By.XPATH,
            "//button[@type='submit'] | //button[normalize-space()='Submit']",
        )
    )

    ignored_hints = {
        "example: name@example.com.au. check the spelling of the email domain.",
    }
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
                if (
                    txt
                    and txt.lower() not in ignored_hints
                    and txt not in messages
                ):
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

    return still_on_form, " | ".join(messages[:6])


def format_result_badge(blank_field, passed):
    label = "All Fields" if blank_field == "ALL" else blank_field
    verdict = "Passed" if passed else "Failed"
    return f"{label}:{verdict}"


def export_csv_report(results, path):
    fieldnames = [
        "timestamp",
        "case_name",
        "blank_field",
        "result_badge",
        "stayed_on_form",
        "validation_message",
        "status",
    ]
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)


# ==========================================
# MAIN EXECUTION
# ==========================================

report_rows = []

try:
    print("\n==========================================")
    print("SCENARIO 2: ADD NEW LEAD - REQUIRED FIELD VALIDATION")
    print("==========================================")

    print("\n1. Logging in as Lead Generation Specialist...")
    current_check = "Login"
    driver.get(WEBSITE)
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(LGS_EMAIL)
    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(
        LGS_PASSWORD
    )
    driver.find_element(By.XPATH, "//button[normalize-space()='Log In']").click()
    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )
    print("Logged in successfully.")
    record("Login", "Passed")

    for case_name, blank_field in VALIDATION_CASES:
        print(f"\n--- {case_name} ---")
        current_check = case_name
        open_add_new_lead_form()

        for field_label, default_val in BASE_LEAD_DATA.items():
            val_to_enter = resolve_case_field_value(
                field_label, default_val, blank_field
            )
            set_field_value(field_label, val_to_enter)

        click_submit_button()
        stayed, msg = collect_validation_evidence(blank_field)
        passed = bool(stayed and msg)
        status = "PASSED" if passed else "FAILED"
        badge = format_result_badge(blank_field, passed)

        print(f"Result: {badge}")
        print(f"Stayed on form: {stayed} | Message: {msg or '(none)'}")

        if passed:
            record(case_name, "Passed", msg)
        else:
            record(
                case_name,
                "Failed",
                "No validation message shown" if stayed else "Form was submitted without validation",
            )

        report_rows.append(
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "case_name": case_name,
                "blank_field": blank_field,
                "result_badge": badge,
                "stayed_on_form": stayed,
                "validation_message": msg,
                "status": status,
            }
        )

    print("\n==========================================")
    print("SCENARIO 2 SUMMARY")
    print("==========================================")
    for row in report_rows:
        print(row["result_badge"])

    export_csv_report(report_rows, CSV_REPORT_PATH)
    print(f"\nCSV report exported to: {CSV_REPORT_PATH}")
    print("SCENARIO 7 COMPLETED.")

except TimeoutException:
    print("\nSCENARIO 2 FAILED: Timed out waiting for element.")
    print("Current URL:", driver.current_url)
    record_crash("TimeoutException: element did not appear in time")
    try:
        driver.save_screenshot("scenario7_timeout.png")
    except Exception:
        pass
    if report_rows:
        export_csv_report(report_rows, CSV_REPORT_PATH)

except Exception as error:
    print("\nSCENARIO 2 FAILED:", type(error).__name__, "-", error)
    record_crash(f"{type(error).__name__}: {str(error).strip().splitlines()[0] if str(error).strip() else ''}")
    try:
        driver.save_screenshot("scenario2_error.png")
    except Exception:
        pass
    if report_rows:
        export_csv_report(report_rows, CSV_REPORT_PATH)

finally:
    print_receipt(started_at)
    input("\nPress Enter to close the browser...")
    driver.quit()
