(function () {
  'use strict';
  const mount = document.querySelector('[data-exam-nav]');
  if (!mount) return;

  const routes = {
    saa: { code:'SAA-C03', name:'解决方案架构师', learn:'./saa.html', practice:'./practice.html', mock:'./mock.html' },
    dva: { code:'DVA-C03', name:'开发人员', learn:'./track.html?course=dva', practice:'./track.html?course=dva&view=practice' },
    sap: { code:'SAP-C03', name:'架构师专业级', learn:'./track.html?course=sap', practice:'./track.html?course=sap&view=practice' },
    dop: { code:'DOP-C02', name:'DevOps 专业级', learn:'./track.html?course=dop', practice:'./track.html?course=dop&view=practice' }
  };
  const params = new URLSearchParams(location.search);
  const page = mount.dataset.examNav;
  const slug = page === 'track' ? params.get('course') : 'saa';
  if (!Object.hasOwn(routes, slug)) return;
  const route = routes[slug];
  const mode = page === 'track' ? (params.get('view') === 'practice' ? 'practice' : 'learn') : page;
  if (!['learn','practice','mock'].includes(mode)) return;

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
  for (const [key, exam] of Object.entries(routes)) {
    const active = key === slug;
    // Stay in question practice when switching exams from practice or a mock.
    const node = active ? make('span') : link('', mode === 'learn' ? exam.learn : exam.practice);
    node.className = 'exam-nav__exam';
    node.dataset.exam = key;
    if (active) node.setAttribute('aria-current', 'true');
    node.append(make('strong', '', exam.code), make('span', '', exam.name));
    exams.append(node);
  }
  examNav.append(make('p','exam-nav__label','切换考试'), exams);

  const viewNav = make('nav', 'exam-nav__views');
  viewNav.setAttribute('aria-label', route.code + ' 内容导航');
  viewNav.append(make('p','exam-nav__label',route.code + ' 内容'));
  const views = make('div','exam-nav__tabs');
  const intra = id => (mode === 'learn' ? '' : route.learn) + '#' + id;
  const options = [
    ['learn','教程',route.learn], ['practice','刷题',route.practice],
    ['glossary','缩写速查',intra('glossary')], ['resources','中文资料',intra('resources')]
  ];
  if (route.mock) options.splice(2, 0, ['mock','限时模拟',route.mock]);
  for (const [key, title, href] of options) {
    const node = link(title, href);
    node.dataset.view = key;
    // Re-selecting the current page does not discard a filter or restart the view.
    if (!['glossary','resources'].includes(key)) node.addEventListener('click', event => {
      if (node.getAttribute('aria-current') === 'page' &&
          !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) event.preventDefault();
    });
    views.append(node);
  }
  function renderCurrentView() {
    const hash = location.hash.slice(1);
    const current = mode === 'learn' && ['glossary','resources'].includes(hash) ? hash : mode;
    for (const node of views.children) {
      if (node.dataset.view === current) node.setAttribute('aria-current', 'page');
      else node.removeAttribute('aria-current');
    }
  }
  renderCurrentView();
  window.addEventListener('hashchange', renderCurrentView);
  viewNav.append(views);
  mount.replaceChildren(examNav,viewNav);
  mount.hidden = false;
})();
