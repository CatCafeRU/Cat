"""AUTO-ID в модуле: AUTO-32—AUTO-43."""

import pytest
from playwright.sync_api import expect


@pytest.mark.admin
def test_login_form_is_present(page, base_url):
    """AUTO-32: форма входа содержит поля логина и пароля."""
    page.goto(f"{base_url}/admin/login")
    expect(page.locator('input[name="login"]')).to_be_visible()
    expect(page.locator('input[name="password"]')).to_be_visible()
    expect(page.get_by_role("button", name="Войти")).to_be_visible()


@pytest.mark.admin
def test_invalid_password_shows_error(page, base_url, admin_credentials):
    """AUTO-34: неверный пароль отклоняется с сообщением приложения."""
    login, password = admin_credentials
    if not login or not password:
        pytest.skip("Укажите CATCAFE_ADMIN_LOGIN и CATCAFE_ADMIN_PASSWORD в .env")
    page.goto(f"{base_url}/admin/login")
    page.locator('input[name="login"]').fill(login)
    page.locator('input[name="password"]').fill(password + "-wrong")
    page.get_by_role("button", name="Войти").click()
    expect(page.get_by_text("Неверный логин или пароль.", exact=True)).to_be_visible()


@pytest.mark.admin
def test_login_fields_are_required(page, base_url):
    """AUTO-35: браузерная валидация запрещает пустые логин и пароль."""
    page.goto(f"{base_url}/admin/login")
    login = page.locator('input[name="login"]')
    password = page.locator('input[name="password"]')
    assert login.get_attribute("required") is not None
    assert password.get_attribute("required") is not None


@pytest.mark.admin
def test_sql_injection_string_is_not_accepted_as_credentials(page, base_url):
    """AUTO-36: SQL-инъекция не позволяет войти в админку."""
    page.goto(f"{base_url}/admin/login")
    page.locator('input[name="login"]').fill("' OR '1'='1")
    page.locator('input[name="password"]').fill("' OR '1'='1")
    page.get_by_role("button", name="Войти").click()
    expect(page.get_by_text("Неверный логин или пароль.", exact=True)).to_be_visible()


@pytest.mark.admin
def test_login_input_does_not_execute_html(page, base_url):
    """AUTO-37: HTML/XSS-строка в логине не исполняется."""
    page.goto(f"{base_url}/admin/login")
    page.locator('input[name="login"]').fill("<script>window.__xss=1</script>")
    page.locator('input[name="password"]').fill("invalid")
    page.get_by_role("button", name="Войти").click()
    assert page.evaluate("window.__xss === undefined")


@pytest.mark.admin
def test_successful_login_sets_session_cookie(page, base_url, admin_credentials):
    """AUTO-33 и AUTO-38: успешный вход создаёт сессию и открывает админку."""
    login, password = admin_credentials
    if not login or not password:
        pytest.skip("Укажите CATCAFE_ADMIN_LOGIN и CATCAFE_ADMIN_PASSWORD в .env")
    page.goto(f"{base_url}/admin/login")
    page.locator('input[name="login"]').fill(login)
    page.locator('input[name="password"]').fill(password)
    page.get_by_role("button", name="Войти").click()
    page.wait_for_url("**/admin", wait_until="domcontentloaded")
    expect(page.get_by_role("heading", name="Панель управления")).to_be_visible()
    cookies = page.context.cookies()
    session = next((c for c in cookies if c["name"] == "catcafe_admin"), None)
    assert session is not None
    assert session["httpOnly"] is True


@pytest.mark.admin
def test_admin_session_survives_reload(admin_page):
    """AUTO-39: авторизованная сессия сохраняется после перезагрузки."""
    admin_page.reload()
    expect(admin_page.get_by_role("heading", name="Панель управления")).to_be_visible()


@pytest.mark.admin
def test_logout_control_exists(admin_page):
    """AUTO-40: в админке доступна кнопка выхода."""
    expect(admin_page.get_by_role("button", name="Выйти")).to_be_visible()


@pytest.mark.admin
def test_logout_redirects_to_login(admin_page):
    """AUTO-41: выход перенаправляет на форму входа."""
    admin_page.get_by_role("button", name="Выйти").click()
    admin_page.wait_for_url("**/admin/login", wait_until="domcontentloaded")
    expect(admin_page.get_by_role("heading", name="Вход в админку")).to_be_visible()


@pytest.mark.admin
def test_logout_clears_session_cookie(admin_page):
    """AUTO-42: после выхода cookie сессии отсутствует."""
    admin_page.get_by_role("button", name="Выйти").click()
    admin_page.wait_for_url("**/admin/login")
    cookies = admin_page.context.cookies()

    session_cookie = next(
        (cookie for cookie in cookies if cookie["name"] == "catcafe_admin"),
        None,
    )

    assert (
        session_cookie is None
        or session_cookie["value"] == ""
        or session_cookie["expires"] <= 0
    ), "После выхода сессионная cookie должна быть очищена или истечь"


@pytest.mark.admin
def test_admin_is_protected_after_logout(admin_page, base_url):
    """AUTO-43: после выхода повторный переход в /admin требует авторизации."""
    admin_page.get_by_role("button", name="Выйти").click()
    admin_page.wait_for_url("**/admin/login")
    admin_page.goto(f"{base_url}/admin")
    assert admin_page.url.rstrip("/").endswith("/admin/login")
