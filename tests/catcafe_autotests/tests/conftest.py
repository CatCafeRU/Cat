"""Общие фикстуры Playwright для автотестов CatCafe."""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from playwright.sync_api import expect
import uuid

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_URL = os.getenv("CATCAFE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
ADMIN_LOGIN = os.getenv("CATCAFE_ADMIN_LOGIN", "")
ADMIN_PASSWORD = os.getenv("CATCAFE_ADMIN_PASSWORD", "")
TIMEOUT = int(os.getenv("CATCAFE_TIMEOUT", "7000"))


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def admin_credentials():
    return ADMIN_LOGIN, ADMIN_PASSWORD


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "ignore_https_errors": True,
        "viewport": {"width": 1440, "height": 1000},
    }


@pytest.fixture(autouse=True)
def configure_page_timeout(page):
    page.set_default_timeout(TIMEOUT)


@pytest.fixture
def admin_page(page, base_url, admin_credentials):
    """Входит под учётной записью администратора из .env."""
    login, password = admin_credentials
    if not login or not password:
        pytest.skip("Укажите CATCAFE_ADMIN_LOGIN и CATCAFE_ADMIN_PASSWORD в .env")

    response = page.goto(f"{base_url}/admin/login")
    assert response is not None and response.status == 200

    page.locator('input[name="login"]').fill(login)
    page.locator('input[name="password"]').fill(password)
    page.get_by_role("button", name="Войти").click()
    page.wait_for_url("**/admin", wait_until="domcontentloaded")
    expect(page.get_by_role("heading", name="Панель управления")).to_be_visible()
    return page


@pytest.fixture
def csrf_token(admin_page):
    """Возвращает CSRF-токен из текущей административной формы."""
    token = admin_page.locator('input[name="csrf"]').first
    if token.count():
        return token.get_attribute("value")
    # На страницах без формы токен получаем с login-страницы в отдельном контексте.
    return None


@pytest.fixture
def unique_suffix():
    return uuid.uuid4().hex[:8]