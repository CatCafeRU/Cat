document.querySelectorAll('.promo-banners').forEach((section) => {
  // The legacy stylesheet gives banners a display value, so set it explicitly when closing.
  const close = (banner) => {
    banner.hidden = true;
    banner.style.display = 'none';
    section.hidden = !section.querySelector('.promo-banner:not([hidden])');
  };

  section.querySelectorAll('.promo-banner').forEach((banner) => {
    const title = banner.querySelector('h3').textContent.trim();
    const key = 'catcafe:closed-promotion:' + banner.dataset.offer;
    try {
      if (sessionStorage.getItem(key)) {
        close(banner);
        return;
      }
    } catch (error) {
      // The control still works if browser storage is disabled.
    }

    const button = document.createElement('button');
    button.type = 'button';
    const english = document.documentElement.lang === 'en';
    button.textContent = english ? 'Close' : 'Закрыть';
    button.setAttribute('aria-label', (english ? 'Close offer «' : 'Закрыть уведомление «') + title + '»');
    button.addEventListener('click', () => {
      close(banner);
      try {
        sessionStorage.setItem(key, '1');
      } catch (error) {
        // Closing the banner does not depend on browser storage.
      }
    });
    banner.append(button);
  });
});
