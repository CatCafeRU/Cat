'''
Автотесты: AUTO-14, AUTO-15
'''

import pytest
from playwright.sync_api import Page, expect, Browser
from auto_tests.const import BASE_URL

@pytest.fixture(scope="module")
def browser():
    """Фикстура: запускаем браузер один раз на все тесты"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()
        
@pytest.fixture(scope="module")
def page(browser: Browser):
    """Фикстура: создаём страницу браузера"""
    p = browser.new_page()
    p.goto(f"{BASE_URL}/")
    yield p
    p.close()

def test_carousel_has_navigation_buttons(page: Page):
    """Проверяем, что кнопки навигации карусели есть на странице (AUTO-14)"""
    prev_button = page.locator(".prev, [data-slide='prev'], button:has-text('‹')")
    next_button = page.locator(".next, [data-slide='next'], button:has-text('›')")
    
    expect(prev_button.first).to_be_attached()
    expect(next_button.first).to_be_attached()


def test_carousel_auto_switches_every_5_seconds(page: Page):
    """
    Ждём 6 секунд и проверяем, что активный слайд изменился.
    Это хрупкий тест — таймеры могут сбиваться (AUTO-15)
    """
    first_active = page.locator(".carousel-slide.active").first
    first_active_id = first_active.get_attribute("data-index") or first_active.text_content()[:30]
    
    page.wait_for_timeout(6000)
    
    new_active = page.locator(".carousel-slide.active").first
    new_active_id = new_active.get_attribute("data-index") or new_active.text_content()[:30]
    
    assert first_active_id != new_active_id, (
        "За 6 секунд карусель не переключилась — автопрокрутка не работает"
    )