
import re

import pytest
from playwright.sync_api import Page, expect


def login(page: Page, username: str, password: str):
    page.goto("/admin/login")

    page.locator('[name="login"]').fill(username)
    page.locator('[name="password"]').fill(password)

    page.get_by_role("button", name="Войти").click()
    page.wait_for_url(re.compile(r"/admin"))


def logout(page: Page):
    """Выход из административной панели."""
    page.goto("/admin")

    logout_button = page.get_by_role(
        "button",
        name="Выйти"
    )

    if logout_button.count():
        logout_button.click()


def test_superadmin_has_access_to_sections(admin_page: Page):
    """AUTO-46: superadmin имеет доступ к административным разделам."""
    page = admin_page

    sections = [
        "menu",
        "promotions",
        "coupons",
        "news",
        "reviews",
        "gallery",
        "slides",
        "about",
        "contacts",
    ]

    for section in sections:
        response = page.goto(f"/admin/{section}")

        assert response is not None
        assert response.status == 200, (
            f"Superadmin не имеет доступа к разделу {section}"
        )


def test_superadmin_can_manage_accounts(admin_page: Page):
    """Superadmin имеет доступ к управлению аккаунтами."""
    page = admin_page

    response = page.goto("/admin/accounts")

    assert response is not None
    assert response.status == 200

    expect(
        page.get_by_role(
            "heading",
            name="Управление администраторами",
            exact=True,
        )
    ).to_be_visible()


def test_limited_admin_access(
    admin_page: Page,
    unique_suffix: str,
    admin_credentials: tuple[str, str],
):
    """
    AUTO-47 и AUTO-48:
    обычный администратор имеет доступ только к разрешённым разделам.
    """
    admin_login, admin_password = admin_credentials
    page = admin_page

    username = f"test_admin_{unique_suffix}"
    password = "TestPassword123!"
    email = f"{username}@example.com"

    page.goto("/admin/accounts")

    page.locator('[name="login"]').fill(username)
    page.locator('[name="email"]').fill(email)
    page.locator('[name="password"]').fill(password)

    create_form = page.locator("form").filter(
        has=page.locator('[name="password"]')
    )

    create_form.locator(
        'input[name="permission"][value="menu"]'
    ).check()

    create_form.locator(
        'input[name="permission"][value="promotions"]'
    ).check()

    page.get_by_role(
        "button",
        name=re.compile("Создать")
    ).click()

    expect(
        page.get_by_text(username, exact=True)
    ).to_be_visible()

    try:
        logout(page)
        login(page, username, password)

        page.goto("/admin/menu")
        expect(page).to_have_url(re.compile(r"/admin/menu"))

        response = page.goto("/admin/menu")
        assert response is not None
        assert response.status == 200

        response = page.goto("/admin/promotions")
        assert response is not None
        assert response.status == 200

        response = page.goto("/admin/news")

        assert response is not None
        assert response.status == 403

        response = page.goto("/admin/accounts")

        assert response is not None
        assert response.status == 403

    finally:
        logout(page)
        login(page, admin_login, admin_password)

        page.goto("/admin/accounts")

        account = page.locator("article.admin-card").filter(
            has_text=username
        )

        if account.count():
            account.get_by_role(
                "button",
                name="Удалить аккаунт"
            ).click()


def test_superadmin_can_create_and_delete_admin(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-52: создание и удаление аккаунта администратора."""
    page = admin_page

    username = f"test_account_{unique_suffix}"
    email = f"{username}@example.com"

    page.goto("/admin/accounts")

    page.locator('[name="login"]').fill(username)
    page.locator('[name="email"]').fill(email)
    page.locator('[name="password"]').fill("TestPassword123!")

    page.get_by_role(
        "button",
        name=re.compile("Создать")
    ).click()

    account = page.locator("article.admin-card").filter(
        has_text=username
    )

    expect(account).to_be_visible()

    account.get_by_role(
        "button",
        name="Удалить аккаунт"
    ).click()

    expect(
        page.get_by_text(username, exact=True)
    ).to_have_count(0)
