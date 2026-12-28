'''
Автотесты: AUTO-6, AUTO-30, AUTO-31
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
    response = requests.get(f"{BASE_URL}/about")
    assert response.status_code == 200, f"Страница about не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_about_returns_200():
    '''
    Проверка, что страница about работает (AUTO-6)
    '''
    response = requests.get(f"{BASE_URL}/about")
    assert response.status_code == 200


def test_about_has_company_desc(page):
    """
    Проверка, что у нас есть описание компании (AUTO-30)
    """
    desc = page.find(class_="about-body")
    
    assert desc, (
        "Нет описания компании"
    )


def test_each_promotion_has_name_description(page):
    """Проверяем, что у каждой фотки есть alt (AUTO-31)""" 
    imgs_without_alt = page.find_all("img", alt=None)  # нет атрибута alt
    imgs_with_empty_alt = page.find_all("img", alt="")  # атрибут есть, но пустой


    assert not (imgs_with_empty_alt or imgs_without_alt), (
            f"Нет fallback текста"
        )