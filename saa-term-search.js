(() => {
  'use strict';
  const list = document.getElementById('glossary');
  const input = document.getElementById('saa-term-query');
  const count = document.getElementById('saa-term-count');
  if (!list || !input || !count) return;
  const norm = text => text.normalize('NFKC').toLowerCase();
  const groups = [...list.querySelectorAll('.term-group')].map(group => ({
    group,
    terms: [...group.querySelectorAll('.terms > div')].map(term => ({
      term, search: norm([...term.querySelectorAll('dt,strong,dd span')].map(part => part.textContent).join(' '))
    }))
  }));
  const total = groups.reduce((n, { terms }) => n + terms.length, 0);
  const update = () => {
    const query = norm(input.value.trim()).split(/\s+/).filter(Boolean);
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
  input.addEventListener('input', update);
  addEventListener('hashchange', () => {
    const id = location.hash.slice(1);
    const destination = document.getElementById(id);
    if (!destination || !destination.id.startsWith('term-') || !destination.hidden) return;
    input.value = '';
    update();
    requestAnimationFrame(() => destination.scrollIntoView({block:'start'}));
  });
  input.closest('.saa-term-search').hidden = false;
  update();
})();
