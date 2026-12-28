
from playwright.sync_api import Page


def submit_contact_form(page: Page) -> tuple[int, str]:
    """Отправляет форму контактов напрямую, обходя HTML-валидацию."""
    return page.locator("form.admin-form").evaluate(
        """async (form) => {
            const response = await fetch(form.action, {
                method: form.method || "POST",
                body: new FormData(form),
                redirect: "manual"
            });

            return [
                response.status,
                await response.text()
            ];
        }"""
    )


def test_invalid_phone_is_rejected(admin_page: Page):
    """AUTO-81: сервер отклоняет некорректный номер телефона."""
    page = admin_page
    page.goto("/admin/contacts")

    page.get_by_role("link", name="Редактировать").click()

    phone_field = page.locator('[name="phone"]')
    phone_field.fill("abc123")

    status, body = submit_contact_form(page)

    assert status == 422
    assert body


def test_invalid_email_is_rejected(admin_page: Page):
    """AUTO-82: сервер отклоняет некорректный адрес электронной почты."""
    page = admin_page
    page.goto("/admin/contacts")

    page.get_by_role("link", name="Редактировать").click()

    email_field = page.locator('[name="email"]')
    email_field.fill("invalid-email")

    status, body = submit_contact_form(page)

    assert status == 422
    assert body
