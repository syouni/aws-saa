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
      caption.textContent = exam[item.course] + ' · 上次读到的章节';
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
  let scrollTimer, lastRecorded;
  const rememberChapter = chapter => {
    const id = chapter.id;
    if (id === lastRecorded) return;
    const title = chapter.querySelector('h2')?.textContent.trim();
    if (!title || title.length > 120) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify({ course, id, title }));
      lastRecorded = id;
    } catch {}
  };
  const outlineLink = id => validId(id) ? document.querySelector('.reader-outline a[href="#' + id + '"]') : null;
  // Native fragment navigation scrolls to a chapter but can leave focus on
  // BODY. Give keyboard and assistive activation the title as context;
  // pointer navigation and cold links keep their native behavior.
  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.detail !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest?.('.reader-outline a[href^="#"],.reader-progress a[href^="#"]');
    const fragment = link?.getAttribute('href');
    const id = fragment?.slice(1);
    if (!validId(id) || !outlineLink(id)) return;
    const section = document.getElementById(id);
    const heading = section?.matches('h2') ? section : section?.querySelector(':scope > h2');
    if (!heading?.closest('.reader-article')) return;
    const previous = document.activeElement;
    requestAnimationFrame(() => {
      const current = document.activeElement;
      if (location.hash !== fragment || !heading.isConnected ||
          ![previous,link,section,document.body].includes(current)) return;
      heading.tabIndex = -1;
      heading.dataset.readerFocus = '';
      heading.focus({preventScroll:true});
    });
  });
  const markChapter = (chapter) => {
    const prior = document.querySelector('.reader-outline a[aria-current="location"]');
    const link = chapter && outlineLink(chapter.id);
    if (prior !== link) {
      prior?.removeAttribute('aria-current');
      document.querySelector('.reader-article [data-study-selected]')?.removeAttribute('data-study-selected');
      link?.setAttribute('aria-current', 'location');
      chapter?.setAttribute('data-study-selected', '');
      dispatchEvent(new CustomEvent('study:reading-place', { detail: link ? chapter.id : null }));
    }
    if (link) rememberChapter(chapter);
  };
  const updateChapter = () => {
    const id = location.hash.slice(1);
    const chapter = outlineLink(id) && document.getElementById(id);
    clearTimeout(scrollTimer);
    markChapter(chapter || null);
    return Boolean(chapter);
  };
  addEventListener('hashchange', updateChapter);
  // Scrolling through the article without using the outline should also leave a
  // local bookmark. Sample once after the scroll settles, not on every frame.
  const rememberVisibleChapter = () => {
    if (document.visibilityState !== 'visible' || scrollY < 32) return;
    const anchor = location.hash.slice(1);
    const explicit = outlineLink(anchor) && document.getElementById(anchor);
    if (explicit && Math.abs(explicit.getBoundingClientRect().top) < Math.min(180, innerHeight * .25)) return;
    const top = innerHeight * .12, bottom = innerHeight * .76;
    let best, coverage = Math.min(120, innerHeight * .2);
    for (const section of document.querySelectorAll('.reader-article > :is(section.unit,section.lab-chapter)[id]')) {
      if (!outlineLink(section.id)) continue;
      const rect = section.getBoundingClientRect();
      const visible = Math.min(rect.bottom, bottom) - Math.max(rect.top, top);
      if (visible > coverage) { best = section; coverage = visible; }
    }
    markChapter(best || null);
  };
  addEventListener('storage', event => {
    if (event.key === storageKey || event.key === null) lastRecorded = undefined;
  });
  addEventListener('scroll', () => {
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(rememberVisibleChapter, 650);
  }, {passive:true});
  if (!updateChapter() && validId(current.hash.slice(1))) {
    const root = document.querySelector('#study-main');
    if (root) {
      const observer = new MutationObserver(() => { if (updateChapter()) observer.disconnect(); });
      observer.observe(root, {childList:true,subtree:true});
      setTimeout(() => observer.disconnect(), 6000);
    }
  }
})();
