(() => {
  'use strict';
  const list = document.getElementById('glossary');
  const input = document.getElementById('saa-term-query');
  const count = document.getElementById('saa-term-count');
  if (!list || !input || !count) return;
  const clear = document.getElementById('saa-term-clear');
  const norm = window.StudyGlossary?.normalize || (text => text.normalize('NFKC').toLowerCase());
  const groups = [...list.querySelectorAll('.term-group')].map(group => ({
    group,
    terms: [...group.querySelectorAll('.terms > div')].map(term => ({
      term, search: norm([...term.querySelectorAll('dt,strong,dd span')].map(part => part.textContent).join(' '))
    }))
  }));
  const total = groups.reduce((n, { terms }) => n + terms.length, 0);
  const update = () => {
    const query = norm(input.value.trim()).split(/\s+/).filter(Boolean);
    if (clear)clear.disabled=!input.value;
    let visible = 0;
    for (const {group, terms} of groups) {
      let matches = 0;
      for (const {term, search} of terms) {
        const match = query.every(word => search.includes(word));
        term.hidden = !match;
        if (match) matches++;
      }
      group.hidden = !matches;
      visible += matches;
    }
    count.textContent = visible ? '显示 '+visible+' / '+total+' 项' : '没有匹配的术语，试试更短的关键词。';
  };
  const reset = () => {
    input.value='';
    update();
    input.focus({preventScroll:true});
  };
  clear?.addEventListener('click',reset);
  input.addEventListener('input',update);
  input.addEventListener('keydown',event=>{
    if (event.key!=='Escape'||event.isComposing||!input.value) return;
    event.preventDefault();
    reset();
  });
  let activeReference;
  const termsByHash = new Map(groups.flatMap(({terms}) => terms.map(({term}) => ['#'+term.id, term])));
  const plainClick = event => !event.defaultPrevented && event.button === 0 &&
    !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
  const clearReference = () => {
    if (!activeReference) return;
    const {term, back, keyboard} = activeReference;
    back.remove();
    if (keyboard) for (const attr of ['tabindex','aria-label','role']) term.removeAttribute(attr);
    activeReference = null;
  };
  const revealTerm = term => {
    if (!term?.hidden) return false;
    input.value = '';
    update();
    return true;
  };

  document.addEventListener('click', event => {
    if (!plainClick(event)) return;
    const origin = event.target.closest?.('.reader-article a.term-ref[href^="#term-"]');
    const hash = origin?.getAttribute('href');
    const source = origin?.closest('section.unit[id]');
    const term = termsByHash.get(hash);
    const definition = term?.querySelector('dd');
    if (!source || source === list || !definition) return;
    clearReference();
    revealTerm(term);

    // Prepare the real target before the browser's native fragment navigation.
    // This also keeps an immediate Tab inside the definition, without extra tab stops.
    const keyboard = event.detail === 0;
    if (keyboard) {
      term.tabIndex = -1;
      term.setAttribute('role','group');
      term.setAttribute('aria-label',term.querySelector('dt')?.textContent.trim() || '');
    }
    const back = document.createElement('a');
    const chapter = '#'+source.id;
    back.href = chapter;
    back.className = 'reader-term-return';
    back.textContent = '回到刚才的阅读位置';
    definition.append(back);
    activeReference = {term,back,keyboard,hash};
    back.addEventListener('click', event => {
      if (!plainClick(event)) return;
      const keyboardBack = event.detail === 0;
      requestAnimationFrame(() => {
        if (location.hash !== chapter || !origin.isConnected ||
            ![document.body,source,back,origin].includes(document.activeElement)) return;
        if (keyboardBack) origin.focus({preventScroll:true});
        origin.scrollIntoView({block:'center',behavior:'instant'});
      });
    });
  });
  addEventListener('hashchange', () => {
    const hash = location.hash;
    if (activeReference?.hash === hash) return;
    clearReference();
    const term = termsByHash.get(hash);
    if (revealTerm(term)) requestAnimationFrame(() => {
      if (location.hash === hash) term.scrollIntoView({block:'start',behavior:'instant'});
    });
  });
  input.closest('.saa-term-search').hidden = false;
  update();
})();
