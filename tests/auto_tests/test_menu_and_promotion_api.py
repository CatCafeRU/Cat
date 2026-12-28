'''
Автотесты: AUTO-2, AUTO-5, AUTO-19, AUTO-20, AUTO-22
'''

import pytest
import requests
from bs4 import BeautifulSoup
from auto_tests.const import BASE_URL

@pytest.fixture(scope="module")
def page():
    '''
    Фикстура, скачиваем один раз для дальнейшего использования
    '''
    response = requests.get(f"{BASE_URL}/menu")
    assert response.status_code == 200, f"Страница меню не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_menu_returns_200():
    '''
    Проверка, что страница меню работает (AUTO-2)
    '''
    response = requests.get(f"{BASE_URL}/menu")
    assert response.status_code == 200

def test_promotions_returns_200():
    '''
    Проверка, что страница акций работает (AUTO-5)
    '''
    response = requests.get(f"{BASE_URL}/promotions")
    assert response.status_code == 200

def test_menu_has_at_least_5_items(page):
    """
    Проверка, что у нас минимум 5 позиций в меню (AUTO-19)
    """
    menu_items = page.find_all(class_="menu-item")
    
    assert len(menu_items) >= 5, (
        f"В Меню найдено только {len(menu_items)} позиций, "
        "а должно быть минимум 5"
    )

def test_each_position_has_name_description_price(page):
    """Проверяем, что у каждой позиции меню есть название, описание, цена (AUTO-20)"""
    menu_items = page.find_all(class_="menu-item")
    
    assert len(menu_items) > 0, "Позиции меню не найдены"

    items_without_name, items_without_desc, items_without_price = [], [], []

    for i, item in enumerate(menu_items, start=1):
        name = item.find(class_="menu-name")
        if not name:
            items_without_name.append(item)

        desc = item.find(class_="menu-desc")
        if not desc:
            items_without_desc.append(item)

        price = item.find(class_="menu-price")
        if not price:
            items_without_price.append(price)

    
    assert not (items_without_price or
                items_without_desc or
                items_without_name), (
        f"Позиции меню не корректны"
    )


@pytest.fixture(scope="module")
def promotion_page():
    '''
    Фикстура, скачиваем один раз для дальнейшего использования
    '''
    response = requests.get(f"{BASE_URL}/promotions")
    assert response.status_code == 200, f"Страница акции не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_each_promotion_has_name_description(promotion_page):
    """Проверяем, что у каждой акции есть название, описание (AUTO-22)"""
    promo_card = promotion_page.find_all(class_="promo-card")
    
    assert len(promo_card) > 0, "Акции не найдены"

    promotion_without_name, promotion_without_desc = [], []

    for i, promotion in enumerate(promo_card, start=1):
        name = promotion.find('h1') or promotion.find('h2') or promotion.find('h3')
        if not name:
            promotion_without_name.append(promotion)

        desc = promotion.find("p") or promotion.find("div")
        if not desc:
            promotion_without_desc.append(promotion)
    
    assert not (promotion_without_name or
                promotion_without_desc), (
        f"Акции не корректны"
    )