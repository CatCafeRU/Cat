window.addEventListener('pageshow', (event) => {
  if (event.persisted) window.location.reload();
});

document.querySelectorAll('.admin-form input[type="file"]').forEach((input) => {
  input.addEventListener('change', () => {
    const tooLarge = input.files[0]?.size > 5 * 1024 * 1024;
    input.setCustomValidity(tooLarge ? 'Файл слишком большой. Выбери изображение до 5 МБ.' : '');
    if (tooLarge) input.reportValidity();
  });
});
