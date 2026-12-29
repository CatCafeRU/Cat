
import re
from datetime import date, timedelta

from playwright.sync_api import Page, expect


def create_menu_item(page: Page, name: str) -> None:
    page.goto("/admin/menu/new")

    page.locator('[name="category"]').select_option(label="Тестовая категория")
    page.locator('[name="name"]').fill(name)
    page.locator('[name="price"]').fill("250")

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/menu"))


def create_promotion(page: Page, title: str) -> None:
    page.goto("/admin/promotions/new")

    page.locator('[name="title"]').fill(title)
    page.locator('[name="description"]').fill("Тестовая акция")
    page.locator('[name="starts_at"]').fill(date.today().isoformat())
    page.locator('[name="ends_at"]').fill(
        (date.today() + timedelta(days=7)).isoformat()
    )
    page.locator('[name="active"]').check()

    page.get_by_role("button", name="Сохранить").click()

    expect(page).to_have_url(re.compile(r"/admin/promotions"))


def get_promotion_items_url(page: Page, title: str) -> str:
    page.goto("/admin/promotions")

    promotion = page.locator("article.admin-card").filter(
        has_text=title
    )

    expect(promotion).to_be_visible()

    url = promotion.get_by_role(
        "link",
        name="Позиции меню"
    ).get_attribute("href")

    assert url is not None
    return url


def delete_created_record(
    page: Page,
    section: str,
    title: str,
) -> None:
    page.goto(f"/admin/{section}")

    record = page.locator("article.admin-card").filter(
        has_text=title
    )

    if record.count() == 0:
        return

    delete_url = record.get_by_role(
        "link",
        name="Удалить"
    ).get_attribute("href")

    assert delete_url is not None

    page.goto(delete_url)

    page.get_by_role(
        "button",
        name="Подтвердить удаление"
    ).click()


def test_add_menu_item_to_promotion(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-58: добавление блюда в акцию."""
    page = admin_page

    item_name = f"Блюдо акции {unique_suffix}"
    promotion_title = f"Акция с блюдом {unique_suffix}"

    try:
        create_menu_item(page, item_name)
        create_promotion(page, promotion_title)

        items_url = get_promotion_items_url(page, promotion_title)
        page.goto(items_url)

        item_label = page.locator("label").filter(
            has_text=item_name
        )

        expect(item_label).to_be_visible()
        item_label.locator('input[name="item_id"]').check()

        page.get_by_role("button", name="Сохранить").click()

        expect(page).to_have_url(re.compile(r"/admin/promotions"))

        page.goto("/promotions")

        expect(
            page.get_by_role(
                "heading",
                name=f"Позиции меню по акции «{promotion_title}»"
            )
        ).to_be_visible()

        expect(
            page.locator("li").get_by_text(item_name, exact=True)
        ).to_be_visible()

    finally:
        delete_created_record(page, "promotions", promotion_title)
        delete_created_record(page, "menu", item_name)


def test_remove_menu_item_from_promotion(
    admin_page: Page,
    unique_suffix: str,
):
    """AUTO-59: удаление блюда из акции."""
    page = admin_page

    item_name = f"Блюдо для удаления из акции {unique_suffix}"
    promotion_title = f"Акция для проверки удаления {unique_suffix}"

    try:
        create_menu_item(page, item_name)
        create_promotion(page, promotion_title)

        items_url = get_promotion_items_url(page, promotion_title)
        page.goto(items_url)

        item_label = page.locator("label").filter(
            has_text=item_name
        )

        item_label.locator('input[name="item_id"]').check()

        page.get_by_role("button", name="Сохранить").click()

        page.goto(items_url)

        item_label = page.locator("label").filter(
            has_text=item_name
        )

        item_label.locator('input[name="item_id"]').uncheck()

        page.get_by_role("button", name="Сохранить").click()

        page.goto("/promotions")

        promotion_heading = page.get_by_role(
            "heading",
            name=f"Позиции меню по акции «{promotion_title}»"
        )

        expect(promotion_heading).to_have_count(0)

        expect(
            page.get_by_text(item_name, exact=True)
        ).to_have_count(0)

    finally:
        delete_created_record(page, "promotions", promotion_title)
        delete_created_record(page, "menu", item_name)
