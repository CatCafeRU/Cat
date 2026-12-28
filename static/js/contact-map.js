// A blocked cross-origin iframe may still emit "load". Probe first and keep
// the address and direct link available even without a network connection.
async function showMap(frame) {
  const panel = frame.closest('.map-panel');
  const status = panel.querySelector('.map-status');
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6000);
  try {
    await fetch(frame.dataset.src, {
      mode: 'no-cors',
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      signal: controller.signal,
    });
    frame.src = frame.dataset.src;
    frame.hidden = false;
  } catch {
    status.textContent = document.documentElement.lang === 'en'
      ? 'Map unavailable. Address — ' : 'Карта недоступна. Адрес кафе — ';
  } finally {
    clearTimeout(timer);
  }
}

const maps = document.querySelectorAll('.map-panel iframe');
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      observer.unobserve(entry.target);
      showMap(entry.target.querySelector('iframe'));
    }
  }, {rootMargin: '300px'});
  maps.forEach(frame => observer.observe(frame.closest('.map-panel')));
} else {
  maps.forEach(showMap);
}
