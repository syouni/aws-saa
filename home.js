/* Shared preference with Study Lab course pages; local system is the fallback. */
(function () {
  'use strict';
  const themeKey = 'study-lab-theme';
  const allowedThemes = new Set(['light', 'dark', 'system']);
  function readTheme() {
    try {
      const value = localStorage.getItem(themeKey);
      return allowedThemes.has(value) ? value : 'system';
    } catch (_error) {
      return 'system';
    }
  }
  function applyTheme(value) {
    if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
    else delete document.documentElement.dataset.theme;
  }
  applyTheme(readTheme());
  document.addEventListener('DOMContentLoaded', function () {
    const select = document.getElementById('lab-theme');
    if (!select) return;
    select.value = readTheme();
    select.closest('.theme-wrap').hidden = false;
    select.addEventListener('change', function () {
      const theme = allowedThemes.has(select.value) ? select.value : 'system';
      applyTheme(theme);
      try {
        localStorage.setItem(themeKey, theme);
      } catch (_error) {
        /* The current page still changes when storage is unavailable. */
      }
    });
    window.addEventListener('storage', function (event) {
      if (event.key !== themeKey && event.key !== null) return;
      const theme = readTheme();
      applyTheme(theme);
      select.value = theme;
    });
  });
})();
