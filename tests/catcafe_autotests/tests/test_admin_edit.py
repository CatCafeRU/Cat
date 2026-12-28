
import re
from datetime import date, timedelta

from playwright.sync_api import Page, expect


def test_edit_promotion(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-62: редактирование существующей акции."""
    page = admin_page
    title = f"Акция для редактирования {unique_suffix}"
    updated_title = f"Обновлённая акция {unique_suffix}"

    page.goto("/admin/promotions/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="description"]').fill("Первоначальное описание")
    page.locator('[name="starts_at"]').fill(date.today().isoformat())
    page.locator('[name="ends_at"]').fill(
        (date.today() + timedelta(days=7)).isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    promotion = page.locator("article.admin-card").filter(
        has_text=title
    )

    expect(promotion).to_be_visible()

    promotion.get_by_role(
        "link",
        name="Редактировать"
    ).click()

    page.locator('[name="title"]').fill(updated_title)
    page.locator('[name="description"]').fill(
        "Обновлённое описание акции"
    )

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/promotions"))

    expect(
        page.get_by_text(updated_title, exact=True)
    ).to_be_visible()


def test_edit_news(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-66: редактирование новости."""
    page = admin_page
    title = f"Новость для редактирования {unique_suffix}"
    updated_title = f"Обновлённая новость {unique_suffix}"

    page.goto("/admin/news/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="summary"]').fill("Первоначальное описание")
    page.locator('[name="body"]').fill("Первоначальный текст новости")
    page.locator('[name="published_at"]').fill(
        date.today().isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    news = page.locator("article.admin-card").filter(
        has_text=title
    )

    expect(news).to_be_visible()

    news.get_by_role(
        "link",
        name="Редактировать"
    ).click()

    page.locator('[name="title"]').fill(updated_title)
    page.locator('[name="summary"]').fill(
        "Обновлённое описание"
    )
    page.locator('[name="body"]').fill(
        "Обновлённый текст новости"
    )

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/news"))

    expect(
        page.get_by_text(updated_title, exact=True)
    ).to_be_visible()


def test_edit_slide(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-77: редактирование подписи слайда."""
    page = admin_page
    caption = f"Слайд для редактирования {unique_suffix}"
    updated_caption = f"Обновлённый слайд {unique_suffix}"

    page.goto("/admin/slides/new")

    page.locator('[name="caption"]').fill(caption)
    page.locator('[name="sort_order"]').fill("100")

    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR"
        b"\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00"
        b"\x90wS\xde"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    page.locator('input[type="file"]').set_input_files({
        "name": "slide.png",
        "mimeType": "image/png",
        "buffer": png_bytes,
    })

    page.get_by_role("button", name="Сохранить").click()

    slide = page.locator("article.admin-card").filter(
        has_text=caption
    )

    expect(slide).to_be_visible()

    slide.get_by_role(
        "link",
        name="Редактировать"
    ).click()

    page.locator('[name="caption"]').fill(updated_caption)

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/slides"))

    expect(
        page.get_by_text(updated_caption, exact=True)
    ).to_be_visible()


def test_update_contacts(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-79: изменение контактной информации."""
    page = admin_page

    page.goto("/admin/contacts")

    page.get_by_role(
        "link",
        name="Редактировать",
    ).click()

    expect(page.locator('[name="address"]')).to_be_visible()

    fields = [
        "address",
        "phone",
        "email",
        "hours",
        "map_url",
        "social_url",
    ]

    original_values = {
        field: page.locator(f'[name="{field}"]').input_value()
        for field in fields
    }

    try:
        page.locator('[name="address"]').fill(
            f"Тестовый адрес {unique_suffix}"
        )
        page.locator('[name="phone"]').fill("+79991234567")
        page.locator('[name="email"]').fill(
            f"test_{unique_suffix}@example.com"
        )
        page.locator('[name="hours"]').fill("Ежедневно 10:00–22:00")

        page.locator('[name="map_url"]').fill(
            "https://example.com/map"
        )
        page.locator('[name="social_url"]').fill(
            "https://example.com/social"
        )

        page.get_by_role("button", name="Сохранить").click()

        expect(page).to_have_url(re.compile(r"/admin/contacts"))

    finally:
        page.goto("/admin/contacts")
        page.get_by_role(
            "link",
            name="Редактировать",
        ).click()

        for field, value in original_values.items():
            page.locator(f'[name="{field}"]').fill(value)

        page.get_by_role("button", name="Сохранить").click()


def test_update_email_is_visible_on_contacts_page(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-80: изменение email отображается на публичной странице."""

    page = admin_page
    new_email = f"test_{unique_suffix}@example.com"

    page.goto("/admin/contacts")

    page.get_by_role(
        "link",
        name="Редактировать",
    ).click()

    email_field = page.locator('[name="email"]')
    original_email = email_field.input_value()

    try:
        email_field.fill(new_email)

        page.get_by_role("button", name="Сохранить").click()

        expect(page).to_have_url(re.compile(r"/admin/contacts"))

        page.goto("/contacts")

        expect(
            page.locator(".contacts-list")
        ).to_contain_text(new_email)

    finally:
        page.goto("/admin/contacts")

        page.get_by_role(
            "link",
            name="Редактировать",
        ).click()

        page.locator('[name="email"]').fill(original_email)

        page.get_by_role("button", name="Сохранить").click()
