'''
Автотесты: AUTO-3, AUTO-23, AUTO-24, AUTO-25, AUTO-26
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
    response = requests.get(f"{BASE_URL}/cats")
    assert response.status_code == 200, f"Страница cats не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_cats_returns_200():
    '''
    Проверка, что страница cats работает (AUTO-3)
    '''
    response = requests.get(f"{BASE_URL}/cats")
    assert response.status_code == 200


def test_cats_has_at_least_3_items(page):
    """
    Проверка, что у нас минимум 3 кота (AUTO-23)
    """
    cats = page.find_all(class_="cat-card")
    
    assert len(cats) >= 3, (
        f"В cats найдено только {len(cats)} котов, "
        "а должно быть минимум 3"
    )

def test_each_cat_has_name_desc_photo(page):
    """Проверяем, что у каждого кота есть имя, описание, фото (AUTO-25)"""
    cats = page.find_all(class_="cat-card")
    
    assert len(cats) > 0, "Коты не найдены"

    cats_without_name, cats_without_desc, cats_without_photo = [], [], []

    for i, item in enumerate(cats, start=1):
        name = item.find('h3')
        if not name:
            cats_without_name.append(item)

        desc = item.find('p')
        if not desc:
            cats_without_desc.append(item)

        photo = item.find('img')
        if not photo:
            cats_without_photo.append(photo)

    
    assert not (cats_without_name or
                cats_without_desc or
                cats_without_photo), (
        f"Карточки с котами не корректны"
    )


def test_each_cat_has_alt(page):
    """Проверяем, что у каждой фотки есть alt (AUTO-26)""" 
    imgs_without_alt = page.find_all("img", alt=None)  # нет атрибута alt
    imgs_with_empty_alt = page.find_all("img", alt="")  # атрибут есть, но пустой


    assert not (imgs_with_empty_alt or imgs_without_alt), (
            f"Нет fallback текста"
        )