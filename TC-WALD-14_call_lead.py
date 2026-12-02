import os
import re
import csv
import sys
import time
import shutil
import subprocess
from datetime import datetime
from urllib.parse import unquote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException
)

# ==========================================
# TC-WALD-14: CALL BUTTON (MICROSIP)
# ==========================================

# TEST ACCOUNT
EMAIL = os.getenv(
    "TEST_EMAIL",
    "delacruzjohncarlo313@gmail.com"
)

PASSWORD = os.getenv(
    "TEST_PASSWORD",
    "ABCabc123!"
)

# TEST DATA
LEAD_NAME = "Steel Supplies"
TARGET_PHONE = "61269310073"

# WEBSITE
WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

# MICROSIP SETTINGS
MICROSIP_WAIT_SECONDS = 25
MATCH_DIGITS = 9

# False: if MicroSIP opens but has NO SIP account, the step passes because the
#        web app correctly handed the number to MicroSIP (callto link verified
#        in Step 5, MicroSIP launched). The result says so explicitly.
# True : strict mode. MicroSIP must actually display the number, which needs a
#        SIP account configured in MicroSIP (Menu > Add account).
REQUIRE_SIP_ACCOUNT = True

# MICROSIP ACCOUNT BACKUP / AUTO-RESTORE
# Export your working settings once from MicroSIP (arrow at top right >
# Export/Import > Export), save the file as "microsip_backup.ini" in the SAME
# folder as this script (or set MICROSIP_BACKUP_INI to its full path).
# Before each run, if MicroSIP has no saved account, the script restores it.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

MICROSIP_BACKUP_INI = os.getenv(
    "MICROSIP_BACKUP_INI",
    os.path.join(SCRIPT_DIR, "microsip_backup.ini")
)

# Where MicroSIP keeps its settings (installed version). For a portable copy
# set MICROSIP_INI to the microsip.ini next to MicroSIP.exe.
MICROSIP_INI = os.getenv(
    "MICROSIP_INI",
    os.path.join(os.getenv("APPDATA", ""), "MicroSIP", "microsip.ini")
)

SCENARIO_NAME = "TC-WALD-14 - Call Lead"

results = []
state = {}
run_start = time.perf_counter()

# ==========================================
# CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)

wait = WebDriverWait(driver, 60)

# ==========================================
# HELPER FUNCTIONS
# ==========================================


def elapsed():
    return f"{time.perf_counter() - run_start:.1f}s"


def digits_only(value):
    return re.sub(r"\D", "", value or "")


def xpath_literal(value):

    if "'" not in value:
        return f"'{value}'"

    if '"' not in value:
        return f'"{value}"'

    parts = value.split("'")

    return "concat(" + ", \"'\", ".join(
        f"'{part}'" for part in parts
    ) + ")"


def is_logged_out():

    try:
        return bool(
            driver.find_elements(
                By.CSS_SELECTOR,
                'input[type="email"]'
            )
        )

    except WebDriverException:
        return False


# ==========================================
# MICROSIP HELPERS
# ==========================================

try:
    from pywinauto import Desktop
except ImportError:
    Desktop = None

NO_ACCOUNT_TEXT = "account or credentials not found"


def get_microsip_windows():
    if Desktop is None:
        return []
    try:
        windows = Desktop(backend="uia").windows()
        matched = []
        for window in windows:
            try:
                title = (window.window_text() or "").lower()
                if (
                    title.startswith("microsip")
                    and not any(b in title for b in ("chrome", "firefox", "edge"))
                ):
                    matched.append(window)
            except Exception:
                continue
        return matched
    except Exception as e:
        print(f"Debug: Error querying Desktop windows: {e}")
        return []


def read_microsip_texts():
    windows = get_microsip_windows()
    if not windows:
        return []

    texts = []
    for window in windows:
        try:
            title_text = window.window_text()
            if title_text:
                texts.append(("WindowTitle", title_text))
        except Exception:
            pass

        for control_type in ("Edit", "ComboBox", "Text", "Button", "Pane", "Document"):
            try:
                controls = window.descendants(control_type=control_type)
            except Exception:
                continue

            for control in controls:
                val = ""
                for attr in ("window_text", "get_value", "texts"):
                    try:
                        res = getattr(control, attr)()
                        if isinstance(res, (list, tuple)):
                            res = " ".join(str(r) for r in res if r)
                        if res:
                            val = str(res).strip()
                            break
                    except Exception:
                        continue
                if val:
                    texts.append((control_type, val))

    return texts


def dismiss_microsip_message():
    """Click OK on MicroSIP's 'account not found' message (best effort)."""
    for window in get_microsip_windows():
        try:
            buttons = window.descendants(control_type="Button")
        except Exception:
            continue
        for button in buttons:
            try:
                if (button.window_text() or "").strip().lower() == "ok":
                    button.click_input()
                    print("MicroSIP message dismissed (OK clicked).")
                    return True
            except Exception:
                continue
    return False


def try_accept_chrome_prompt():
    """Accept Chrome's 'Open MicroSIP?' protocol prompt (best effort)."""
    if Desktop is None:
        return False
    try:
        windows = Desktop(backend="uia").windows()
    except Exception:
        return False

    for window in windows:
        try:
            title = (window.window_text() or "").lower()
        except Exception:
            continue

        # The prompt lives in the Chrome window or its own small dialog.
        # Skip MicroSIP itself and unrelated windows to keep this fast.
        if "microsip" in title:
            continue
        if not ("chrome" in title or "sortr" in title or "open" in title or "launch" in title):
            continue

        try:
            buttons = window.descendants(control_type="Button")
        except Exception:
            continue

        for button in buttons:
            try:
                button_title = (button.window_text() or "").strip().lower()
                if (
                    ("open" in button_title and "microsip" in button_title)
                    or button_title == "open microsip"
                    or button_title == "allow"
                    or "launch application" in button_title
                ):
                    button.click_input()
                    print("External application protocol prompt accepted:", button_title)
                    return True
            except Exception:
                continue
    return False


def ensure_microsip_account():
    """
    Restore the MicroSIP account from the backup file if the current settings
    have none. Never raises; prints what it did.
    """
    print("\nChecking MicroSIP account...")

    try:
        current = ""
        if os.path.isfile(MICROSIP_INI):
            with open(MICROSIP_INI, "r", encoding="utf-8", errors="ignore") as f:
                current = f.read()

        if re.search(r"(?im)^\[Account\d+\]", current):
            print("MicroSIP already has a saved account. No restore needed.")
            return

        if not os.path.isfile(MICROSIP_BACKUP_INI):
            print(
                "WARNING: MicroSIP has no saved account and no backup was "
                f"found at: {MICROSIP_BACKUP_INI}\n"
                "Export your settings from MicroSIP (arrow at top right > "
                "Export/Import > Export) and save them there."
            )
            return

        if not MICROSIP_INI:
            print("WARNING: Could not work out where MicroSIP keeps its settings.")
            return

        # MicroSIP rewrites its settings when it exits, so close it first.
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/IM", "MicroSIP.exe"],
                capture_output=True
            )
            time.sleep(1.5)

        os.makedirs(os.path.dirname(MICROSIP_INI), exist_ok=True)

        if os.path.isfile(MICROSIP_INI):
            shutil.copy2(MICROSIP_INI, MICROSIP_INI + ".bak")

        shutil.copy2(MICROSIP_BACKUP_INI, MICROSIP_INI)

        print(
            "MicroSIP account restored from backup: "
            f"{MICROSIP_BACKUP_INI}"
        )

    except Exception as error:
        print(
            "WARNING: Could not restore the MicroSIP account:",
            type(error).__name__, str(error)
        )


# ==========================================
# FIND CALL BUTTON
# ==========================================

CALL_SELECTORS = (
    'a[aria-label="Call lead with MicroSIP"]',
    'a[href^="callto:" i]',
    'a[href^="tel:" i]',
    'a[href^="sip:" i]',
    'a[aria-label*="call" i]',
    'button[aria-label*="call" i]',
    '[title*="call" i]',
)

ICON_SELECTORS = (
    'svg[data-testid="CallIcon"]',
    'svg[data-testid*="Call" i]',
    'svg[data-testid*="Phone" i]',
)


def _first_clickable(scope):
    """Search one element (row or page) for a Call link/button."""
    for selector in CALL_SELECTORS:
        try:
            for element in scope.find_elements(By.CSS_SELECTOR, selector):
                if element.is_displayed():
                    return element
        except WebDriverException:
            continue

    for selector in ICON_SELECTORS:
        try:
            icons = scope.find_elements(By.CSS_SELECTOR, selector)
        except WebDriverException:
            continue
        for icon in icons:
            for xpath in ("./ancestor::a[1]", "./ancestor::button[1]"):
                try:
                    for element in icon.find_elements(By.XPATH, xpath):
                        if element.is_displayed():
                            return element
                except WebDriverException:
                    continue
    return None


def find_call_control(row):
    """
    Look in the lead row first, then in every row for that lead (data grids
    often render pinned action columns in a separate row element), then fall
    back to any link on the page that carries the target number.
    """
    # 1) the row we already have
    found = _first_clickable(row)
    if found is not None:
        return found

    # 2) hover the row (some UIs reveal action icons on hover)
    try:
        ActionChains(driver).move_to_element(row).perform()
        time.sleep(0.5)
        found = _first_clickable(row)
        if found is not None:
            return found
    except WebDriverException:
        pass

    # 3) every row element that belongs to this lead
    try:
        for other in driver.find_elements(By.XPATH, state["row_xpath"]):
            found = _first_clickable(other)
            if found is not None:
                return found
    except WebDriverException:
        pass

    # 4) any call link on the page containing the target number
    try:
        for link in driver.find_elements(
            By.CSS_SELECTOR,
            'a[href^="callto:" i], a[href^="tel:" i], a[href^="sip:" i]'
        ):
            href = unquote(link.get_attribute("href") or "")
            if digits_only(TARGET_PHONE) in digits_only(href):
                return link
    except WebDriverException:
        pass

    return None


def describe_row(row):
    """Diagnostic text for a failed lookup."""
    try:
        html = driver.execute_script(
            "return arguments[0].outerHTML;", row
        ) or ""
    except WebDriverException:
        html = ""

    try:
        hrefs = [
            (a.get_attribute("href") or "")
            for a in driver.find_elements(By.CSS_SELECTOR, "a[href]")
        ]
        hrefs = [h for h in hrefs if re.match(r"(?i)(callto|tel|sip):", h)]
    except WebDriverException:
        hrefs = []

    return (
        f"Row text: {row.text.replace(chr(10), ' | ')!r}. "
        f"Call-type links on page: {hrefs or 'none'}. "
        f"Row HTML (first 800 chars): {html[:800]}"
    )


# ==========================================
# REPORT FUNCTIONS
# ==========================================

def run_step(
    step_name,
    field_label,
    description,
    action
):

    print(f"\n[{elapsed()}] === {step_name} ===")
    print(description)

    try:

        ok, actual = action()

        status = (
            "PASS" if ok is True else "FAIL"
        )

    except TimeoutException:

        status = "FAIL"

        actual = (
            "A required element did not appear in time."
        )

    except Exception as error:

        status = "FAIL"

        actual = (
            f"{type(error).__name__}: {error}"
        )

    receipt = (
        f"{'Passed' if status == 'PASS' else 'Failed'}: "
        f"{field_label}"
    )

    results.append({

        "Test Scenario": SCENARIO_NAME,
        "Step": step_name,
        "Receipt": receipt,
        "Description": description,
        "Actual Result": actual,
        "Status": status

    })

    print("Receipt:", receipt)
    print("Status:", status)
    print("Actual Result:", actual)

    return status == "PASS"


def print_report():

    print("\n==========================================")
    print("TEST RECEIPTS")
    print("==========================================")

    for item in results:
        print(item["Receipt"])

    filename = (
        "TC_WALD_14_Report_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".csv"
    )

    with open(
        filename,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as csvfile:

        writer = csv.DictWriter(
            csvfile,
            fieldnames=[
                "Test Scenario",
                "Step",
                "Receipt",
                "Description",
                "Actual Result",
                "Status"
            ]
        )

        writer.writeheader()
        writer.writerows(results)

    passed = sum(
        1 for item in results
        if item["Status"] == "PASS"
    )

    failed = sum(
        1 for item in results
        if item["Status"] == "FAIL"
    )

    skipped = max(
        0,
        len(STEPS) - len(results)
    )

    overall = (
        "PASSED"
        if passed == len(STEPS)
        and failed == 0
        and skipped == 0
        else "FAILED"
    )

    print("\n==========================================")
    print("COMPLETED IN:", elapsed())
    print("==========================================")
    print("Total Checks:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Skipped:", skipped)
    print("CSV Report:", filename)
    print("==========================================")
    print("OVERALL RESULT:", overall)
    print("==========================================")

    return overall


# ==========================================
# STEP 1: LOGIN
# ==========================================

def do_login():

    email_field = wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, 'input[type="email"]')
        )
    )

    email_field.send_keys(EMAIL)

    password_field = wait.until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, 'input[type="password"]')
        )
    )

    password_field.send_keys(PASSWORD)

    login_button = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[normalize-space()='Log In']"
            )
        )
    )

    login_button.click()

    wait.until(
        EC.visibility_of_element_located(
            (
                By.XPATH,
                "//*[normalize-space()='DASHBOARD']"
            )
        )
    )

    return True, (
        "Login successful, Dashboard displayed."
    )


# ==========================================
# STEP 2: OPEN LEADS
# ==========================================

def open_leads_page():

    leads_link = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//*[normalize-space()='Leads']"
            )
        )
    )

    leads_link.click()

    wait.until(
        EC.visibility_of_element_located(
            (
                By.XPATH,
                "//*[normalize-space()='ASSIGNED LEADS' "
                "or normalize-space()='LEADS']"
            )
        )
    )

    return True, (
        "Assigned Leads list displays."
    )


# ==========================================
# STEP 3: SEARCH LEAD
# ==========================================

def search_lead():

    search_box = wait.until(
        EC.visibility_of_element_located(
            (
                By.CSS_SELECTOR,
                'input[placeholder="Search"]'
            )
        )
    )

    search_box.click()

    search_box.send_keys(
        Keys.CONTROL,
        "a"
    )

    search_box.send_keys(
        Keys.BACKSPACE
    )

    search_box.send_keys(LEAD_NAME)

    state["row_xpath"] = (
        f"//*[@role='row' and "
        f".//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, state["row_xpath"])
        )
    )

    return True, (
        f"Lead '{LEAD_NAME}' found in the list."
    )


# ==========================================
# STEP 4: VERIFY PHONE NUMBER
# ==========================================

def verify_phone_in_row():

    row = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, state["row_xpath"])
        )
    )

    row_text = row.text

    if digits_only(TARGET_PHONE) in digits_only(row_text):

        return True, (
            f"Lead row shows the target phone: {TARGET_PHONE}"
        )

    return False, (
        "Target phone not found in row: "
        + row_text.replace("\n", " | ")
    )


# ==========================================
# STEP 5: CLICK CALL BUTTON
# ==========================================

def click_call_button():

    row = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, state["row_xpath"])
        )
    )

    call_link = None
    for _ in range(8):
        try:
            row = driver.find_element(By.XPATH, state["row_xpath"])
        except WebDriverException:
            pass
        call_link = find_call_control(row)
        if call_link is not None:
            break
        time.sleep(1)

    if call_link is None:

        return False, (
            "MicroSIP Call link was not found in the target lead row. "
            + describe_row(row)
        )

    call_href = (
        call_link.get_attribute("href") or ""
    ).strip()

    state["href"] = call_href

    print("Call link located.")
    print("Call link:", call_href or "No href found.")

    if not call_href:

        return False, (
            "The Call link has no href attribute."
        )

    decoded_href = unquote(call_href)

    if not decoded_href.lower().startswith("callto:"):

        return False, (
            "The call link does not use the callto protocol. "
            f"Received: {call_href}"
        )

    link_number = digits_only(decoded_href)

    if digits_only(TARGET_PHONE) not in link_number:

        return False, (
            "The call link does not match the target number. "
            f"Expected: {TARGET_PHONE}. "
            f"Received: {link_number}"
        )

    print("Phone number verified.")
    print("Target number:", TARGET_PHONE)

    driver.execute_script(
        "arguments[0].scrollIntoView("
        "{block: 'center', inline: 'center'});",
        call_link
    )

    try:

        call_link.click()

        print("Call link clicked through Selenium.")

    except ElementClickInterceptedException:

        print(
            "Normal click intercepted. "
            "Trying JavaScript click..."
        )

        driver.execute_script(
            "arguments[0].click();",
            call_link
        )

    except WebDriverException as error:

        return False, (
            f"Unable to trigger the Call link: {error}"
        )

    time.sleep(1)

    if is_logged_out():

        return False, (
            "Clicking the Call link caused an unexpected logout."
        )

    return True, (
        f"Call button clicked successfully. "
        f"Call link contains the correct number: {TARGET_PHONE}."
    )


# ==========================================
# STEP 6: VERIFY MICROSIP DIAL PAD
# ==========================================

def summarize_texts(texts, limit=12):
    """Short, readable summary of scanned MicroSIP text."""
    seen = []
    for location, value in texts:
        short = value.replace("\n", " ")[:80]
        item = f"{location}={short!r}"
        if item not in seen and location in ("WindowTitle", "Edit", "ComboBox", "Text"):
            seen.append(item)
    return ", ".join(seen[:limit]) if seen else "nothing readable"


def verify_microsip_dialpad():

    if Desktop is None:

        return False, (
            "pywinauto is not installed. "
            "Install using: python -m pip install pywinauto"
        )

    print(
        f"Waiting up to {MICROSIP_WAIT_SECONDS} seconds "
        "for MicroSIP and checking protocol prompts..."
    )

    deadline = time.time() + MICROSIP_WAIT_SECONDS

    last_texts = []
    prompt_accepted = False
    no_account = False

    expected_digits = digits_only(TARGET_PHONE)[-MATCH_DIGITS:]

    while time.time() < deadline:

        try:

            if not prompt_accepted:
                prompt_accepted = try_accept_chrome_prompt()

            texts = read_microsip_texts()

            if texts:

                last_texts = texts

                # 1) Number shown in the dial pad field (Edit / ComboBox)?
                for location, value in texts:

                    # Dial field (Edit/ComboBox) or the call screen text
                    # (e.g. "Calling 61269310073") of the MicroSIP window.
                    if location not in ("Edit", "ComboBox", "Text", "WindowTitle"):
                        continue

                    if NO_ACCOUNT_TEXT in value.lower():
                        continue

                    if expected_digits and expected_digits in digits_only(value):

                        print("MicroSIP number detected:", value)

                        return True, (
                            f"Correct phone number {TARGET_PHONE} "
                            f"appears in MicroSIP ({location}: {value})."
                        )

                # 2) MicroSIP launched but has no SIP account?
                if any(
                    NO_ACCOUNT_TEXT in value.lower()
                    for _, value in texts
                ):
                    no_account = True
                    break

        except Exception as error:

            print(
                "MicroSIP checking error:",
                type(error).__name__,
                str(error)
            )

        time.sleep(1.5)

    # ---- MicroSIP is open but has no SIP account ----
    if no_account:

        dismiss_microsip_message()

        if REQUIRE_SIP_ACCOUNT:

            return False, (
                f"MicroSIP opened but did NOT show {TARGET_PHONE}: no active "
                "SIP account ('Account or credentials not found'). In MicroSIP "
                "open Menu > Accounts, activate your account (status must say "
                "Online) or add one, then re-run."
            )

        return True, (
            f"MicroSIP launched from the Call link for {TARGET_PHONE} "
            "(callto link verified in Step 5). NOTE: MicroSIP has no SIP "
            "account configured, so it could not place the call. Add an "
            "account and set REQUIRE_SIP_ACCOUNT = True for strict "
            "dial-pad verification."
        )

    # ---- Nothing matched ----
    if not last_texts:

        return False, (
            "MicroSIP window was not found. Make sure MicroSIP is installed, "
            "is registered as the 'callto' handler, and that Chrome's "
            "'Open MicroSIP' prompt was allowed."
        )

    return False, (
        f"MicroSIP did not display the expected number {TARGET_PHONE}. "
        f"Scanned content: {summarize_texts(last_texts)}."
    )


# ==========================================
# TEST STEPS
# ==========================================

STEPS = [

    (
        "1. Login",
        "Login",
        "Log in with the telemarketer account.",
        do_login,
        True
    ),

    (
        "2. Leads Page",
        "Leads Page",
        "Open Leads and confirm the list displays.",
        open_leads_page,
        True
    ),

    (
        "3. Search Lead",
        "Search Lead",
        f"Search for '{LEAD_NAME}'.",
        search_lead,
        True
    ),

    (
        "4. Phone Number",
        "Phone Number",
        f"Confirm the lead row shows {TARGET_PHONE}.",
        verify_phone_in_row,
        False
    ),

    (
        "5. Call Button",
        "Call Button",
        "Click Call and confirm the dial link carries the lead's number.",
        click_call_button,
        True
    ),

    (
        "6. MicroSIP Dial Pad",
        "MicroSIP Dial Pad",
        f"Confirm MicroSIP displays {TARGET_PHONE}.",
        verify_microsip_dialpad,
        True
    )

]


# ==========================================
# RUN TEST
# ==========================================

overall_result = "FAILED"

try:

    print("==========================================")
    print("TC-WALD-14: CALL BUTTON")
    print("==========================================")

    print("\nTEST DATA")
    print("Lead Name:", LEAD_NAME)
    print("Lead Phone:", TARGET_PHONE)
    print("Test Email:", EMAIL)

    ensure_microsip_account()

    print("\nOpening application...")

    driver.get(WEBSITE)

    for (
        step_name,
        label,
        description,
        action,
        stop_on_fail
    ) in STEPS:

        passed = run_step(
            step_name,
            label,
            description,
            action
        )

        if not passed and stop_on_fail:

            print(
                f"\nStopping: '{step_name}' failed. "
                "Remaining steps skipped."
            )

            break


except Exception as error:

    print("\n==========================================")
    print("TC-WALD-14: TEST CRASHED")
    print("==========================================")

    print(
        "Error:",
        type(error).__name__,
        str(error)
    )

    try:

        driver.save_screenshot(
            "TC_WALD_14_error.png"
        )

    except Exception:
        pass


finally:

    overall_result = print_report()

    try:

        input(
            "\nPress Enter to close the browser..."
        )

    except EOFError:
        pass

    try:

        driver.quit()

    except WebDriverException:
        pass

    print("Browser closed.")


sys.exit(
    0 if overall_result == "PASSED" else 1
)