
import io
import re

import pytest
from playwright.sync_api import Page, expect


def make_png() -> bytes:
    """Минимальный PNG для проверки сигнатуры файла."""
    return (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR"
        b"\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00"
        b"\x90wS\xde"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def make_jpeg() -> bytes:
    """Минимальный файл с сигнатурой JPEG."""
    return b"\xff\xd8\xff\xe0" + b"\x00" * 20 + b"\xff\xd9"


def make_webp():
    data = b"WEBP" + b"\x00" * 20

    return (
        b"RIFF"
        + len(data).to_bytes(4, "little")
        + data
    )


def create_menu_form(page: Page, name: str):
    page.goto("/admin/menu/new")

    page.locator('[name="category"]').fill("Тестовая категория")
    page.locator('[name="name"]').fill(name)
    page.locator('[name="price"]').fill("150")


def submit_image(
    page: Page,
    filename: str,
    mime_type: str,
    content: bytes,
):
    page.locator('input[type="file"]').set_input_files({
        "name": filename,
        "mimeType": mime_type,
        "buffer": content,
    })

    page.get_by_role("button", name="Сохранить").click()


@pytest.mark.parametrize(
    ("filename", "mime_type", "content"),
    [
        ("test.jpg", "image/jpeg", make_jpeg()),
        ("test.png", "image/png", make_png()),
        ("test.webp", "image/webp", make_webp()),
    ],
)
def test_supported_image_formats(
    admin_page: Page,
    unique_suffix: str,
    filename: str,
    mime_type: str,
    content: bytes,
):
    """AUTO-83–85: поддерживаемые форматы изображений принимаются."""
    page = admin_page
    item_name = f"Изображение {unique_suffix}"

    create_menu_form(page, item_name)
    submit_image(page, filename, mime_type, content)

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


@pytest.mark.parametrize(
    ("filename", "mime_type", "content"),
    [
        ("program.exe", "application/octet-stream", b"MZ" + b"\x00" * 20),
        ("document.pdf", "application/pdf", b"%PDF-1.4"),
        ("script.php", "application/x-httpd-php", b"<?php echo 1; ?>"),
        ("script.js", "text/javascript", b"alert('test');"),
    ],
)
def test_unsupported_files_are_rejected(
    admin_page: Page,
    unique_suffix: str,
    filename: str,
    mime_type: str,
    content: bytes,
):
    """AUTO-86–88: неподдерживаемые форматы отклоняются."""
    page = admin_page
    item_name = f"Неподдерживаемый файл {unique_suffix}"

    create_menu_form(page, item_name)
    submit_image(page, filename, mime_type, content)

    expect(page).to_have_url(re.compile(r"/admin/menu/new"))
    expect(page.locator("body")).to_contain_text(
        re.compile(r"ошиб|файл|формат", re.IGNORECASE)
    )


def test_oversized_image_is_rejected(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-89: файл больше допустимого размера отклоняется."""
    page = admin_page
    item_name = f"Большое изображение {unique_suffix}"

    create_menu_form(page, item_name)

    oversized_content = make_png() + b"\x00" * (5 * 1024 * 1024)

    submit_image(
        page,
        "large.png",
        "image/png",
        oversized_content,
    )

    expect(page).to_have_url(re.compile(r"/admin/menu/new"))


def test_corrupted_image_is_rejected(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-90: повреждённое изображение не должно приниматься."""
    page = admin_page
    item_name = f"Повреждённое изображение {unique_suffix}"

    create_menu_form(page, item_name)

    corrupted_content = b"\xff\xd8\xff" + b"not a valid image"

    submit_image(
        page,
        "broken.jpg",
        "image/jpeg",
        corrupted_content,
    )

    expect(page).to_have_url(re.compile(r"/admin/menu/new"))


def test_cyrillic_filename_is_supported(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-91: кириллическое имя файла обрабатывается корректно."""
    page = admin_page
    item_name = f"Кириллическое имя {unique_suffix}"

    create_menu_form(page, item_name)

    submit_image(
        page,
        "тестовое изображение.png",
        "image/png",
        make_png(),
    )

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


def test_menu_image_is_optional(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-92: изображение блюда необязательно."""
    page = admin_page
    item_name = f"Блюдо без фото {unique_suffix}"

    create_menu_form(page, item_name)

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


def test_required_fields_are_checked_on_server(
    admin_page: Page,
):
    """AUTO-93: сервер проверяет обязательные поля."""
    page = admin_page

    create_menu_form(page, "")

    status, body = page.locator("form.admin-form").evaluate(
        """async (form) => {
            const response = await fetch(form.action, {
                method: "POST",
                body: new FormData(form),
                redirect: "manual"
            });

            return [
                response.status,
                await response.text()
            ];
        }"""
    )

    assert status == 422
    assert body


def test_special_characters_are_preserved(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-94: специальные символы корректно сохраняются."""
    page = admin_page
    item_name = f"Блюдо & <тест> \"кавычки\" {unique_suffix}"

    create_menu_form(page, item_name)

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


def test_emoji_are_preserved(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-95: emoji корректно сохраняются."""
    page = admin_page
    item_name = f"Блюдо 🍕🐱 {unique_suffix}"

    create_menu_form(page, item_name)

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.get_by_text(item_name, exact=True)
    ).to_be_visible()


def test_xss_payload_is_displayed_as_text(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-96: HTML и JavaScript не должны исполняться."""
    page = admin_page

    payload = (
        f'<img src=x onerror="document.body.dataset.xss=\'executed\'">'
        f"{unique_suffix}"
    )

    create_menu_form(page, payload)

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))

    expect(
        page.locator("img[onerror]")
    ).to_have_count(0)

    expect(
        page.locator("body")
    ).not_to_have_attribute("data-xss", "executed")
