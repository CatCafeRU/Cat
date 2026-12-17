// Cross-origin iframes can fire load even when the browser blocked the map.
// Keep the address visible and check connectivity before showing the frame.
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
    status.textContent = 'Карта недоступна. Адрес кафе — ';
  } finally {
    clearTimeout(timer);
  }
}

const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    showMap(entry.target.querySelector('iframe'));
  }
}, {rootMargin: '300px'});
document.querySelectorAll('.map-panel').forEach(panel => observer.observe(panel));
