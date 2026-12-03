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
    NoSuchWindowException,
    InvalidSessionIdException,
    WebDriverException,
)
from datetime import datetime
import csv
import re
import time

# ==========================================
# SCENARIO 6: SEND AN EMAIL (EMPTY FIELDS)
# ==========================================


EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"
LEAD_NAME = "The Hampden"
WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

FALLBACK_FROM = "delacruzjohncarlo313@gmail.com"
FALLBACK_TO = "admin@romanoshotel.com.au"
SAMPLE_MESSAGE = "Hello, this is an automated validation test message."

# ==========================================
# WAIT TIMES (seconds) - the website is slow, so these are generous
# ==========================================
LOGIN_TIMEOUT = 180        # login form + DASHBOARD (covers Render cold start)
PAGE_LOAD_TIMEOUT = 180    # first page load
ELEMENT_TIMEOUT = 60       # normal page elements (Leads page, search, modal, rows)
SHORT_TIMEOUT = 3          # quick UI checks (field values, dropdown options)
VALIDATION_TIMEOUT = 5     # wait for validation message after clicking Send

results = []
crashed = False
modal = None
run_start = time.perf_counter()

# ==========================================
# CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
options.page_load_strategy = "eager"

driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
login_wait = WebDriverWait(driver, LOGIN_TIMEOUT)
wait = WebDriverWait(driver, ELEMENT_TIMEOUT)
short_wait = WebDriverWait(driver, SHORT_TIMEOUT)
validation_wait = WebDriverWait(driver, VALIDATION_TIMEOUT)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def elapsed():
    return f"{time.perf_counter() - run_start:.1f}s"


def is_driver_alive():
    try:
        _ = driver.current_url
        _ = driver.window_handles
        return True
    except (NoSuchWindowException, InvalidSessionIdException, WebDriverException, Exception):
        return False


def install_no_send_guard():
    """Block outbound write requests after login; allow the app to run form validation."""
    if not is_driver_alive():
        return
    try:
        driver.execute_script(
            """
            if (!window.__noSendGuardInstalled) {
                window.__noSendGuardInstalled = true;
                window.__blockedSendCount = window.__blockedSendCount || 0;

                const originalFetch = window.fetch.bind(window);
                window.fetch = function(input, init) {
                    const method = (
                        (init && init.method) ||
                        (input && input.method) ||
                        'GET'
                    ).toUpperCase();

                    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
                        window.__blockedSendCount += 1;
                        return Promise.reject(
                            new Error('Blocked by Selenium no-email test guard')
                        );
                    }
                    return originalFetch(input, init);
                };

                const originalOpen = XMLHttpRequest.prototype.open;
                const originalSend = XMLHttpRequest.prototype.send;

                XMLHttpRequest.prototype.open = function(method, url) {
                    this.__testMethod = (method || 'GET').toUpperCase();
                    return originalOpen.apply(this, arguments);
                };

                XMLHttpRequest.prototype.send = function(body) {
                    if (!['GET', 'HEAD', 'OPTIONS'].includes(this.__testMethod || 'GET')) {
                        window.__blockedSendCount += 1;
                        return;
                    }
                    return originalSend.apply(this, arguments);
                };

                if (navigator.sendBeacon) {
                    const originalBeacon = navigator.sendBeacon.bind(navigator);
                    navigator.sendBeacon = function() {
                        window.__blockedSendCount += 1;
                        return false;
                    };
                }

                // Prevent native navigation, but do not stop propagation:
                // React/application submit handlers must still run validation.
                document.addEventListener('submit', function(event) {
                    event.preventDefault();
                }, true);
            }
            """
        )
    except Exception:
        pass


def get_blocked_count():
    if not is_driver_alive():
        return 0
    try:
        val = driver.execute_script("return window.__blockedSendCount || 0;")
        return int(val) if val is not None else 0
    except Exception:
        return 0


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


def wait_for_backdrop_clear(timeout=1):
    if not is_driver_alive():
        return
    backdrop_wait = WebDriverWait(driver, timeout)

    def _no_visible_backdrop(d):
        try:
            backdrops = d.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root")
            return not any(b.is_displayed() for b in backdrops)
        except StaleElementReferenceException:
            return False

    try:
        backdrop_wait.until(_no_visible_backdrop)
    except TimeoutException:
        pass


def find_email_modal():
    if not is_driver_alive():
        return None

    headings = driver.find_elements(By.XPATH, "//*[normalize-space()='Send An Email']")
    for heading in reversed(headings):
        try:
            if not heading.is_displayed():
                continue
            ancestors = heading.find_elements(By.XPATH, "./ancestor::*")
            for candidate in reversed(ancestors):
                try:
                    if not candidate.is_displayed():
                        continue
                    send_buttons = candidate.find_elements(
                        By.XPATH, ".//button[normalize-space()='Send']"
                    )
                    text_areas = candidate.find_elements(By.TAG_NAME, "textarea")
                    if send_buttons and text_areas:
                        return candidate
                except StaleElementReferenceException:
                    continue
        except StaleElementReferenceException:
            continue
    return None


def refresh_modal():
    global modal
    if not is_driver_alive():
        modal = None
        return None
    modal = find_email_modal()
    return modal


def exit_email_modal():
    """Close the Send An Email dialog using several strategies, in order."""
    global modal

    if not is_driver_alive():
        modal = None
        return False

    if find_email_modal() is None:
        print("[EXIT] Email form is already closed.")
        modal = None
        return True

    def _closed(timeout=8):
        try:
            WebDriverWait(driver, timeout).until(lambda d: find_email_modal() is None)
            return True
        except TimeoutException:
            return False

    def _js_click(el):
        try:
            el.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            driver.execute_script("arguments[0].click();", el)

    # Strategy 1: search for Close/Cancel in the whole dialog root (not just the form body)
    print("[EXIT] Strategy 1: Close/Cancel button in dialog root...")
    close_xpath = (
        "//*[@role='dialog' or contains(@class,'MuiDialog-root') "
        "or contains(@class,'MuiModal-root') or contains(@class,'MuiDrawer-root')]"
        "//button[@aria-label='close' or @aria-label='Close' or @title='Close' "
        "or normalize-space()='Cancel' or normalize-space()='Close' "
        "or .//*[@data-testid='CloseIcon']]"
    )
    for btn in driver.find_elements(By.XPATH, close_xpath):
        try:
            if btn.is_displayed() and btn.is_enabled():
                _js_click(btn)
                print("[EXIT] Close button clicked.")
                break
        except StaleElementReferenceException:
            continue
    closed = _closed()

    # Strategy 2: ESC sent to the focused element (so the dialog receives it)
    if not closed:
        print("[EXIT] Strategy 2: ESC on active element...")
        try:
            driver.switch_to.active_element.send_keys(Keys.ESCAPE)
        except Exception:
            pass
        closed = _closed()

    # Strategy 3: click the backdrop
    if not closed:
        print("[EXIT] Strategy 3: clicking backdrop...")
        for backdrop in driver.find_elements(By.CSS_SELECTOR, ".MuiBackdrop-root"):
            try:
                if backdrop.is_displayed():
                    driver.execute_script("arguments[0].click();", backdrop)
                    break
            except StaleElementReferenceException:
                continue
        closed = _closed()

    if not closed:
        print("[EXIT FAILED] Email form is still open. Visible buttons for debugging:")
        for b in driver.find_elements(By.TAG_NAME, "button"):
            try:
                if b.is_displayed():
                    print("   button:", repr(b.text.strip()),
                          "| aria-label:", b.get_attribute("aria-label"),
                          "| title:", b.get_attribute("title"))
            except StaleElementReferenceException:
                continue
        return False

    modal = None
    wait_for_backdrop_clear(timeout=3)
    print("[EXIT SUCCESS] Send An Email form completely closed.")
    return True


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


def go_to_leads_page():
    if not is_driver_alive():
        raise InvalidSessionIdException("Browser session is closed.")
    exit_email_modal()
    install_no_send_guard()

    def _click_leads():
        wait_for_backdrop_clear(timeout=0.5)
        candidates = driver.find_elements(By.XPATH, "//*[normalize-space()='Leads']")
        leads_link = None
        for el in candidates:
            try:
                if el.is_displayed():
                    leads_link = el
                    break
            except StaleElementReferenceException:
                continue

        if leads_link is None:
            leads_link = wait.until(
                EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']"))
            )

        try:
            leads_link.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            wait_for_backdrop_clear(timeout=0.5)
            driver.execute_script("arguments[0].click();", leads_link)

    retry_transient(_click_leads)
    wait.until(
        EC.presence_of_element_located((By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']"))
    )
    install_no_send_guard()


def open_email_modal_from_leads():
    """Navigate to Leads, search the target lead, and open the Send An Email modal."""
    global modal
    if not is_driver_alive():
        raise InvalidSessionIdException("Browser session is closed.")
    install_no_send_guard()
    target_row_xpath = f"//*[@role='row' and .//*[normalize-space()='{LEAD_NAME}']]"

    if len(driver.find_elements(By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")) == 0:
        go_to_leads_page()

    def _search_and_open_email():
        wait_for_backdrop_clear(timeout=0.5)
        search_box = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[placeholder="Search"]'))
        )
        try:
            search_box.click()
            search_box.clear()
            search_box.send_keys(Keys.CONTROL, "a")
            search_box.send_keys(Keys.BACKSPACE)
            search_box.send_keys(LEAD_NAME)
        except (ElementClickInterceptedException, ElementNotInteractableException):
            _set_dom_value_js(search_box, LEAD_NAME)

        target_row = wait.until(
            EC.visibility_of_element_located((By.XPATH, target_row_xpath))
        )

        icon_selectors = [
            'svg[data-testid="AttachEmailIcon"]',
            'svg[data-testid*="Email"]',
            'button[aria-label*="email" i]',
            'button[title*="email" i]',
        ]

        email_button = None
        for selector in icon_selectors:
            elements = target_row.find_elements(By.CSS_SELECTOR, selector)
            for element in elements:
                candidate = (
                    element.find_element(By.XPATH, "./ancestor::button[1]")
                    if element.tag_name.lower() == "svg"
                    else element
                )
                if candidate.is_displayed() and candidate.is_enabled():
                    email_button = candidate
                    break
            if email_button is not None:
                break

        if email_button is None:
            raise Exception("Email icon could not be located inside the target lead row.")

        try:
            email_button.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            wait_for_backdrop_clear(timeout=0.5)
            driver.execute_script("arguments[0].click();", email_button)

    retry_transient(_search_and_open_email)
    modal = wait.until(lambda d: find_email_modal())
    install_no_send_guard()
    return modal


def ensure_modal_open(force_leads=False):
    """Reuse the already-open modal; only load from Leads if closed or force_leads=True."""
    if not is_driver_alive():
        raise InvalidSessionIdException("Browser session is closed.")
    install_no_send_guard()
    if force_leads:
        return open_email_modal_from_leads()
    current = refresh_modal()
    if current is not None:
        return current
    return open_email_modal_from_leads()


def get_labeled_input(label_name):
    def _lookup():
        current_modal = refresh_modal()
        if current_modal is None:
            return None

        labels = current_modal.find_elements(
            By.XPATH, f".//label[normalize-space()='{label_name}']"
        )
        for label in labels:
            field_id = label.get_attribute("for")
            if field_id:
                try:
                    return current_modal.find_element(By.ID, field_id)
                except Exception:
                    pass
            try:
                parent = label.find_element(
                    By.XPATH, "./ancestor::div[contains(@class,'MuiFormControl-root')][1]"
                )
                fields = parent.find_elements(By.XPATH, ".//input | .//textarea")
                if fields:
                    return fields[0]
            except Exception:
                pass

        try:
            return current_modal.find_element(
                By.XPATH, f".//label[normalize-space()='{label_name}']/following::input[1]"
            )
        except Exception:
            return None

    return retry_transient(_lookup)


def get_current_labeled_value(label_name):
    def _read():
        el = get_labeled_input(label_name)
        return (el.get_attribute("value") or "") if el is not None else ""

    return retry_transient(_read)


def set_input_value(label_name, value):
    def _apply():
        field = get_labeled_input(label_name)
        if field is None:
            raise LookupError(f"{label_name} input not found")
        if field.get_attribute("disabled") or field.get_attribute("readonly"):
            raise RuntimeError(f"{label_name} is read-only or disabled")

        try:
            field.click()
            field.clear()
            field.send_keys(Keys.CONTROL, "a")
            field.send_keys(Keys.BACKSPACE)
            if value:
                field.send_keys(value)
        except (ElementNotInteractableException, ElementClickInterceptedException):
            _set_dom_value_js(field, value or "")
        return True

    try:
        retry_transient(_apply)

        def _matches_value(d):
            try:
                return get_current_labeled_value(label_name) == value
            except StaleElementReferenceException:
                return False

        short_wait.until(_matches_value)
        return True, "OK"
    except LookupError as exc:
        return False, str(exc)
    except TimeoutException:
        actual = get_current_labeled_value(label_name)
        return (actual == value), f"actual={actual!r}"
    except Exception as exc:
        return False, str(exc)


def clear_input_value(label_name):
    return set_input_value(label_name, "")


def get_subject_dropdown():
    def _lookup():
        current_modal = refresh_modal()
        if current_modal is None:
            raise Exception("Email modal not found when locating Subject.")

        labels = current_modal.find_elements(
            By.XPATH, ".//*[normalize-space()='Subject']"
        )
        for label in labels:
            try:
                parent = label.find_element(
                    By.XPATH, "./ancestor::div[contains(@class,'MuiFormControl-root')][1]"
                )
                dropdowns = parent.find_elements(
                    By.XPATH, ".//*[@role='combobox' or @aria-haspopup='listbox']"
                )
                if dropdowns:
                    return dropdowns[0]
            except Exception:
                pass
        return None

    return retry_transient(_lookup)


def get_subject_value():
    try:
        dropdown = get_subject_dropdown()
        if dropdown is None:
            el = get_labeled_input("Subject")
            return (el.get_attribute("value") or "") if el is not None else "NOT FOUND"
        return (
            dropdown.text.strip()
            or dropdown.get_attribute("aria-label")
            or dropdown.get_attribute("value")
            or ""
        )
    except Exception:
        return "NOT FOUND"


def is_subject_empty():
    val = get_subject_value().strip().lower()
    return val in ["", "none", "select", "select subject", "choose one", "subject"]


def close_listbox_if_open():
    try:
        def _any_visible(d):
            try:
                return any(
                    o.is_displayed() for o in d.find_elements(By.XPATH, "//*[@role='option']")
                )
            except StaleElementReferenceException:
                return False

        if _any_visible(driver):
            driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            short_wait.until(lambda d: not _any_visible(d))
    except Exception:
        pass


def get_message_field():
    def _lookup():
        current_modal = refresh_modal()
        if current_modal is None:
            return None

        fields = current_modal.find_elements(By.XPATH, ".//textarea[@name='text']")
        if fields:
            return fields[0]

        fields = current_modal.find_elements(By.TAG_NAME, "textarea")
        if fields:
            return fields[0]

        return None

    return retry_transient(_lookup)


def get_current_message_value():
    def _read():
        el = get_message_field()
        return (el.get_attribute("value") or "") if el is not None else ""

    return retry_transient(_read)


def set_message_value(value):
    def _apply():
        text_area = get_message_field()
        if text_area is None:
            raise LookupError("Message field not found")

        try:
            text_area.click()
            text_area.clear()
            text_area.send_keys(Keys.CONTROL, "a")
            text_area.send_keys(Keys.BACKSPACE)
            if value:
                text_area.send_keys(value)
        except (ElementNotInteractableException, ElementClickInterceptedException):
            _set_dom_value_js(text_area, value or "")
        return True

    try:
        retry_transient(_apply)

        def _matches_msg(d):
            try:
                return get_current_message_value() == value
            except StaleElementReferenceException:
                return False

        short_wait.until(_matches_msg)
        return True, "OK"
    except LookupError as exc:
        return False, str(exc)
    except TimeoutException:
        actual = get_current_message_value()
        return (actual == value), f"actual={actual!r}"
    except Exception as exc:
        return False, str(exc)


def pick_subject_if_empty():
    """Pick a Subject option only when Subject is empty; never overwrite Text."""
    if not is_subject_empty():
        return True, f"Subject has value ({get_subject_value()!r}); Text untouched"

    dropdown = get_subject_dropdown()
    if dropdown is None:
        return True, "No Subject dropdown; Text untouched"

    try:
        def _open_menu():
            try:
                dropdown.click()
            except (ElementClickInterceptedException, ElementNotInteractableException):
                driver.execute_script("arguments[0].click();", dropdown)

        retry_transient(_open_menu)

        def _has_options(d):
            try:
                return any(
                    o.is_displayed() for o in d.find_elements(By.XPATH, "//*[@role='option']")
                )
            except StaleElementReferenceException:
                return False

        short_wait.until(_has_options)

        options_list = driver.find_elements(By.XPATH, "//*[@role='option']")
        chosen = None
        for option in options_list:
            try:
                if not option.is_displayed():
                    continue
                opt_text = option.text.strip()
                if opt_text and opt_text.lower() not in [
                    "none",
                    "select",
                    "select subject",
                    "choose one",
                ]:
                    chosen = option
                    break
            except StaleElementReferenceException:
                continue

        if chosen is not None:
            chosen_label = chosen.text.strip() or "option"

            def _click_chosen():
                try:
                    chosen.click()
                except (ElementClickInterceptedException, ElementNotInteractableException):
                    driver.execute_script("arguments[0].click();", chosen)

            retry_transient(_click_chosen)
            return True, f"Subject set to '{chosen_label}'; Text untouched"

        close_listbox_if_open()
        return False, "No Subject option available"
    except Exception as exc:
        close_listbox_if_open()
        return False, str(exc)


def click_send():
    install_no_send_guard()

    def _send():
        current_modal = refresh_modal()
        if current_modal is None:
            return "SEND FAILED: Modal not found"

        send_button = current_modal.find_element(
            By.XPATH, ".//button[normalize-space()='Send']"
        )
        if not send_button.is_enabled():
            return "SEND BUTTON DISABLED"

        try:
            send_button.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            wait_for_backdrop_clear(timeout=0.5)
            driver.execute_script("arguments[0].click();", send_button)

        return "SEND CLICKED (BLOCKED - NO EMAIL SENT)"

    try:
        return retry_transient(_send)
    except Exception as error:
        return "SEND FAILED: " + type(error).__name__


def collect_validation():
    """Read only visible validation messages belonging to the Send An Email modal."""
    messages = []
    if not is_driver_alive():
        return messages

    current_modal = refresh_modal()
    if current_modal is None:
        return messages

    selectors = [
        ".MuiFormHelperText-root.Mui-error",
        ".Mui-error",
        "[role='alert']",
    ]

    for selector in selectors:
        try:
            for element in current_modal.find_elements(By.CSS_SELECTOR, selector):
                try:
                    if element.is_displayed():
                        message = element.text.strip()
                        if message and message not in messages:
                            messages.append(message)
                except StaleElementReferenceException:
                    continue
        except StaleElementReferenceException:
            continue
        except Exception:
            pass

    try:
        for line in current_modal.text.splitlines():
            line = line.strip()
            if not line:
                continue
            if any(token in line.lower() for token in [
                "required", "complete the following", "space-only",
                "empty", "invalid", "enter "
            ]):
                if line not in messages:
                    messages.append(line)
    except Exception:
        pass

    return messages


def format_receipt(field_label, is_pass):
    return f"{'Passed' if is_pass else 'Failed'}: {field_label}"


def run_step(step_name, field_label, description, expected_fields=None, editable_checks=None):
    print(f"\n[{elapsed()}] === {step_name} ===")
    print(description)

    expected_fields = expected_fields or []
    before_messages = collect_validation()
    before_blocked = get_blocked_count()
    send_result = click_send()
    print("Send Action:", send_result)

    def _validation_or_close(d):
        try:
            if not is_driver_alive():
                return True
            if find_email_modal() is None:
                return True
            current_msgs = collect_validation()
            return bool(current_msgs) and current_msgs != before_messages
        except StaleElementReferenceException:
            return False

    try:
        validation_wait.until(_validation_or_close)
    except TimeoutException:
        pass

    after_blocked = get_blocked_count()
    was_blocked = after_blocked > before_blocked
    all_validation_messages = collect_validation()
    # Count only messages that appeared/changed after this specific Send attempt.
    validation_messages = [
        message for message in all_validation_messages
        if message not in before_messages
    ]

    if validation_messages:
        validation_text = " | ".join(validation_messages)
    elif all_validation_messages:
        validation_text = "Existing validation only (no new message): " + " | ".join(all_validation_messages)
    elif was_blocked:
        validation_text = "Outbound request intercepted & blocked (NO EMAIL SENT)"
    else:
        validation_text = "None"

    blocked_fields = []
    if editable_checks:
        for fname, is_ok, note in editable_checks:
            if not is_ok:
                blocked_fields.append(f"{fname} ({note})")

    detected_lower = " ".join(validation_messages).lower()

    if blocked_fields:
        status = "NOT VERIFIED"
        receipt = format_receipt(field_label, False)
        actual_result = "Could not prepare field(s): " + "; ".join(blocked_fields) + "."
    else:
        # Whole-word match so short names like "To" don't match unrelated text.
        missing_expected = [
            f for f in expected_fields
            if not re.search(rf"\b{re.escape(f.lower())}\b", detected_lower)
        ]
        if not missing_expected and validation_messages:
            status = "PASS"
            receipt = format_receipt(field_label, True)
            actual_result = (
                f"No email sent; validation checked for: {', '.join(expected_fields)}."
            )
        elif send_result == "SEND BUTTON DISABLED":
            status = "PASS"
            receipt = format_receipt(field_label, True)
            actual_result = "No email sent; Send button remained disabled."
        elif was_blocked:
            status = "FAIL"
            receipt = format_receipt(field_label, False)
            actual_result = (
                "No email was sent because the outbound request was blocked, "
                "but the expected validation was not displayed: "
                + ", ".join(missing_expected) + "."
            )
        else:
            status = "FAIL"
            receipt = format_receipt(field_label, False)
            actual_result = (
                "Missing expected validation for: " + ", ".join(missing_expected) + "."
            )

    status_word = {"PASS": "PASSED", "FAIL": "FAILED", "NOT VERIFIED": "SKIPPED"}[status]
    receipt = f"{status_word.capitalize()}: {field_label}"

    results.append(
        {
            "Test Scenario": "Scenario 6 - Email Validation",
            "Step": step_name,
            "Receipt": receipt,
            "Description": description,
            "Send Action": send_result,
            "Actual Result": actual_result,
            "Validation Message": validation_text,
            "Status": status,
        }
    )

    print("Receipt:", receipt)
    print("Status:", status)
    print("Validation:", validation_text)
    print(f"[{status_word}] {step_name}")


def finish_report():
    print("\n==========================================")
    print("TEST RECEIPTS")
    print("==========================================")
    for item in results:
        print(item["Receipt"])

    filename = "TC_WALD_13_Report_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
    with open(filename, "w", newline="", encoding="utf-8-sig") as csvfile:
        fieldnames = [
            "Test Scenario",
            "Step",
            "Receipt",
            "Description",
            "Send Action",
            "Actual Result",
            "Validation Message",
            "Status",
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    passed = sum(1 for item in results if item["Status"] == "PASS")
    failed = sum(1 for item in results if item["Status"] == "FAIL")
    skipped = sum(1 for item in results if item["Status"] == "NOT VERIFIED")
    overall = "PASSED" if results and failed == 0 and skipped == 0 and not crashed else "FAILED"

    print("\n==========================================")
    print(f"COMPLETED IN: {elapsed()}")
    print("==========================================")
    print("Total Checks:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Skipped:", skipped)
    print("CSV Report:", filename)
    print("==========================================")
    print(f"OVERALL RESULT: {overall}")
    print("==========================================")


# ==========================================
# MAIN TEST EXECUTION
# ==========================================

try:
    print(f"[{elapsed()}] === SCENARIO 6: SEND AN EMAIL (NO EMAIL SENT) ===")

    print(f"[{elapsed()}] Opening {WEBSITE}...")
    print(f"(Waiting up to {LOGIN_TIMEOUT}s per login step in case the Render app is waking up)")
    driver.get(WEBSITE)

    print(f"[{elapsed()}] Waiting for email input...")
    email_input = login_wait.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    )
    email_input.clear()
    email_input.send_keys(EMAIL)

    print(f"[{elapsed()}] Filling password and clicking Log In...")
    password_input = login_wait.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    )
    password_input.clear()
    password_input.send_keys(PASSWORD)

    login_btn = login_wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    )
    login_btn.click()

    print(f"[{elapsed()}] Waiting for DASHBOARD...")
    login_wait.until(
        EC.presence_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )
    print(f"[{elapsed()}] Login successful.")
    # Install the no-email guard only after login so authentication is not blocked.
    install_no_send_guard()

    # Open modal once from Leads and reuse across consecutive steps
    ensure_modal_open(force_leads=True)
    default_from = get_current_labeled_value("From") or FALLBACK_FROM
    default_to = get_current_labeled_value("To") or FALLBACK_TO

    # 1. FROM EMPTY (To, Subject, Text have value -> Send)
    ensure_modal_open()
    ok_from_1, note_from_1 = clear_input_value("From")
    ok_to_1, note_to_1 = set_input_value("To", default_to)
    ok_subj_1, note_subj_1 = pick_subject_if_empty()
    if not get_current_message_value().strip():
        set_message_value(SAMPLE_MESSAGE)

    run_step(
        "1. From Empty",
        "From",
        "From is empty; To, Subject, and Text have value -> Send.",
        expected_fields=["From"],
        editable_checks=[
            ("From", ok_from_1, note_from_1),
            ("To", ok_to_1, note_to_1),
            ("Subject", ok_subj_1, note_subj_1),
        ],
    )

    # 2. TO EMPTY (From, Subject, Text have value -> Send)
    ensure_modal_open()
    ok_from_2, note_from_2 = set_input_value("From", default_from)
    ok_to_2, note_to_2 = clear_input_value("To")
    ok_subj_2, note_subj_2 = pick_subject_if_empty()
    if not get_current_message_value().strip():
        set_message_value(SAMPLE_MESSAGE)

    run_step(
        "2. To Empty",
        "To",
        "To is empty; From, Subject, and Text have value -> Send.",
        expected_fields=["To"],
        editable_checks=[
            ("From", ok_from_2, note_from_2),
            ("To", ok_to_2, note_to_2),
            ("Subject", ok_subj_2, note_subj_2),
        ],
    )

    # 3. TEXT EMPTY (From, To, Subject have value -> Send)
    ensure_modal_open()
    ok_from_3, note_from_3 = set_input_value("From", default_from)
    ok_to_3, note_to_3 = set_input_value("To", default_to)
    ok_subj_3, note_subj_3 = pick_subject_if_empty()
    ok_msg_3, note_msg_3 = set_message_value("")

    run_step(
        "3. Text Empty",
        "Text",
        "Text is empty; From, To, and Subject have value -> Send.",
        expected_fields=["Text"],
        editable_checks=[
            ("From", ok_from_3, note_from_3),
            ("To", ok_to_3, note_to_3),
            ("Subject", ok_subj_3, note_subj_3),
            ("Text", ok_msg_3, note_msg_3),
        ],
    )

    # 4. SUBJECT EMPTY

    print("\n[TEST 4] Exiting previous email form...")

    if not exit_email_modal():
        raise Exception("Test 4: Previous email form did not close.")

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )

    print("[PAGE] Returned to Leads page.")
    print("[TEST 4] Opening a NEW email form...")

    open_email_modal_from_leads()

    print("[FORM OPENED] Test 4 email form ready.")

    # Verify Subject is empty without clicking it.
    subject_empty_4 = is_subject_empty()
    print("[CHECK] Subject empty:", subject_empty_4)

    if not subject_empty_4:
        raise Exception(
            "Test 4: Subject is not empty in the new email form. "
            f"Current value: {get_subject_value()}"
        )

    ok_from_4, note_from_4 = set_input_value("From", default_from)
    ok_to_4, note_to_4 = set_input_value("To", default_to)
    ok_msg_4, note_msg_4 = set_message_value(SAMPLE_MESSAGE)

    run_step(
        "4. Subject Empty",
        "Subject",
        "Subject empty; From, To, and Text filled -> Send.",
        expected_fields=["required"],
        editable_checks=[
            ("Subject", subject_empty_4, "Subject is empty"),
            ("From", ok_from_4, note_from_4),
            ("To", ok_to_4, note_to_4),
            ("Text", ok_msg_4, note_msg_4),
        ],
    )

    try:
        driver.save_screenshot("test4_subject_empty.png")
    except Exception:
        pass

    # 5. ALL FIELDS EMPTY (From, To, Subject, Text)

    print("\n[TEST 5] Exiting Test 4 email form...")

    if not exit_email_modal():
        raise Exception("Test 5: Previous email form did not close.")

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )

    print("[PAGE] Returned to Leads page.")
    print("\n[TEST 5] Opening a completely NEW email form...")

    open_email_modal_from_leads()

    print("[FORM OPENED] New email form ready for Test 5.")

    # Confirm Subject is really empty (no click, so no value gets selected).
    subject_empty_5 = is_subject_empty()
    print("[CHECK] Subject empty:", subject_empty_5)

    ok_from_5, note_from_5 = clear_input_value("From")
    ok_to_5, note_to_5 = clear_input_value("To")
    ok_msg_5, note_msg_5 = set_message_value("")

    print("[INPUT] Subject: EMPTY")
    print("[INPUT] From: EMPTY")
    print("[INPUT] To: EMPTY")
    print("[INPUT] Text: EMPTY")

    run_step(
        "5. All Fields Empty",
        "From, To, Subject, and Text",
        "New email form opened; From, To, Subject, and Text all empty -> Send.",
        expected_fields=["From", "To", "Subject", "Text"],
        editable_checks=[
            ("Subject", subject_empty_5, f"Subject not empty: {get_subject_value()!r}"),
            ("From", ok_from_5, note_from_5),
            ("To", ok_to_5, note_to_5),
            ("Text", ok_msg_5, note_msg_5),
        ],
    )

    try:
        driver.save_screenshot("test5_all_fields_empty.png")
    except Exception:
        pass

except TimeoutException:
    crashed = True
    print(f"\n[{elapsed()}] SCENARIO 6: TEST FAILED - Timeout waiting for element.")
    if is_driver_alive():
        try:
            print("Current URL:", driver.current_url)
            driver.save_screenshot("scenario6_timeout_error.png")
        except Exception:
            pass

except Exception as error:
    crashed = True
    print(f"\n[{elapsed()}] SCENARIO 6: TEST FAILED - {type(error).__name__}: {error}")
    if is_driver_alive():
        try:
            print("Current URL:", driver.current_url)
            driver.save_screenshot("scenario6_error.png")
        except Exception:
            pass

finally:
    finish_report()
    try:
        input("\nPress Enter to close the browser...")
    except EOFError:
        pass
    if is_driver_alive():
        try:
            driver.quit()
        except Exception:
            pass