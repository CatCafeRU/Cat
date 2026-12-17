'''
Автотесты: AUTO-8, AUTO-9, AUTO-32-45
'''

import pytest
import requests
from bs4 import BeautifulSoup
from auto_tests.const import BASE_URL


@pytest.fixture(scope="module")
def login_page():
    """Скачиваем страницу логина один раз для проверки HTML."""
    response = requests.get(f"{BASE_URL}/admin/login")
    assert response.status_code == 200, f"Страница /admin/login недоступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


@pytest.fixture(scope="module")
def session():
    """Создаём сессию requests для сохранения кук между запросами."""
    return requests.Session()


# ============================================================
# AUTO-8: Страница /admin/login отвечает HTTP 200
# ============================================================
def test_admin_login_returns_200():
    """Проверяем, что страница входа в админку существует."""
    response = requests.get(f"{BASE_URL}/admin/login")
    assert response.status_code == 200, (
        f"Страница /admin/login вернула код {response.status_code}, ожидался 200"
    )


# ============================================================
# AUTO-9: Страница /admin без токена возвращает 302/401
# ============================================================
def test_dashboard_without_auth_returns_redirect_or_unauthorized():
    """Проверяем, что без авторизации в админку не попасть."""
    response = requests.get(f"{BASE_URL}/admin", allow_redirects=False)
    
    assert response.status_code in (302, 401, 403), (
        f"Страница /admin без авторизации вернула {response.status_code}, "
        "ожидался 302 (редирект на логин) или 401/403 (доступ запрещён)"
    )


# ============================================================
# AUTO-32: Форма входа доступна по адресу /admin/login
# ============================================================
def test_login_form_exists_on_page(login_page):
    """Проверяем, что на странице есть форма с полями логина и пароля."""
    form = login_page.find("form")
    assert form is not None, "На странице /admin/login не найдена форма входа"
    
    username_field = form.find("input", {"name": ["username", "login", "email", "name"]})
    password_field = form.find("input", {"type": "password"})
    
    assert username_field is not None, "В форме не найдено поле для логина"
    assert password_field is not None, "В форме не найдено поле для пароля"
    
    submit_button = form.find("button", {"type": "submit"}) or form.find("input", {"type": "submit"})
    assert submit_button is not None, "В форме не найдена кнопка отправки"


# ============================================================
# AUTO-36: SQL-инъекция в поле логина не проходит авторизацию
# ============================================================
def test_sql_injection_in_login_fails(session):
    """Проверяем защиту от SQL-инъекции в поле логина."""
    payload = {
        "username": "' OR 1=1 --",
        "password": "anything"
    }
    
    response = session.post(
        f"{BASE_URL}/admin/login",
        data=payload,
        allow_redirects=False
    )
    
    assert response.status_code in (200, 302, 400, 401, 403), (
        f"SQL-инъекция прошла! Сервер вернул {response.status_code}"
    )
    
    if response.status_code == 302:
        location = response.headers.get("Location", "")
        assert "/admin" not in location, (
            "SQL-инъекция прошла — редирект на /admin!"
        )


# ============================================================
# AUTO-37: XSS в поле логина экранируется
# ============================================================
def test_xss_in_login_is_escaped(session):
    """Проверяем, что XSS-скрипт в поле логина не исполняется."""
    xss_payload = "<script>alert('xss')</script>"
    payload = {
        "username": xss_payload,
        "password": "test"
    }
    
    response = session.post(
        f"{BASE_URL}/admin/login",
        data=payload,
        allow_redirects=False
    )

    assert response.status_code in (200, 302, 400, 401), (
        f"Неожиданный статус ответа: {response.status_code}"
    )
    
    if response.status_code == 200:
        html = response.text
        assert "<script>alert" not in html or "&lt;script&gt;" in html, (
            "XSS-скрипт не экранирован в ответе сервера!"
        )


# ============================================================
# AUTO-38: После успешного входа устанавливается сессионная кука
# ============================================================
def test_session_cookie_set_after_login(session):
    """Проверяем, что после входа устанавливается кука сессии."""
    from auto_tests.const import ADMIN_USERNAME, ADMIN_PASSWORD
    
    payload = {
        "username": ADMIN_USERNAME,
        "password": ADMIN_PASSWORD
    }
    
    response = session.post(
        f"{BASE_URL}/admin/login",
        data=payload,
        allow_redirects=False
    )
    
    session_cookies = list(session.cookies.keys())
    
    has_session_cookie = any(
        cookie_name in session_cookies 
        for cookie_name in ["session", "sessionid", "flask_session", "auth_token"]
    )
    
    assert has_session_cookie, (
        f"После входа не установлена сессионная кука. "
        f"Доступные куки: {session_cookies}"
    )


# ============================================================
# AUTO-45: API-эндпоинты админки без токена возвращают 401/403
# ============================================================
def test_admin_api_endpoints_require_auth():
    """Проверяем, что API админки защищён от неавторизованного доступа."""
    admin_endpoints = [
        "/admin/menu",
        "/admin/cats",
        "/admin/news",
        "/admin/promotions",
        "/admin/reviews",
    ]
    
    unprotected = []
    
    for endpoint in admin_endpoints:
        response = requests.get(f"{BASE_URL}{endpoint}", allow_redirects=False)
        
        if response.status_code not in (302, 401, 403):
            unprotected.append(f"{endpoint} → {response.status_code}")
    
    assert not unprotected, (
        f"Следующие API-эндпоинты админки доступны без авторизации:\n" +
        "\n".join(unprotected)
    )