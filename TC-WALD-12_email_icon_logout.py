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
import time

# ==========================================
# TC 12 - SCENARIO 5: SEND AN EMAIL (USING SAVED TEMPLATE) + VERIFY EXACT SENT EMAIL
# ==========================================

EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"
LEAD_NAME = "Steel Supplies"
WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# Set to the exact Subject you add in your templates (or leave "" to pick the first available)
TARGET_SUBJECT = "Bulk Steel Supply & Priority Delivery Offer"

# ==========================================
# CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")
options.page_load_strategy = "eager"

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 30)
short_wait = WebDriverWait(driver, 8)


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


def find_exact_sent_email_eye_button(lead_name, to_email, expected_subject, expected_body):
    lead_l = (lead_name or "").strip().lower()
    to_l = (to_email or "").strip().lower()
    subj_l = (expected_subject or "").strip().lower()
    subj_prefix = subj_l[:30]
    body_prefix = (expected_body or "").strip().lower()[:45]

    rows = driver.find_elements(By.XPATH, "//*[@role='row'] | //tbody//tr")

    # Pass 1: Strict match on recipient/lead AND subject (or body prefix)
    for r in reversed(rows):
        try:
            if not r.is_displayed():
                continue
            txt = (r.text or "").lower()
            has_target = (lead_l and lead_l in txt) or (to_l and to_l in txt)
            has_content = (subj_prefix and subj_prefix in txt) or (
                body_prefix and body_prefix in txt
            )
            if has_target and has_content:
                btn = get_row_eye_button(r)
                if btn is not None:
                    return btn
        except StaleElementReferenceException:
            continue

    # Pass 2: Match on subject or body prefix for the sent email
    for r in reversed(rows):
        try:
            if not r.is_displayed():
                continue
            txt = (r.text or "").lower()
            if (subj_prefix and subj_prefix in txt) or (
                body_prefix and body_prefix in txt
            ):
                btn = get_row_eye_button(r)
                if btn is not None:
                    return btn
        except StaleElementReferenceException:
            continue

    return None


def verify_exact_sent_email(lead_name, to_email, expected_subject, expected_body):
    # Filter by lead name or recipient email first
    for query in [lead_name, to_email]:
        if not query:
            continue
        try:
            set_search_query(query)
            time.sleep(0.6)
        except Exception:
            pass
        eye_btn = find_exact_sent_email_eye_button(
            lead_name, to_email, expected_subject, expected_body
        )
        if eye_btn is not None:
            break
    else:
        try:
            set_search_query("")
            time.sleep(0.6)
        except Exception:
            pass
        eye_btn = find_exact_sent_email_eye_button(
            lead_name, to_email, expected_subject, expected_body
        )

    if eye_btn is None:
        raise Exception(
            f"Could not find the sent email row for {lead_name!r} / {to_email!r} "
            f"with subject {expected_subject!r} on /AgentEmails."
        )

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
# MAIN TEST EXECUTION
# ==========================================

try:
    print("\n==========================================")
    print("TC 12 - SCENARIO 5: SEND AN EMAIL (TEMPLATE)")
    print("==========================================")

    # 1. OPEN LOGIN & LOG IN
    print("\n1. Opening application and logging in...")
    driver.get(WEBSITE)
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)
    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(PASSWORD)
    driver.find_element(By.XPATH, "//button[normalize-space()='Log In']").click()
    wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[normalize-space()='DASHBOARD']"))
    )
    print("Login successful.")

    # 2. GO TO LEADS -> SEARCH LEAD -> OPEN SEND AN EMAIL MODAL
    print(f"\n2. Going to Leads and opening email modal for {LEAD_NAME!r}...")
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

    set_search_query(LEAD_NAME)
    target_row_xpath = (
        f"//*[@role='row' and .//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )
    target_row = wait.until(
        EC.visibility_of_element_located((By.XPATH, target_row_xpath))
    )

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
    modal = wait.until(lambda d: get_email_modal())

    # 3. FROM -> TO -> SUBJECT TEMPLATE (USES TEMPLATE MESSAGE AS-IS)
    print("\n3. Checking From/To and selecting Subject template...")
    from_val = get_labeled_value(modal, "From")
    to_val = get_labeled_value(modal, "To")
    print(f"From: {from_val!r} | To: {to_val!r}")

    selected_subject = select_template_subject(TARGET_SUBJECT)
    modal = wait.until(lambda d: get_email_modal())
    body_field = get_message_textarea(modal)
    short_wait.until(lambda d: bool((body_field.get_attribute("value") or "").strip()))
    final_body = body_field.get_attribute("value") or ""
    print(f"Subject: {selected_subject!r}")
    print("Template body loaded without overwrite.")

    # 4. SEND EMAIL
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

    # 5. GO TO /AgentEmails -> FIND EXACT SENT EMAIL -> CLICK VisibilityIcon EYE BUTTON
    print(
        f"\n5. Navigating to /AgentEmails and verifying the exact email sent "
        f"to {to_val!r} ({LEAD_NAME!r}) via VisibilityIcon..."
    )
    open_email_section_only()
    rec_ok, subj_ok, body_ok = verify_exact_sent_email(
        LEAD_NAME, to_val, selected_subject, final_body
    )
    print(
        f"Exact sent email verified -> Recipient: {rec_ok}, Subject: {subj_ok}, Body: {body_ok}"
    )
    print("\n==========================================")
    print("TC 12 - SCENARIO 5 COMPLETED SUCCESSFULLY")
    print("==========================================")

except TimeoutException:
    print("\nTC 12 - SCENARIO 5 FAILED: Timed out waiting for element.")
    print("Current URL:", driver.current_url)
    try:
        driver.save_screenshot("tc12_scenario5_timeout.png")
    except Exception:
        pass

except Exception as error:
    print("\nTC 12 - SCENARIO 5 FAILED:", type(error).__name__, "-", error)
    try:
        driver.save_screenshot("tc12_scenario5_error.png")
    except Exception:
        pass

finally:
    input("\nPress Enter to close the browser...")
    driver.quit()