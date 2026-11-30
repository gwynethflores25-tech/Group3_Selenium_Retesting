import importlib
import os
import re
from urllib.parse import unquote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    StaleElementReferenceException,
    NoAlertPresentException,
    WebDriverException,
)

# ==========================================
# TC-TEL-07: CALL BUTTON
# exp result: System redirects user to dial pad (MicroSIP) preloaded with the lead's phone number.
# ==========================================

EMAIL = "delacruzjohncarlo313@gmail.com"
PASSWORD = "ABCabc123!"

LEAD_NAME = "Steel Supplies"
TARGET_PHONE = "61269718255"

WEBSITE = "https://sortrleaddistribution-client.onrender.com/"

CHECK_MICROSIP_WINDOW = False
PAUSE_BEFORE_QUIT = os.getenv("PAUSE_BEFORE_QUIT", "0") == "1"


# ==========================================
# STEP 1: CONFIGURE CHROME
# ==========================================

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--force-device-scale-factor=1")

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 60)
short_wait = WebDriverWait(driver, 10)


def xpath_literal(text):
    """Safely build an XPath string literal containing single and/or double quotes."""
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


def digits_only(value: str) -> str:
    """Strip everything except digits (spaces, +, -, parentheses, tel:/sip: prefixes)."""
    return re.sub(r"\D", "", value or "")


def safe_current_url(drv) -> str:
    try:
        return drv.current_url
    except WebDriverException:
        return "<unavailable>"


def is_logged_out(drv) -> bool:
    """Detect if clicking an action unexpectedly redirected to the login screen."""
    try:
        return bool(drv.find_elements(By.CSS_SELECTOR, 'input[type="email"]'))
    except WebDriverException:
        return False


CALL_ICON_TESTIDS = [
    "CallIcon",
    "PhoneIcon",
    "PhoneEnabledIcon",
    "PhoneInTalkIcon",
    "LocalPhoneIcon",
    "PhoneForwardedIcon",
]


def find_call_control(row):
    """Return the clickable Call control (button/anchor) inside the lead row."""
    for testid in CALL_ICON_TESTIDS:
        icons = row.find_elements(By.CSS_SELECTOR, f'svg[data-testid="{testid}"]')
        for icon in icons:
            for xp in ("./ancestor::button[1]", "./ancestor::a[1]"):
                found = icon.find_elements(By.XPATH, xp)
                for candidate in found:
                    if candidate.is_displayed():
                        return candidate

    fallback_xpath = (
        ".//*[self::button or self::a]"
        "[contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
        "'abcdefghijklmnopqrstuvwxyz'),'call') "
        "or contains(translate(@title,'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
        "'abcdefghijklmnopqrstuvwxyz'),'call') "
        "or starts-with(@href,'tel:') or starts-with(@href,'sip:') "
        "or starts-with(@href,'callto:')]"
    )
    for candidate in row.find_elements(By.XPATH, fallback_xpath):
        if candidate.is_displayed():
            return candidate

    return None


def read_microsip_dial_field():
    """Try to read the number typed in MicroSIP's dial box (Windows + pywinauto)."""
    try:
        pywinauto = importlib.import_module("pywinauto")
        Desktop = pywinauto.Desktop
    except ImportError:
        return None

    try:
        window = Desktop(backend="uia").window(title_re=".*MicroSIP.*")
        window.wait("exists", timeout=10)
        for edit in window.descendants(control_type="Edit"):
            text = (edit.window_text() or "").strip()
            if text:
                return text
        for combo in window.descendants(control_type="ComboBox"):
            text = (combo.window_text() or "").strip()
            if text:
                return text
    except Exception as err:
        print("Could not read MicroSIP window:", type(err).__name__, err)

    return None


try:
    print()
    print("==========================================")
    print("TC-TEL-07: CALL BUTTON")
    print("==========================================")

    # ==========================================
    # STEP 2: OPEN APPLICATION
    # ==========================================

    print("\nStep 1: Opening application...")
    driver.get(WEBSITE)

    # ==========================================
    # STEP 3: LOG IN
    # ==========================================

    print("\nStep 2: Logging in...")

    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    ).send_keys(EMAIL)

    driver.find_element(By.CSS_SELECTOR, 'input[type="password"]').send_keys(PASSWORD)
    driver.find_element(By.XPATH, "//button[normalize-space()='Log In']").click()

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )

    print("TEST PASSED: Login successful.")

    # ==========================================
    # STEP 4: NAVIGATE TO ASSIGNED LEADS
    # ==========================================

    print("\nStep 3: Navigating to Assigned Leads...")

    leads_link = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//*[normalize-space()='Leads']"))
    )
    leads_link.click()

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='ASSIGNED LEADS']")
        )
    )

    print("TEST PASSED: List of leads displays.")

    # ==========================================
    # STEP 5: SEARCH FOR TARGET LEAD & VERIFY PHONE
    # ==========================================

    print("\nStep 4: Searching for target lead...")

    search_box = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[placeholder="Search"]'))
    )
    search_box.click()
    search_box.send_keys(Keys.CONTROL, "a")
    search_box.send_keys(Keys.BACKSPACE)
    search_box.send_keys(LEAD_NAME)

    target_row_xpath = (
        f"//*[@role='row' and .//*[normalize-space()={xpath_literal(LEAD_NAME)}]]"
    )

    target_row = wait.until(
        EC.visibility_of_element_located((By.XPATH, target_row_xpath))
    )

    print("TEST PASSED: Target lead found.")

    print("\nStep 5: Verifying phone number shown in the lead row...")
    row_text = target_row.text
    row_digits = digits_only(row_text)

    if TARGET_PHONE in row_digits:
        print("TEST PASSED: Lead row shows the target phone:", TARGET_PHONE)
    else:
        print("WARNING: Target phone not found in the lead row text.")
        print("Row text:", row_text.replace("\n", " | "))

    # ==========================================
    # STEP 6 & 7: LOCATE AND CLICK CALL ICON
    # ==========================================

    print("\nStep 6: Locating and clicking Call icon...")

    handles_before = set(driver.window_handles)
    url_before = driver.current_url
    control_href = ""

    def _click_call_icon(drv):
        global control_href
        row = drv.find_element(By.XPATH, target_row_xpath)
        control = find_call_control(row)
        if control is None:
            return False
        control_href = control.get_attribute("href") or ""
        drv.execute_script(
            "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
            control,
        )
        try:
            control.click()
        except ElementClickInterceptedException:
            drv.execute_script("arguments[0].click();", control)
        return True

    clicked = False
    for _ in range(3):
        try:
            wait.until(_click_call_icon)
            clicked = True
            break
        except StaleElementReferenceException:
            continue

    if not clicked:
        raise Exception("Could not find or click the Call icon/button in the target lead row.")

    print("Call icon clicked.")

    try:
        short_wait.until(
            lambda d: (
                len(d.window_handles) != len(handles_before)
                or d.current_url != url_before
                or bool(d.find_elements(By.CSS_SELECTOR, 'input[type="tel"]'))
            )
        )
    except TimeoutException:
        pass

    try:
        alert = driver.switch_to.alert
        print("Alert text:", alert.text)
        alert.accept()
    except NoAlertPresentException:
        pass

    if is_logged_out(driver):
        raise Exception("Clicking the Call icon caused an unexpected logout.")

    # ==========================================
    # STEP 8: DETERMINE THE NUMBER SENT TO THE DIALER
    # ==========================================

    print("\nStep 7: Determining the number passed to the dialer...")

    dialed_candidates = []

    if control_href:
        print("Call control href:", control_href)
        if re.match(r"^(tel|sip|callto):", control_href, re.I):
            dialed_candidates.append(digits_only(unquote(control_href)))

    new_handles = list(set(driver.window_handles) - handles_before)
    primary_handle = list(handles_before)[0] if handles_before else driver.current_window_handle
    for handle in new_handles:
        driver.switch_to.window(handle)
        new_url = safe_current_url(driver)
        print("New tab URL:", new_url)
        if re.match(r"^(tel|sip|callto):", new_url, re.I):
            dialed_candidates.append(digits_only(unquote(new_url)))
    if new_handles and primary_handle in driver.window_handles:
        driver.switch_to.window(primary_handle)

    current_url_after = safe_current_url(driver)
    if current_url_after != url_before:
        print("Redirected URL:", current_url_after)
        if re.match(r"^(tel|sip|callto):", current_url_after, re.I) or digits_only(unquote(current_url_after)):
            dialed_candidates.append(digits_only(unquote(current_url_after)))

    dialpad_inputs = driver.find_elements(
        By.XPATH,
        "//input[@type='tel' "
        "or contains(translate(@placeholder,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'dial') "
        "or contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'dial') "
        "or contains(translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'phone')]",
    )
    for field in dialpad_inputs:
        try:
            if field.is_displayed():
                value = field.get_attribute("value") or ""
                if digits_only(value):
                    print("Dial pad input value:", value)
                    dialed_candidates.append(digits_only(value))
        except StaleElementReferenceException:
            continue

    if CHECK_MICROSIP_WINDOW:
        microsip_text = read_microsip_dial_field()
        if microsip_text:
            print("MicroSIP dial field:", microsip_text)
            dialed_candidates.append(digits_only(microsip_text))

    # ==========================================
    # STEP 9: VERIFY EXPECTED RESULT
    # ==========================================

    print("\nStep 8: Verifying preloaded phone number...")

    screenshot_path = "TC-TEL-07_after_call_click.png"
    driver.save_screenshot(screenshot_path)
    print(f"Screenshot saved: {screenshot_path}")

    if not dialed_candidates:
        print("------------------------------------------")
        print("Could not read the dialed number automatically.")
        print("Check the MicroSIP window now and compare it with:", TARGET_PHONE)
        print("------------------------------------------")
        raise Exception(
            "Unable to capture the number passed to the dialer "
            "(no tel:/sip: link, redirect, or dial pad input detected)."
        )

    mismatches = [d for d in dialed_candidates if d != TARGET_PHONE]

    print("Expected number :", TARGET_PHONE)
    print("Number(s) found :", ", ".join(dialed_candidates))

    if mismatches:
        raise Exception(
            f"Wrong phone number sent to dialer. Expected {TARGET_PHONE}, "
            f"got {', '.join(mismatches)}."
        )

    print("------------------------------------------")
    print("TEST PASSED: Dialer preloaded with the lead's phone number.")
    print("------------------------------------------")

except TimeoutException:
    print("\nTC-TEL-07: TEST FAILED")
    print("A required element did not appear in time.")
    print("Current URL:", safe_current_url(driver))

except Exception as error:
    print("\nTC-TEL-07: TEST FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)

finally:
    if PAUSE_BEFORE_QUIT:
        try:
            input("\nPress Enter to close the browser...")
        except EOFError:
            pass
    try:
        driver.quit()
    except WebDriverException:
        pass