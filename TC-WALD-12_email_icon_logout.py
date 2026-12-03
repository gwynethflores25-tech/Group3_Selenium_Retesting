import csv
import time
from collections import Counter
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
# TC 12 - SCENARIO 5: SEND AN EMAIL 
# ==========================================

TEST_ID = "TC_WALD_12"

EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"
LEAD_NAME = "Steel Supplies"
WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# Set to the exact Subject you add in your templates (or leave "" to pick the first available)
TARGET_SUBJECT = "Bulk Steel Supply & Priority Delivery Offer"


LOGIN_TIMEOUT = 120      # seconds to wait for the login form and for the dashboard
PAGE_LOAD_TIMEOUT = 120  # seconds to wait for the first page load

# ==========================================
# TEST RECEIPT HELPERS
# ==========================================

CHECK_NAMES = [
    "Login",
    "Sent Emails Baseline",
    "Leads Page",
    "Search Lead",
    "Email Modal",
    "Subject Template",
    "Send Email",
    "New Sent Email Found",
    "Sent Email Content",
]

results = []


def record(name, status, detail=""):
    results.append((name, status, detail))
    print(f"[{status.upper()}] {name}" + (f" - {detail}" if detail else ""))


def run_check(name, action):
    try:
        action()
        record(name, "Passed")
        return True
    except Exception as error:
        reason = type(error).__name__
        message = str(error).strip().splitlines()[0] if str(error).strip() else ""
        record(name, "Failed", f"{reason}: {message}" if message else reason)
        try:
            driver.save_screenshot("tc12_scenario5_error.png")
        except Exception:
            pass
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
options.add_argument("--force-device-scale-factor=1")
options.page_load_strategy = "eager"

driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
wait = WebDriverWait(driver, 30)
short_wait = WebDriverWait(driver, 8)
login_wait = WebDriverWait(driver, LOGIN_TIMEOUT)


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


def get_email_modal():
    headings = driver.find_elements(
        By.XPATH, "//*[normalize-space()='Send An Email']"
    )
    for heading in reversed(headings):
        try:
            if not heading.is_displayed():
                continue
            for candidate in reversed(heading.find_elements(By.XPATH, "./ancestor::*")):
                try:
                    if (
                        candidate.is_displayed()
                        and candidate.find_elements(
                            By.XPATH, ".//button[normalize-space()='Send']"
                        )
                        and candidate.find_elements(By.TAG_NAME, "textarea")
                    ):
                        return candidate
                except StaleElementReferenceException:
                    continue
        except StaleElementReferenceException:
            continue
    return None


def get_labeled_value(modal_el, label_name):
    labels = modal_el.find_elements(
        By.XPATH, f".//label[normalize-space()={xpath_literal(label_name)}]"
    )
    for lbl in labels:
        field_id = lbl.get_attribute("for")
        if field_id:
            try:
                return (
                    modal_el.find_element(By.ID, field_id).get_attribute("value") or ""
                ).strip()
            except Exception:
                pass
        try:
            parent = lbl.find_element(
                By.XPATH, "./ancestor::div[contains(@class,'MuiFormControl-root')][1]"
            )
            inputs = parent.find_elements(By.XPATH, ".//input | .//textarea")
            if inputs:
                return (inputs[0].get_attribute("value") or "").strip()
        except Exception:
            pass
    return ""


def get_subject_dropdown(modal_el):
    labels = modal_el.find_elements(By.XPATH, ".//*[normalize-space()='Subject']")
    for lbl in labels:
        try:
            parent = lbl.find_element(
                By.XPATH, "./ancestor::div[contains(@class,'MuiFormControl-root')][1]"
            )
            combos = parent.find_elements(
                By.XPATH, ".//*[@role='combobox' or @aria-haspopup='listbox']"
            )
            if combos:
                return combos[0]
        except Exception:
            pass
    combos = modal_el.find_elements(
        By.XPATH, ".//*[@role='combobox' or @aria-haspopup='listbox']"
    )
    if combos:
        return combos[0]
    raise Exception("Subject dropdown not found in Send An Email modal.")


def select_template_subject(preferred_subject=""):
    def _select():
        wait_for_backdrop_clear(timeout=3)
        modal_el = get_email_modal()
        if modal_el is None:
            raise Exception("Send An Email modal is not open.")

        dropdown = get_subject_dropdown(modal_el)
        safe_click(dropdown)

        short_wait.until(
            lambda d: any(
                o.is_displayed()
                for o in d.find_elements(By.XPATH, "//*[@role='option']")
            )
        )

        options_list = driver.find_elements(By.XPATH, "//*[@role='option']")
        preferred_lower = (preferred_subject or "").strip().lower()
        exact_match = None
        fallback_match = None
        chosen_text = ""

        for opt in options_list:
            try:
                if not opt.is_displayed():
                    continue
                txt = opt.text.strip()
                data_val = (opt.get_attribute("data-value") or "").strip().lower()
                if (
                    not txt
                    or txt.lower() in ["none", "select", "select subject"]
                    or data_val in ["", "none", "null"]
                ):
                    continue

                if preferred_lower and txt.lower() == preferred_lower:
                    exact_match = opt
                    chosen_text = txt
                    break

                if fallback_match is None:
                    fallback_match = opt
                    chosen_text = txt
            except StaleElementReferenceException:
                continue

        chosen = exact_match or fallback_match
        if chosen is None:
            raise Exception("No available non-empty Subject template option found.")

        safe_click(chosen)
        return chosen_text

    return retry_transient(_select)


def get_message_textarea(modal_el):
    fields = modal_el.find_elements(By.XPATH, ".//textarea[@name='text']")
    if fields:
        return fields[0]
    fields = modal_el.find_elements(By.TAG_NAME, "textarea")
    if fields:
        return fields[0]
    raise Exception("Email body textarea not found.")


def set_search_query(query):
    def _search():
        wait_for_backdrop_clear(timeout=3)
        search_box = wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, 'input[placeholder*="Search" i]')
            )
        )
        try:
            safe_click(search_box)
            search_box.clear()
            search_box.send_keys(Keys.CONTROL, "a")
            search_box.send_keys(Keys.BACKSPACE)
            if query:
                search_box.send_keys(query)
        except (ElementClickInterceptedException, ElementNotInteractableException):
            _set_dom_value_js(search_box, query or "")

    retry_transient(_search)


def clear_search():
    def _clear():
        wait_for_backdrop_clear(timeout=3)
        search_boxes = driver.find_elements(By.CSS_SELECTOR, 'input[placeholder*="Search" i]')
        if search_boxes:
            box = search_boxes[0]
            try:
                safe_click(box)
                box.clear()
                box.send_keys(Keys.CONTROL, "a")
                box.send_keys(Keys.BACKSPACE)
            except Exception:
                _set_dom_value_js(box, "")
    try:
        retry_transient(_clear)
    except Exception:
        pass


def wait_for_send_outcome(timeout=12):
    phrases = ["email sent", "successfully sent", "sent successfully"]

    def _outcome(d):
        try:
            if get_email_modal() is None:
                return "modal_closed"
            for el in d.find_elements(
                By.XPATH,
                "//*[@role='alert'] | //*[contains(@class,'MuiSnackbar-root')] | //*[contains(@class,'MuiAlert-root')]",
            ):
                try:
                    if el.is_displayed():
                        txt = (el.text or "").strip()
                        if txt and any(p in txt.lower() for p in phrases):
                            return f"toast:{txt}"
                except StaleElementReferenceException:
                    continue
            body_txt = (d.find_element(By.TAG_NAME, "body").text or "").lower()
            if any(p in body_txt for p in phrases):
                return "text_detected"
        except Exception:
            pass
        return False

    try:
        return WebDriverWait(driver, timeout).until(_outcome)
    except TimeoutException:
        return "proceeding"


def open_email_section_only():
    def _click_agent_emails():
        wait_for_backdrop_clear(timeout=3)
        candidates = driver.find_elements(
            By.CSS_SELECTOR,
            'a[href="/AgentEmails"], a.ps-menu-button[href*="/AgentEmails"]',
        )
        target = None
        for el in candidates:
            try:
                if el.is_displayed() and el.is_enabled():
                    target = el
                    break
            except StaleElementReferenceException:
                continue

        if target is None:
            icons = driver.find_elements(
                By.CSS_SELECTOR, 'svg[data-testid="MarkEmailReadIcon"]'
            )
            for svg in icons:
                try:
                    link = svg.find_element(By.XPATH, "./ancestor::a[1]")
                    if link.is_displayed() and link.is_enabled():
                        target = link
                        break
                except Exception:
                    continue

        if target is None:
            raise Exception("Emails navigation link (/AgentEmails) not found.")

        safe_click(target)

    retry_transient(_click_agent_emails)
    wait_for_backdrop_clear(timeout=4)

    try:
        short_wait.until(
            lambda d: (
                "/AgentEmails" in d.current_url
                or len(d.find_elements(By.CSS_SELECTOR, 'input[placeholder*="Search" i]'))
                > 0
            )
        )
    except TimeoutException:
        pass
    time.sleep(0.8)


def get_row_eye_button(row):
    svgs = row.find_elements(
        By.CSS_SELECTOR,
        'svg[data-testid="VisibilityIcon"], svg[data-testid*="Visibility"], svg[data-testid*="Eye"]',
    )
    for svg in svgs:
        try:
            btn = svg.find_element(By.XPATH, "./ancestor::button[1]")
        except Exception:
            btn = svg
        if btn.is_displayed() and btn.is_enabled():
            return btn
    return None


def normalize_text(value):
    return " ".join((value or "").split()).strip().lower()


def snapshot_email_rows():
    snapshot = []
    rows = driver.find_elements(By.XPATH, "//*[@role='row'] | //tbody//tr")
    for r in rows:
        try:
            if not r.is_displayed():
                continue
            txt = normalize_text(r.text)
            if txt and get_row_eye_button(r) is not None:
                snapshot.append(txt)
        except StaleElementReferenceException:
            continue
    return snapshot


def find_new_sent_email_eye_button(baseline, search_query, expected_subject, expected_body):
    remaining = Counter(baseline)
    subj_prefix = normalize_text(expected_subject)[:30]
    body_prefix = normalize_text(expected_body)[:45]

    new_rows = []
    rows = driver.find_elements(By.XPATH, "//*[@role='row'] | //tbody//tr")
    for r in rows:
        try:
            if not r.is_displayed():
                continue
            txt = normalize_text(r.text)
            if not txt:
                continue
            btn = get_row_eye_button(r)
            if btn is None:
                continue
            if remaining[txt] > 0:
                remaining[txt] -= 1
                continue
            new_rows.append((txt, btn))
        except StaleElementReferenceException:
            continue

    for txt, btn in new_rows:
        if (subj_prefix and subj_prefix in txt) or (body_prefix and body_prefix in txt):
            return btn

    if len(new_rows) == 1:
        return new_rows[0][1]

    return None


def wait_for_new_sent_email(baseline, search_query, expected_subject, expected_body, timeout=25):
    end_time = time.time() + timeout
    while time.time() < end_time:
        try:
            # Search using the recipient email or subject after sending
            set_search_query(search_query)
            time.sleep(1)
        except Exception:
            pass
        btn = find_new_sent_email_eye_button(baseline, search_query, expected_subject, expected_body)
        if btn is not None:
            return btn
        time.sleep(1.5)
    return None


def verify_sent_email_preview(eye_btn, to_email, expected_subject, expected_body):
    retry_transient(lambda: safe_click(eye_btn))
    time.sleep(0.6)

    preview_elements = driver.find_elements(
        By.XPATH,
        "//*[@role='dialog'] | //*[contains(@class,'MuiModal-root')] | //*[contains(@class,'MuiDrawer-root')]",
    )
    preview_text = " ".join(
        (el.text or "").strip()
        for el in preview_elements
        if el.is_displayed() and (el.text or "").strip()
    )
    if not preview_text:
        preview_text = driver.find_element(By.TAG_NAME, "body").text or ""

    preview_l = preview_text.lower()
    subject_ok = expected_subject[:25].lower() in preview_l
    body_ok = expected_body[:40].lower() in preview_l
    recipient_ok = (not to_email) or (to_email.lower() in preview_l)

    if not (subject_ok or body_ok):
        raise Exception(
            "Eye preview opened, but neither the sent Subject nor sent Message matched."
        )

    return recipient_ok, subject_ok, body_ok


# ==========================================
# CHECK FUNCTIONS
# ==========================================

ctx = {}


def check_login():
    print("\n1. Opening application and logging in...")
    print(f"(Waiting up to {LOGIN_TIMEOUT}s in case the Render app is waking up)")
    driver.get(WEBSITE)

    try:
        email_field = login_wait.until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
        )
    except TimeoutException:
        raise Exception(
            f"Login form did not appear within {LOGIN_TIMEOUT}s "
            "(server may be down or still waking up)."
        )

    email_field.clear()
    email_field.send_keys(EMAIL)
    password_field = driver.find_element(By.CSS_SELECTOR, 'input[type="password"]')
    password_field.clear()
    password_field.send_keys(PASSWORD)
    driver.find_element(By.XPATH, "//button[normalize-space()='Log In']").click()

    try:
        login_wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[normalize-space()='DASHBOARD']")
            )
        )
    except TimeoutException:
        raise Exception(
            f"DASHBOARD did not appear within {LOGIN_TIMEOUT}s after clicking Log In "
            "(backend slow/down, wrong credentials, or the dashboard label changed)."
        )
    print("Login successful.")


def check_baseline():
    print("\n2. Recording existing emails on /AgentEmails before sending...")
    open_email_section_only()
    clear_search()
    time.sleep(1)
    ctx["baseline"] = snapshot_email_rows()
    print(f"Existing email rows: {len(ctx['baseline'])}")


def check_leads_page():
    print("\n3. Going to Leads...")
    wait_for_backdrop_clear(timeout=3)
    retry_transient(
        lambda: safe_click(
            wait.until(
                EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']"))
            )
        )
    )
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )


def check_search_lead():
    set_search_query(LEAD_NAME)
    target_row_xpath = (
        f"//*[@role='row' and .//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )
    ctx["target_row"] = wait.until(
        EC.visibility_of_element_located((By.XPATH, target_row_xpath))
    )


def check_email_modal():
    target_row = ctx["target_row"]

    def _open_email_from_row():
        email_btn = None
        for selector in [
            'svg[data-testid="AttachEmailIcon"]',
            'svg[data-testid*="Email"]',
            'button[aria-label*="email" i]',
            'button[title*="email" i]',
        ]:
            for el in target_row.find_elements(By.CSS_SELECTOR, selector):
                candidate = (
                    el.find_element(By.XPATH, "./ancestor::button[1]")
                    if el.tag_name.lower() == "svg"
                    else el
                )
                if candidate.is_displayed() and candidate.is_enabled():
                    email_btn = candidate
                    break
            if email_btn is not None:
                break
        if email_btn is None:
            raise Exception(f"Email icon not found for lead '{LEAD_NAME}'.")
        safe_click(email_btn)

    retry_transient(_open_email_from_row)
    ctx["modal"] = wait.until(lambda d: get_email_modal())

    print("\nChecking From/To...")
    from_val = get_labeled_value(ctx["modal"], "From")
    ctx["to_val"] = get_labeled_value(ctx["modal"], "To")
    print(f"From: {from_val!r} | To: {ctx['to_val']!r}")


def check_subject_template():
    print("\nSelecting Subject template...")
    ctx["selected_subject"] = select_template_subject(TARGET_SUBJECT)
    modal = wait.until(lambda d: get_email_modal())
    body_field = get_message_textarea(modal)
    short_wait.until(lambda d: bool((body_field.get_attribute("value") or "").strip()))
    ctx["final_body"] = body_field.get_attribute("value") or ""
    print(f"Subject: {ctx['selected_subject']!r}")
    print("Template body loaded without overwrite.")


def check_send_email():
    print("\n4. Clicking Send...")

    def _click_send():
        wait_for_backdrop_clear(timeout=3)
        cur_modal = get_email_modal()
        if cur_modal is None:
            raise Exception("Email modal not open when clicking Send.")
        send_btns = cur_modal.find_elements(
            By.XPATH, ".//button[@type='submit' or normalize-space()='Send']"
        )
        send_btn = next(
            (b for b in send_btns if b.is_displayed() and b.is_enabled()), None
        )
        if send_btn is None:
            raise Exception("Send button not clickable.")
        safe_click(send_btn)

    retry_transient(_click_send)
    outcome = wait_for_send_outcome(timeout=12)
    print("Send outcome:", outcome)
    if outcome == "proceeding":
        raise Exception("No send confirmation: the Send An Email modal is still open.")


def check_new_sent_email_found():
    print(
        f"\n5. Navigating to /AgentEmails, searching for the sent email "
        f"to {ctx['to_val']!r}..."
    )
    open_email_section_only()
    # Search for the recipient email or subject to locate the newly sent email row
    search_term = ctx["to_val"] if ctx["to_val"] else ctx["selected_subject"]
    ctx["eye_btn"] = wait_for_new_sent_email(
        ctx["baseline"], search_term, ctx["selected_subject"], ctx["final_body"]
    )
    if ctx["eye_btn"] is None:
        raise Exception(
            f"No new email row appeared after searching for {search_term!r}."
        )


def check_sent_email_content():
    rec_ok, subj_ok, body_ok = verify_sent_email_preview(
        ctx["eye_btn"], ctx["to_val"], ctx["selected_subject"], ctx["final_body"]
    )
    print(
        f"Sent email verified -> Recipient: {rec_ok}, Subject: {subj_ok}, Body: {body_ok}"
    )


# ==========================================
# MAIN TEST EXECUTION
# ==========================================

steps = [
    ("Login", check_login),
    ("Sent Emails Baseline", check_baseline),
    ("Leads Page", check_leads_page),
    ("Search Lead", check_search_lead),
    ("Email Modal", check_email_modal),
    ("Subject Template", check_subject_template),
    ("Send Email", check_send_email),
    ("New Sent Email Found", check_new_sent_email_found),
    ("Sent Email Content", check_sent_email_content),
]

try:
    print("\n==========================================")
    print("TC 12 - SCENARIO 5: SEND AN EMAIL (TEMPLATE)")
    print("==========================================")
    for step_name, step_action in steps:
        if not run_check(step_name, step_action):
            print("Current URL:", driver.current_url)
            break
finally:
    print_receipt(started_at)
    input("\nPress Enter to close the browser...")
    driver.quit()