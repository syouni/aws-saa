(function () {
  'use strict';
  const mount = document.querySelector('[data-exam-nav]');
  if (!mount) return;

  const routes = {
    saa: { coverage:'./saa-coverage.html', code:'SAA-C03', name:'解决方案架构师', learn:'./saa.html', practice:'./practice.html', mock:'./mock.html' },
    dva: { coverage:'./track-coverage.html?course=dva', code:'DVA-C03', name:'开发人员', learn:'./track.html?course=dva', practice:'./track-practice.html?course=dva' },
    sap: { coverage:'./track-coverage.html?course=sap', code:'SAP-C03', name:'架构师专业级', learn:'./track.html?course=sap', practice:'./track-practice.html?course=sap' },
    dop: { coverage:'./track-coverage.html?course=dop', code:'DOP-C02', name:'DevOps 专业级', learn:'./track.html?course=dop', practice:'./track-practice.html?course=dop' }
  };
  const params = new URLSearchParams(location.search);
  const page = mount.dataset.examNav;
  const trackPage = page.startsWith('track-');
  const slug = trackPage ? params.get('course') : 'saa';
  if (trackPage && slug === 'saa') return;
  if (!Object.hasOwn(routes, slug)) return;
  const route = routes[slug];
  const mode = trackPage ? page.slice(6) : page;
  if (!['learn','practice','mock','coverage'].includes(mode)) return;

  const make = (tag, className, label) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (label) node.textContent = label;
    return node;
  };
  const link = (text, href) => {
    const node = make('a', '', text);
    node.href = href;
    return node;
  };
  const examNav = make('nav', 'exam-nav__exams');
  examNav.setAttribute('aria-label', '切换考试');
  const exams = make('div', 'exam-nav__grid');
  const examLinks = new Map();
  for (const [key, exam] of Object.entries(routes)) {
    const active = key === slug;
    const node = active ? make('span') : link('', exam.learn);
    if (!active) examLinks.set(key, node);
    node.className = 'exam-nav__exam';
    node.dataset.exam = key;
    if (active) node.setAttribute('aria-current', 'true');
    node.append(make('strong', '', exam.code), make('span', '', exam.name));
    exams.append(node);
  }
  examNav.append(make('p','exam-nav__label','切换考试'), exams);

  const viewNav = make('nav', 'exam-nav__views');
  viewNav.setAttribute('aria-label', route.code + ' 内容导航');
  const modeName = {learn:'教程', practice:'刷题', mock:'限时模拟', coverage:'考纲导览'};
  viewNav.append(make('p','exam-nav__label','当前：' + route.code + ' · ' + modeName[mode]));
  const views = make('div','exam-nav__tabs');
  const references = make('div','exam-nav__tabs exam-nav__references');
  references.setAttribute('role', 'group');
  references.setAttribute('aria-label', '教程内参考资料');
  const accountQuery = params.get('account') === 'register' ? (slug === 'saa' ? '?' : '&') + 'account=register' : '';
  const intra = id => (mode === 'learn' ? '' : route.learn) + '#' + id;
  const options = [
    ['learn','教程',intra('chapters')], ['practice','刷题',route.practice + accountQuery], ['coverage','考纲导览',route.coverage],
    ['glossary','缩写速查',intra('glossary')], ['resources','中文资料',intra('resources')]
  ];
  if (route.mock) options.splice(2, 0, ['mock','限时模拟',route.mock]);
  for (const [key, title, href] of options) {
    const node = link(title, href);
    node.dataset.view = key;
    // Re-selecting the current page does not discard a filter or restart the view.
    if (key === 'practice' || key === 'mock' || key === 'coverage') node.addEventListener('click', event => {
      if (node.getAttribute('aria-current') === 'page' &&
          !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) event.preventDefault();
    });
    (key === 'glossary' || key === 'resources' ? references : views).append(node);
  }
  function renderCurrentView() {
    const hash = location.hash.slice(1);
    const section = hash === 'resources' ? 'resources' :
      hash === 'glossary' || (slug === 'saa' && /^term-[a-z0-9-]+$/.test(hash) && document.getElementById(hash)) ? 'glossary' : '';
    const current = mode === 'learn' && section ? section : mode;
    // Keep the current view when changing exams; mock is only available for SAA.
    for (const [key, node] of examLinks) {
      const exam = routes[key];
      node.href = mode === 'coverage' ? exam.coverage : mode === 'learn' ? exam.learn + (section ? '#' + section : hash === 'chapters' ? '#chapters' : '') : exam.practice + (params.get('account') === 'register' ? (key === 'saa' ? '?' : '&') + 'account=register' : '');
    }
    for (const node of [...views.children, ...references.children]) {
      if (node.dataset.view === current) node.setAttribute('aria-current', 'page');
      else node.removeAttribute('aria-current');
    }
  }
  renderCurrentView();
  window.addEventListener('hashchange', renderCurrentView);
  viewNav.append(views, references);
  mount.replaceChildren(examNav,viewNav);
  mount.hidden = false;
  if (mode === 'learn' && typeof IntersectionObserver !== 'undefined') {
    mount.id = 'exam-navigation';
    mount.tabIndex = -1;
    const back = link('考试导航 ↑', '#exam-navigation');
    back.className = 'exam-nav-back';
    back.hidden = true;
    document.body.append(back);
    const reader = document.getElementById('study-main');
    const actionable = 'a[href],button:not([disabled]),summary,select:not([disabled]),input:not([disabled]),textarea:not([disabled])';
    // The shortcut has lower priority than the chapter's actual controls.
    const points = [[.5,.5],[.1,.1],[.9,.1],[.1,.9],[.9,.9],[.5,.1],[.5,.9],[.1,.5],[.9,.5]];
    let collisionFrame = 0;
    const checkCollision = () => {
      if (collisionFrame || !reader || typeof document.elementsFromPoint !== 'function') return;
      collisionFrame = requestAnimationFrame(() => {
        collisionFrame = 0;
        if (back.hidden || document.activeElement === back) {
          back.removeAttribute('data-yield-to-reader');
          return;
        }
        const box = back.getBoundingClientRect();
        const coversControl = points.some(([x,y]) =>
          document.elementsFromPoint(box.left + box.width*x,box.top + box.height*y).some(node => {
            const control = node.closest(actionable);
            return control && reader.contains(control);
          })
        );
        back.toggleAttribute('data-yield-to-reader',coversControl);
      });
    };
    const observer = new IntersectionObserver(([entry]) => {
      back.hidden = entry.isIntersecting || entry.boundingClientRect.bottom >= 0;
      checkCollision();
    });
    observer.observe(mount);
    addEventListener('scroll', checkCollision, {passive:true});
    addEventListener('resize', checkCollision);
    addEventListener('hashchange', checkCollision);
    back.addEventListener('blur', checkCollision);
    back.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      // Returning to the controls must not discard the current reference URL.
      mount.focus({preventScroll:true});
      mount.scrollIntoView({block:'start',behavior:'instant'});
    });
  }
})();
