/* Optional, device-local chapter shortcut. Does not touch account progress. */
(() => {
  'use strict';
  const storageKey = 'study-lab-last-chapter-v1';
  const exam = Object.freeze({ saa: 'SAA-C03', dva: 'DVA-C03', sap: 'SAP-C03', dop: 'DOP-C02' });
  const current = new URL(location.href);
  const validCourse = value => typeof value === 'string' && Object.hasOwn(exam, value);
  const validId = value => typeof value === 'string' && /^[a-z][a-z0-9-]{1,80}$/.test(value);
  const reset = () => {
    try { return JSON.parse(localStorage.getItem(storageKey)); } catch { return null; }
  };
  if (document.body.classList.contains('study-home')) {
    const link = document.querySelector('[data-place-link]');
    const verb = document.querySelector('[data-place-verb]');
    const title = document.querySelector('[data-place-title]');
    const caption = document.querySelector('[data-place-caption]');
    const detail = document.querySelector('[data-place-context]');
    if (!(link && verb && title && caption && detail)) return;
    const defaults = [link.href, title.textContent, caption.textContent, detail.textContent, verb.textContent];
    const render = () => {
      const item = reset();
      if (!item || !validCourse(item.course) || !validId(item.id) ||
          typeof item.title !== 'string' || !item.title || item.title.length > 120) {
        [link.href, title.textContent, caption.textContent, detail.textContent, verb.textContent] = defaults;
        return;
      }
      const url = new URL(item.course === 'saa' ? './saa.html' : './track.html', current);
      if (item.course !== 'saa') url.searchParams.set('course', item.course);
      url.hash = item.id;
      link.href = url;
      title.textContent = item.title;
      caption.textContent = exam[item.course] + ' · 上次打开的章节';
      detail.textContent = '只记录本机打开的章节，不影响账号进度。';
      verb.textContent = '继续学习';
    };
    render();
    addEventListener('pageshow', render);
    addEventListener('storage', event => { if (event.key === storageKey || event.key === null) render(); });
    return;
  }
  if (!document.body.classList.contains('study-reader')) return;
  const course = document.body.dataset.readingCourse || current.searchParams.get('course') || 'dva';
  if (!validCourse(course)) return;
  const updateChapter = () => {
    const id = location.hash.slice(1);
    document.querySelector('.reader-outline a[aria-current="location"]')?.removeAttribute('aria-current');
    document.querySelector('.reader-article [data-study-selected]')?.removeAttribute('data-study-selected');
    if (!validId(id)) return false;
    const chapter = document.getElementById(id);
    const link = document.querySelector('.reader-outline a[href="#' + id + '"]');
    if (!chapter || !link) return false;
    link.setAttribute('aria-current', 'location');
    chapter.setAttribute('data-study-selected', '');
    const title = chapter.querySelector('h2')?.textContent.trim();
    // The optional non-chapter course overview is highlighted, but not saved as progress.
    if (title && title.length <= 120) {
      try { localStorage.setItem(storageKey, JSON.stringify({ course, id, title })); } catch {}
    }
    return true;
  };
  addEventListener('hashchange', updateChapter);
  if (!updateChapter() && validId(current.hash.slice(1))) {
    const root = document.querySelector('#study-main');
    if (root) {
      const observer = new MutationObserver(() => { if (updateChapter()) observer.disconnect(); });
      observer.observe(root, {childList:true,subtree:true});
      setTimeout(() => observer.disconnect(), 6000);
    }
  }
})();
