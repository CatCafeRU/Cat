document.querySelectorAll('[data-choice]').forEach(select => {
  const extra = document.getElementById('new_' + select.name);
  const translation = document.querySelector('[name="category_en"]');
  function update(changed) {
    const adding = select.value === '__new__';
    extra.hidden = !adding;
    extra.required = adding;
    extra.disabled = !adding;
    if (changed && select.name === 'category' && translation) {
      translation.value = select.selectedOptions[0]?.dataset.en || '';
    }
    if (adding && changed) extra.focus();
  }
  select.addEventListener('change', () => update(true));
  update(false);
});

const toggle = document.querySelector('#show-password');
if (toggle) {
  const password = document.querySelector('#password');
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    const visible = password.type === 'password';
    password.type = visible ? 'text' : 'password';
    toggle.setAttribute('aria-label', visible ? 'Скрыть пароль' : 'Показать пароль');
    toggle.setAttribute('aria-pressed', String(visible));
  });
}

document.querySelectorAll('input[type=file]').forEach(input => {
  const preview = input.parentElement.querySelector('[data-preview]');
  if (!preview) return;
  const original = preview.getAttribute('src');
  let url;
  input.addEventListener('change', () => {
    if (url) URL.revokeObjectURL(url);
    const file = input.files[0];
    input.setCustomValidity('');
    if (file && file.size > 5 * 1024 * 1024) {
      input.setCustomValidity('Файл слишком большой. Выбери изображение до 5 МБ.');
      input.reportValidity();
    }
    url = file && input.validity.valid ? URL.createObjectURL(file) : null;
    preview.hidden = !(url || original);
    if (preview.hidden) preview.removeAttribute('src');
    else preview.src = url || original;
  });
  preview.addEventListener('error', () => {
    preview.hidden = true;
    if (url) {
      input.setCustomValidity('Не удалось открыть изображение.');
      input.reportValidity();
    }
  });
});
