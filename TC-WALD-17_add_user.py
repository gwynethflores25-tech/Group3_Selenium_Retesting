from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException

# ==========================================
# SCENARIO 2: ADD A USER (TC-WALD-17)
# ==========================================

EMAIL = "bsit3c@gmail.com"
PASSWORD = "ABCabc123!"

FULLNAME = "Angel Rhon Concepcion"
EMAIL_USER = "angel123@example.com"
PASSWORD_USER = "Password123!"
ROLE_USER = "Team Leader"

# ==========================================
# STEP 1: OPEN CHROME
# ==========================================

driver = webdriver.Chrome()
driver.maximize_window()

wait = WebDriverWait(driver, 60)

try:
    print("SCENARIO 2: ADD A NEW USER")
    print("-----------------------------------")

    # ==========================================
    # STEP 2: OPEN THE WEBSITE
    # ==========================================

    driver.get("https://sortrleaddistribution-client.onrender.com/")
    print("Website opened.")

    # ==========================================
    # STEP 3: ENTER EMAIL
    # ==========================================

    email_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
    )
    email_field.send_keys(EMAIL)
    print("Email entered.")

    # ==========================================
    # STEP 4: ENTER PASSWORD
    # ==========================================

    password_field = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
    )
    password_field.send_keys(PASSWORD)
    print("Password entered.")

    # ==========================================
    # STEP 5: CLICK LOG IN
    # ==========================================

    login_button = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Log In']"))
    )
    login_button.click()
    print("Log In button clicked.")

    # ==========================================
    # STEP 6: WAIT FOR DASHBOARD
    # ==========================================

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space()='DASHBOARD']")
        )
    )
    print("Login successful.")

    # ==========================================
    # STEP 7: OPEN ADD USER
    # ==========================================

    add_user_link = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href='/AdminSignup']"))
    )
    add_user_link.click()
    print("Add New User page opened.")

    # ==========================================
    # STEP 8: FILL OUT NEW USER FORM
    # ==========================================

    fullname_field = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//input[@placeholder='Full Name' or @name='fullName']")
        )
    )
    fullname_field.send_keys(FULLNAME)
    print("Full Name entered.")

    user_email_field = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "(//input[@type='email'])[last()]")
        )
    )
    user_email_field.send_keys(EMAIL_USER)
    print("New user email entered.")

    user_password_field = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "(//input[@type='password'])[last()]")
        )
    )
    user_password_field.send_keys(PASSWORD_USER)
    print("New user password entered.")

    # ==========================================
    # STEP 9: SELECT ROLE
    # ==========================================

    role_dropdown = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "div[role='combobox']"))
    )
    role_dropdown.click()

    role_option = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"//li[normalize-space()='{ROLE_USER}']")
        )
    )
    role_option.click()
    print(f"Role '{ROLE_USER}' selected.")

    # ==========================================
    # STEP 10: SUBMIT & HANDLE POPUPS
    # ==========================================

    submit_btn = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, "//button[@type='submit' and normalize-space()='Add New User']")
        )
    )
    submit_btn.click()
    print("Add New User submit button clicked.")

    loading_locator = (
        By.XPATH,
        "//*[contains(translate(normalize-space(), 'LOADING', 'loading'), 'loading') or @role='progressbar']",
    )
    try:
        WebDriverWait(driver, 5).until(EC.visibility_of_element_located(loading_locator))
        print("Loading popup appeared...")
        wait.until(EC.invisibility_of_element_located(loading_locator))
        print("Loading finished.")
    except TimeoutException:
        print("Loading popup was too fast or didn't show—checking success popup.")

    success_popup = wait.until(
        EC.visibility_of_element_located(
            (
                By.XPATH,
                "//*[contains(translate(normalize-space(), 'SUCCESS', 'success'), 'success') "
                "or contains(translate(normalize-space(), 'CREATED', 'created'), 'created') "
                "or contains(translate(normalize-space(), 'ADDED', 'added'), 'added')]",
            )
        )
    )
    print(f"Success popup shown: {success_popup.text}")

    driver.find_element(By.TAG_NAME, "body").click()
    print("Clicked page to close popup. Test finished.")

    input("Press Enter in the terminal to close Chrome...")

except (TimeoutException, ElementClickInterceptedException) as e:
    print(f"Error during test execution: {e}")
    input("Error occurred. Press Enter in the terminal to close Chrome...")

finally:
    driver.quit()
    print("Browser closed.")