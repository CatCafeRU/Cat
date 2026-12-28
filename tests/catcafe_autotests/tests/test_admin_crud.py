
import re
import struct
import zlib
import binascii
import io
from datetime import date, timedelta

import pytest
from playwright.sync_api import Page, expect


def make_png():
    """Создаёт минимальное корректное PNG-изображение 1×1."""

    def chunk(name: bytes, data: bytes) -> bytes:
        body = name + data
        crc = binascii.crc32(body) & 0xFFFFFFFF
        return (
            struct.pack(">I", len(data))
            + body
            + struct.pack(">I", crc)
        )

    signature = b"\x89PNG\r\n\x1a\n"

    ihdr = struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0)
    image_data = zlib.compress(b"\x00\xff\x00\x00")

    return (
        signature
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", image_data)
        + chunk(b"IEND", b"")
    )


def create_slide(page: Page, caption: str, order: int):
    page.goto("/admin/slides/new")

    page.locator('[name="caption"]').fill(caption)
    page.locator('[name="sort_order"]').fill(str(order))

    page.locator('[name="image"]').set_input_files({
        "name": "test.png",
        "mimeType": "image/png",
        "buffer": make_png(),
    })

    checkbox = page.locator('[name="active"]')
    if not checkbox.is_checked():
        checkbox.check()

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/slides"))


def create_menu_item(page: Page, name: str):
    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="name"]').fill(name)
    page.locator('[name="description"]').fill("Тестовое описание")
    page.locator('[name="price"]').fill("150")

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

def delete_record(page: Page, delete_url: str) -> None:
    """Удаляет запись через страницу подтверждения."""
    response = page.goto(delete_url)

    assert response is not None
    assert response.status == 200

    expect(
        page.get_by_role("heading", name="Удалить запись?")
    ).to_be_visible()

    page.get_by_role(
        "button",
        name="Подтвердить удаление"
    ).click()

    expect(page).not_to_have_url(delete_url)


def submit_form_without_browser_validation(
    page: Page,
) -> tuple[int, str]:
    """
    Отправляет форму напрямую, обходя HTML-валидацию браузера.
    Это позволяет проверить именно серверную валидацию.
    """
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


def test_create_menu_item(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-53: создание нового блюда."""
    page = admin_page
    item_name = f"Тестовое блюдо {unique_suffix}"

    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="name"]').fill(item_name)
    page.locator('[name="price"]').fill("250")
    page.locator('[name="description"]').fill(
        "Тестовое описание блюда"
    )

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


def test_menu_item_name_is_required(admin_page: Page):
    """AUTO-54: сервер не должен сохранять блюдо без названия."""
    page = admin_page
    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="price"]').fill("250")

    status, body = submit_form_without_browser_validation(page)

    assert status == 422
    assert body


def test_menu_item_negative_price_is_rejected(
    admin_page: Page,
):
    """AUTO-55: отрицательная цена должна отклоняться."""
    page = admin_page
    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="name"]').fill("Некорректное блюдо")
    page.locator('[name="price"]').fill("-100")

    status, body = submit_form_without_browser_validation(page)

    assert status == 422
    assert body


def test_delete_menu_item(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-56: удаление блюда."""
    page = admin_page
    item_name = f"Блюдо для удаления {unique_suffix}"

    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="name"]').fill(item_name)
    page.locator('[name="price"]').fill("100")

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    item = page.locator("article.admin-card").filter(
        has_text=item_name
    )

    expect(item).to_be_visible()

    delete_link = item.get_by_role("link", name="Удалить")
    delete_url = delete_link.get_attribute("href")

    assert delete_url is not None

    delete_record(page, delete_url)

    page.goto("/admin/menu")

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_have_count(0)


@pytest.mark.admin
def test_delete_menu_item_twice_returns_404(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-57: повторное удаление позиции возвращает 404."""

    page = admin_page
    item_name = f"Повторное удаление {unique_suffix}"

    create_menu_item(page, item_name)

    page.goto("/admin/menu")

    card = page.locator("article.admin-card").filter(
        has_text=item_name
    )

    delete_url = card.get_by_role(
        "link",
        name="Удалить",
    ).get_attribute("href")

    assert delete_url is not None

    card.get_by_role("link", name="Удалить").click()

    page.get_by_role(
        "button",
        name="Подтвердить удаление",
    ).click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    response = page.request.get(
        page.context.pages[0].url.split("/admin")[0] + delete_url
    )

    assert response.status == 404


def test_create_promotion(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-60: создание акции."""
    page = admin_page
    title = f"Тестовая акция {unique_suffix}"

    page.goto("/admin/promotions/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="description"]').fill(
        "Описание тестовой акции"
    )

    page.locator('[name="starts_at"]').fill(
        date.today().isoformat()
    )

    page.locator('[name="ends_at"]').fill(
        (date.today() + timedelta(days=7)).isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/promotions"))

    expect(
        page.get_by_text(title, exact=True)
    ).to_be_visible()


def test_promotion_is_visible_on_public_page(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-61: созданная акция отображается посетителям."""
    page = admin_page
    title = f"Публичная акция {unique_suffix}"

    page.goto("/admin/promotions/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="description"]').fill(
        "Описание публичной акции"
    )

    page.locator('[name="starts_at"]').fill(
        date.today().isoformat()
    )

    page.locator('[name="ends_at"]').fill(
        (date.today() + timedelta(days=7)).isoformat()
    )

    page.locator('[name="active"]').check()

    page.get_by_role("button", name="Сохранить").click()

    page.goto("/promotions")

    expect(
        page.get_by_text(title, exact=True)
    ).to_be_visible()


def test_delete_promotion(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-63: удаление акции."""
    page = admin_page
    title = f"Акция для удаления {unique_suffix}"

    page.goto("/admin/promotions/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="description"]').fill("Тест")

    page.locator('[name="starts_at"]').fill(
        date.today().isoformat()
    )

    page.locator('[name="ends_at"]').fill(
        (date.today() + timedelta(days=7)).isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    item = page.locator("article.admin-card").filter(
        has_text=title
    )

    delete_url = item.get_by_role(
        "link",
        name="Удалить"
    ).get_attribute("href")

    assert delete_url is not None

    delete_record(page, delete_url)

    page.goto("/admin/promotions")

    expect(
        page.get_by_text(title, exact=True)
    ).to_have_count(0)


def test_create_news(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-64: создание новости."""
    page = admin_page
    title = f"Тестовая новость {unique_suffix}"

    page.goto("/admin/news/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="summary"]').fill(
        "Краткое описание новости"
    )
    page.locator('[name="body"]').fill(
        "Полный текст тестовой новости"
    )
    page.locator('[name="published_at"]').fill(
        date.today().isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/news"))

    expect(
        page.get_by_text(title, exact=True)
    ).to_be_visible()


def test_news_is_visible_on_public_page(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-65: опубликованная новость видна посетителям."""
    page = admin_page
    title = f"Публичная новость {unique_suffix}"

    page.goto("/admin/news/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="summary"]').fill("Краткое описание")
    page.locator('[name="body"]').fill("Текст новости")
    page.locator('[name="published_at"]').fill(
        date.today().isoformat()
    )
    page.locator('[name="published"]').check()

    page.get_by_role("button", name="Сохранить").click()

    page.goto("/news")

    expect(
        page.get_by_text(title, exact=True)
    ).to_be_visible()


def test_delete_news(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-67: удаление новости."""
    page = admin_page
    title = f"Новость для удаления {unique_suffix}"

    page.goto("/admin/news/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="summary"]').fill("Краткое описание")
    page.locator('[name="body"]').fill("Текст новости")
    page.locator('[name="published_at"]').fill(
        date.today().isoformat()
    )

    page.get_by_role("button", name="Сохранить").click()

    item = page.locator("article.admin-card").filter(
        has_text=title
    )

    delete_url = item.get_by_role(
        "link",
        name="Удалить"
    ).get_attribute("href")

    assert delete_url is not None

    delete_record(page, delete_url)

    page.goto("/admin/news")

    expect(
        page.get_by_text(title, exact=True)
    ).to_have_count(0)


def test_news_title_is_required(admin_page: Page):
    """AUTO-68: заголовок новости обязателен."""
    page = admin_page
    page.goto("/admin/news/new")

    page.locator('[name="summary"]').fill("Описание")
    page.locator('[name="body"]').fill("Текст новости")
    page.locator('[name="published_at"]').fill(
        date.today().isoformat()
    )

    status, body = submit_form_without_browser_validation(page)

    assert status == 422
    assert body


def test_create_slide(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-74: создание слайда."""
    page = admin_page
    caption = f"Тестовый слайд {unique_suffix}"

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
        "name": "test.png",
        "mimeType": "image/png",
        "buffer": png_bytes,
    })

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/slides"))

    expect(
        page.get_by_text(caption, exact=True)
    ).to_be_visible()


def test_slide_is_visible_on_homepage(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-75: созданный активный слайд отображается на главной."""
    page = admin_page
    caption = f"Слайд на главной {unique_suffix}"

    page.goto("/admin/slides/new")

    page.locator('[name="caption"]').fill(caption)
    page.locator('[name="sort_order"]').fill("100")
    page.locator('[name="active"]').check()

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

    page.goto("/")

    expect(
        page.get_by_text(caption, exact=True)
    ).to_be_visible()


def test_delete_slide(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-78: удаление слайда."""
    page = admin_page
    caption = f"Слайд для удаления {unique_suffix}"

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

    item = page.locator("article.admin-card").filter(
        has_text=caption
    )

    delete_url = item.get_by_role(
        "link",
        name="Удалить"
    ).get_attribute("href")

    assert delete_url is not None

    delete_record(page, delete_url)

    page.goto("/admin/slides")

    expect(
        page.get_by_text(caption, exact=True)
    ).to_have_count(0)
