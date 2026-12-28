"""AUTO-ID в модуле: AUTO-1—AUTO-11 (AUTO-11 разделён на два требования)."""

import pytest


PUBLIC_PAGES = [
    ("/", "AUTO-1"),
    ("/menu", "AUTO-2"),
    ("/cats", "AUTO-3"),
    ("/news", "AUTO-4"),
    ("/promotions", "AUTO-5"),
    ("/about", "AUTO-6"),
    ("/contacts", "AUTO-7"),
    ("/admin/login", "AUTO-8"),
]


@pytest.mark.public
@pytest.mark.parametrize(("path", "auto_id"), PUBLIC_PAGES)
def test_public_pages_return_200(page, base_url, path, auto_id):
    """AUTO-1—AUTO-8: публичные страницы и форма входа доступны."""
    response = page.goto(f"{base_url}{path}")
    assert response is not None, f"{auto_id}: сервер не вернул HTTP-ответ"
    assert response.status == 200, f"{auto_id}: {path} вернул {response.status}"


@pytest.mark.admin
def test_admin_without_session_redirects_to_login(page, base_url):
    """AUTO-9: без авторизации /admin перенаправляет на страницу входа."""
    response = page.goto(f"{base_url}/admin")
    assert response is not None
    assert response.status in (200, 302, 303)
    assert page.url.rstrip("/").endswith("/admin/login")


@pytest.mark.public
def test_favicon_is_not_missing(page, base_url):
    """AUTO-10: favicon не должен возвращать 404."""
    response = page.request.get(f"{base_url}/favicon.ico")
    assert response.status != 404


@pytest.mark.public
def test_navigation_links_do_not_return_404(page, base_url):
    """AUTO-11 (проверка меню): ссылки основного меню не ведут на 404."""
    page.goto(base_url)
    links = page.locator("header .nav a")
    assert links.count() > 0
    urls = []
    for link in links.all():
        href = link.get_attribute("href")
        if href:
            urls.append(href)

    assert urls, "В основном меню нет ссылок"
    for href in urls:
        target = href if href.startswith(("http://", "https://")) else f"{base_url}{href}"
        response = page.request.get(target)
        assert response.status != 404, f"Ссылка {href} вернула 404"
