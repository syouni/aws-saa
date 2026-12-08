(function(){
  'use strict';
  const themeKey='study-lab-theme', buttons=[...document.querySelectorAll('[data-theme-switch]')];
  const prefer=window.matchMedia('(prefers-color-scheme: dark)');
  let memoryTheme=null;
  const readingKeys=['network','compute','storage','database','security','resilience','cost','decision-workshop','recovery-workshop'];
  const currentTheme=()=>{try{return localStorage.getItem(themeKey)||memoryTheme||'system';}catch{return memoryTheme||'system';}};
  function reflect(){
    const value=currentTheme(),dark=value==='dark'||(value!=='light'&&prefer.matches);
    if(value==='dark'||value==='light')document.documentElement.dataset.theme=value;
    else delete document.documentElement.dataset.theme;
    document.body.toggleAttribute('data-study-dark',dark);
    if(dark)document.body.setAttribute('arco-theme','dark');else document.body.removeAttribute('arco-theme');
    for(const button of buttons){button.setAttribute('aria-pressed',String(dark));button.setAttribute('aria-label',dark?'切换到浅色主题':'切换到深色主题');button.title=button.getAttribute('aria-label');}
    return dark;
  }
  for(const b of buttons)b.addEventListener('click',()=>{
    memoryTheme=reflect()?'light':'dark';
    try{localStorage.setItem(themeKey,memoryTheme);}catch{}
    reflect();
  });
  prefer.addEventListener('change',reflect);
  window.addEventListener('storage',e=>{if(e.key===themeKey){memoryTheme=null;reflect();}});
  reflect();
  if(document.body.dataset.readingCourse!=='saa')return;
  const key='study-lab:read:v1:saa';
  let read=[];
  try{const d=JSON.parse(localStorage.getItem(key)||'[]');if(Array.isArray(d))read=d.filter(id=>readingKeys.includes(id));}catch{}
  const done=new Set(read), progress=document.getElementById('saa-read-progress');
  function progressText(){if(progress){progress.hidden=false;progress.textContent='已读 '+done.size+'／'+readingKeys.length+' 章 · 本机记录';}}
  for(const id of readingKeys){
    const section=document.getElementById(id);if(!section)continue;
    const b=document.createElement('button');b.type='button';b.className='saa-mark';
    function reflectMark(){b.textContent=done.has(id)?'已读 · 点此取消':'标记这章已读';b.setAttribute('aria-pressed',String(done.has(id)));}
    b.addEventListener('click',()=>{if(done.has(id))done.delete(id);else done.add(id);try{localStorage.setItem(key,JSON.stringify([...done]));}catch{};reflectMark();progressText();});
    reflectMark();section.append(b);
  }
  progressText();
})();