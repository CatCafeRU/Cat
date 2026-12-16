'''
Автотесты: AUTO-4, AUTO-27, AUTO-28, AUTO-29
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
    response = requests.get(f"{BASE_URL}/news")
    assert response.status_code == 200, f"Страница cats не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_news_returns_200():
    '''
    Проверка, что страница news работает (AUTO-4)
    '''
    response = requests.get(f"{BASE_URL}/news")
    assert response.status_code == 200


def test_news_has_at_least_3_items(page):
    """
    Проверка, что у нас минимум 3 новости (AUTO-27)
    """
    news = page.find_all('article')
    
    assert len(news) >= 3, (
        f"В news найдено только {len(news)} новостей, "
        "а должно быть минимум 3"
    )

def test_each_news_has_name_desc_date(page):
    """Проверяем, что у новости есть заголовок, описание, дата (AUTO-28)"""
    items = page.find_all('article')
    
    assert len(items) > 0, "news не найдены"

    items_without_name, items_without_desc, items_without_date = [], [], []

    for i, item in enumerate(items, start=1):
        name = item.find('h2')
        if not name:
            items_without_name.append(item)

        desc = item.find('p')
        if not desc:
            items_without_desc.append(item)

        photo = item.find('time')
        if not photo:
            items_without_date.append(photo)

    
    assert not (items_without_name or
                items_without_desc or
                items_without_date), (
        f"Новости не корректны"
    )


def test_each_news_has_link(page):
    """Проверяем, что у каждой новости есть ссылка на "Подробнее" (AUTO-29)""" 
    items = page.find_all('article')
    
    assert len(items) > 0, "news не найдены"

    items_without_correct_link, items_without_link = [], []

    for i, item in enumerate(items, start=1):
        link = item.find('a')
        href = link.get('href')

        if not href:
            items_without_link.append(item)

        response = requests.get(f"{BASE_URL}/{href}")
        if response.status_code != 200:
            items_without_correct_link.append(item)

    
    assert not (items_without_correct_link or
                items_without_link), (
        f"Новости не корректны"
    )