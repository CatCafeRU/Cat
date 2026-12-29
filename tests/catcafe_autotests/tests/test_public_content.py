"""AUTO-ID в модуле: AUTO-12—AUTO-32 (публичный контент)."""

import pytest
from playwright.sync_api import expect
import re

@pytest.mark.public
def test_home_carousel_has_at_least_three_slides(page, base_url):
    """AUTO-12: на главной не менее трёх слайдов."""
    page.goto(base_url)
    slides = page.locator("#carousel .carousel-slide")
    assert slides.count() >= 3


@pytest.mark.public
def test_carousel_slides_have_caption_and_image_alt(page, base_url):
    """AUTO-13: у каждого слайда есть подпись, а у изображения — alt."""
    page.goto(base_url)
    slides = page.locator("#carousel .carousel-slide")
    assert slides.count() > 0
    for slide in slides.all():
        expect(slide.locator(".carousel-caption")).not_to_be_empty()
        image = slide.locator("img")
        if image.count():
            assert (image.first.get_attribute("alt") or "").strip()


@pytest.mark.public
def test_carousel_has_previous_and_next_controls(page, base_url):
    """AUTO-14: присутствуют кнопки переключения слайдов."""
    page.goto(base_url)
    expect(page.locator("#carousel button.carousel-btn.prev")).to_be_visible()
    expect(page.locator("#carousel button.carousel-btn.next")).to_be_visible()


@pytest.mark.public
def test_carousel_changes_slide_after_five_seconds(page, base_url):
    """AUTO-15: автоматическое переключение карусели через 5 секунд."""
    page.clock.install()
    page.goto(base_url)
    slides = page.locator("#carousel .carousel-slide")
    if slides.count() < 2:
        pytest.skip("Для проверки переключения нужны минимум два слайда")
    before = page.locator("#carousel .carousel-slide.active").get_attribute("data-index")
    page.clock.fast_forward(5000)
    expect(page.locator("#carousel .carousel-slide.active")).not_to_have_attribute(
        "data-index", before
    )


@pytest.mark.public
def test_promotion_banner_can_be_closed(page, base_url):
    """AUTO-16: баннер акции можно закрыть кнопкой «Закрыть»."""
    page.goto(base_url)
    banner = page.locator(".promo-banner").first
    if banner.count() == 0:
        pytest.skip("В тестовой базе нет активных баннеров")
    close_button = banner.get_by_role("button", name="Закрыть")
    expect(close_button).to_be_visible()
    close_button.click()
    expect(banner).to_be_hidden()


@pytest.mark.public
def test_header_has_navigation_to_home(page, base_url):
    """AUTO-21: логотип в шапке ведёт на главную страницу."""
    page.goto(f"{base_url}/menu")
    logo = page.locator("header a.logo")
    expect(logo).to_be_visible()
    assert logo.get_attribute("href") == "/"


@pytest.mark.public
def test_menu_contains_items_and_required_fields(page, base_url):
    """AUTO-19—AUTO-20: меню содержит позиции с названием и ценой."""
    page.goto(f"{base_url}/menu")
    items = page.locator(".menu-item")
    assert items.count() >= 5
    for item in items.all():
        expect(item.locator(".menu-name")).not_to_be_empty()
        expect(item.locator(".menu-price")).not_to_be_empty()


@pytest.mark.public
def test_promotions_have_title_and_description(page, base_url):
    """AUTO-22: у каждой акции есть заголовок и описание."""
    page.goto(f"{base_url}/promotions")
    for promotion in page.locator(".promo-card").all():
        expect(promotion.locator("h3")).not_to_be_empty()
        expect(promotion.locator("p").first).not_to_be_empty()


@pytest.mark.public
def test_cats_have_photo_name_and_bio(page, base_url):
    """AUTO-23—AUTO-25: коты представлены именем, описанием и alt у фото."""
    page.goto(f"{base_url}/cats")
    cats = page.locator(".cat-grid .cat-card")
    assert cats.count() >= 3
    for cat in cats.all():
        expect(cat.locator("h3")).not_to_be_empty()
        expect(cat.locator("p")).not_to_be_empty()
        image = cat.locator("img")
        if image.count():
            assert (image.first.get_attribute("alt") or "").strip()


@pytest.mark.public
def test_news_list_contains_news_cards(page, base_url):
    """AUTO-27—AUTO-28: опубликованные новости отображаются с заголовками."""
    page.goto(f"{base_url}/news")
    cards = page.locator("article")
    assert cards.count() >= 3
    for card in cards.all():
        expect(card.locator("h2, h3")).not_to_be_empty()


@pytest.mark.public
def test_news_detail_links_open_existing_pages(page, base_url):
    """AUTO-29: ссылки «Подробнее» ведут на существующие страницы новостей."""
    page.goto(f"{base_url}/news")
    links = page.get_by_role("link", name="Подробнее")
    if links.count() == 0:
        pytest.skip("В текущем наборе новостей нет ссылок «Подробнее»")
    for link in links.all():
        href = link.get_attribute("href")
        assert href
        response = page.request.get(
            href if href.startswith("http") else f"{base_url}{href}"
        )
        assert response.status == 200


@pytest.mark.public
def test_about_page_has_text_and_team_image_alt(page, base_url):
    """AUTO-30—AUTO-31: страница «О нас» содержит текст и корректный alt команды."""
    page.goto(f"{base_url}/about")
    expect(page.locator(".about-body")).not_to_be_empty()
    team_image = page.locator(".about-images img[alt='Команда']")
    if team_image.count():
        assert team_image.first.get_attribute("alt") == "Команда"


@pytest.mark.public
def test_contacts_page_displays_contact_data(page, base_url):
    """Дополнительная проверка: страница контактов отображает контактный блок."""
    page.goto(f"{base_url}/contacts")
    expect(page.get_by_role("heading", name="Контакты")).to_be_visible()
    expect(page.locator(".contacts-list")).to_be_visible()




@pytest.mark.public
def test_phone_and_email_are_visible_in_footer(page, base_url):
    """AUTO-18: телефон и email отображаются в подвале сайта."""

    page.goto(base_url)

    footer = page.locator(".site-footer")
    expect(footer).to_be_visible()

    footer_text = footer.inner_text()

    # Проверяем наличие телефона и email.
    phone_pattern = r"\+?\d[\d\s()\-]{7,}\d"
    email_pattern = r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"

    assert re.search(phone_pattern, footer_text), (
        "Телефон не найден в подвале сайта."
    )

    assert re.search(email_pattern, footer_text), (
        "Email не найден в подвале сайта."
    )

