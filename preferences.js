const prefs = {
  get(key, fallback) {
    try { return JSON.parse(localStorage.getItem(`brushroom.${key}`)) ?? fallback; }
    catch { return fallback; }
  },
  set(key, value) {
    try { localStorage.setItem(`brushroom.${key}`, JSON.stringify(value)); }
    catch { /* The current page still works when storage is unavailable. */ }
  },
};

const savedBrushes = prefs.get('favorites', []);
const favorites = new Set(Array.isArray(savedBrushes) ? savedBrushes : []);
function favoriteButton(button, brush, onChange = () => {}) {
  const update = () => {
    const saved = favorites.has(brush.id);
    button.setAttribute('aria-pressed', String(saved));
    button.setAttribute('aria-label', `收藏${brush.name}`);
    button.textContent = saved ? '♥ 已收藏' : '♡ 收藏';
  };
  button.addEventListener('click', () => {
    if (favorites.has(brush.id)) favorites.delete(brush.id);
    else favorites.add(brush.id);
    prefs.set('favorites', [...favorites]);
    update();
    onChange(favorites.has(brush.id));
  });
  update();
}

const themeOptions = ['system', 'light', 'dark'];
const theme = prefs.get('theme', 'system');
document.documentElement.dataset.theme = themeOptions.includes(theme) ? theme : 'system';
document.addEventListener('DOMContentLoaded', () => {
  const select = document.querySelector('#theme');
  select.value = document.documentElement.dataset.theme;
  select.addEventListener('change', () => {
    document.documentElement.dataset.theme = select.value;
    prefs.set('theme', select.value);
  });
});
