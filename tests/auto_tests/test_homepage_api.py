'''
Автотесты: AUTO-1, AUTO-12, AUTO-13
'''


import pytest
import requests
from bs4 import BeautifulSoup
from auto_tests.const import BASE_URL

@pytest.fixture(scope="module")
def homepage():
    '''
    Фикстура, скачиваем один раз для дальнейшего использования
    '''
    response = requests.get(f"{BASE_URL}/")
    assert response.status_code == 200, f"Главная страница не доступна, код: {response.status_code}"
    return BeautifulSoup(response.text, "html.parser")


def test_homepage_returns_200():
    '''
    Проверка, что главная страница работает (AUTO-1)
    '''
    response = requests.get(f"{BASE_URL}/")
    assert response.status_code == 200

def test_carousel_has_at_least_3_slides(homepage):
    """
    Проверка, что у нас минимум 3 слайда в карусели (AUTO-12)
    """
    slides = homepage.select(".carousel-slide")
    
    assert len(slides) >= 3, (
        f"В карусели найдено только {len(slides)} слайд(ов), "
        "а должно быть минимум 3"
    )

def test_each_slide_has_caption(homepage):
    """Проверяем, что у каждой картинки в карусели есть alt (AUTO-13)"""
    slides = homepage.select(".carousel-slide")
    
    assert len(slides) > 0, "Слайды не найдены"
    
    slides_without_caption = []
    for i, slide in enumerate(slides, start=1):
        img = slide.find("img")
        caption = slide.find(class_="caption") or slide.find("figcaption") or slide.find("p")
        
        has_alt = img and img.get("alt", "").strip()
        has_caption = caption and caption.get_text(strip=True)
        
        if not (has_alt or has_caption):
            slides_without_caption.append(i)
    
    assert not slides_without_caption, (
        f"У слайдов №{slides_without_caption} нет ни alt, ни текстовой подписи"
    )




'''
TODO: AUTO-16, AUTO-17, AUTO-18
'''