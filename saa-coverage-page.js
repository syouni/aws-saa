'use strict';
(function(){
  const node=(tag,text,clazz)=>{
    const el=document.createElement(tag);
    if(text)el.textContent=text;
    if(clazz)el.className=clazz;
    return el;
  };
  const root=document.getElementById('coverage-domains');
  if(!root || !Array.isArray(window.SAA_COVERAGE)) return;
  for(const d of window.SAA_COVERAGE){
    const domain=node('section',null,'domain');
    const heading=node('h2',`${d.domain} · ${d.title}`);
    heading.append(node('span',`${d.weight}%`,'weight'));
    const source=node('a','AWS 官方任务说明','guide-link');
    source.href='https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-associate-03/solutions-architect-associate-03-domain'+d.domain+'.html';
    source.target='_blank'; source.rel='noopener noreferrer';
    domain.append(heading,source);
    for(const t of d.tasks){
      const row=node('article',null,'task');
      const taskKey='guide-'+t.id.replace('.','-');
      row.id=taskKey;row.tabIndex=-1;
      row.setAttribute('aria-labelledby',taskKey+'-title');
      const title=node('h3',`${t.id} ${t.title}`);title.id=taskKey+'-title';
      const copy=node('p',t.skills);
      const button=node('a',`练 ${t.ids.length} 道代表题`,'practice-link');
      button.href='./practice.html?set='+taskKey+'&from='+taskKey;
      row.append(title,copy,button);
      domain.append(row);
    }
    root.append(domain);
  }
  window.StudyCoverageFind?.mount(root);
  const anchor = location.hash;
  if (/^#guide-[1-9][0-9]*-[1-9][0-9]*$/.test(anchor)) {
    requestAnimationFrame(() => {
      if (location.hash !== anchor) return;
      const task = document.getElementById(anchor.slice(1));
      task?.focus({preventScroll:true});
      task?.scrollIntoView({block:'start',behavior:'instant'});
    });
  }
})();
