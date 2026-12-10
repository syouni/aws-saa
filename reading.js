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
  const toast=document.getElementById('reading-toast');
  let toastTimer;
  function readingFeedback(marked,state){
    if(!toast)return;
    const messages={
      guest:['✓','阅读记录已更新','仅当前浏览器'],
      cloud:['✓','阅读进度已同步','其他设备登录后可接着读'],
      queued:['…','阅读记录待同步','已暂存于此浏览器，可联网后同步'],
      volatile:['!','阅读记录尚未保存','同步前请勿关闭此页面'],
      unsaved:['!','阅读记录未保存','浏览器无法保存，刷新后不会保留']
    };
    const [symbol,heading,note]=messages[state]||messages.unsaved;
    clearTimeout(toastTimer);
    const icon=document.createElement('span'), message=document.createElement('span');
    const title=document.createElement('strong'), detail=document.createElement('small');
    icon.className='reading-toast-icon';
    icon.setAttribute('aria-hidden','true');
    icon.textContent=symbol;
    title.textContent=heading;
    detail.textContent=(marked?'已标记为已读':'已取消已读')+' · '+note;
    message.append(title,detail);
    toast.replaceChildren(icon,message);
    toastTimer=setTimeout(()=>toast.replaceChildren(),2700);
  }
  if(toast)window.studyLabReadingFeedback=readingFeedback;
  if(document.body.dataset.readingCourse!=='saa')return;
  const progress=document.getElementById('saa-read-progress');
  const marks=new Map();
  let reading;
  for(const id of readingKeys){
    const section=document.getElementById(id);if(!section)continue;
    const b=document.createElement('button');b.type='button';b.className='saa-mark';
    b.disabled=true;
    b.textContent='标记这章已读';
    b.setAttribute('aria-pressed','false');
    b.addEventListener('click',()=>reading?.toggle(id));
    marks.set(id,b);
    const chapter=window.StudySaaChapters?.lookup(id);
    if (!chapter) { section.append(b); continue; }
    const actions=document.createElement('div');
    actions.className='saa-chapter-actions';
    const quiz=document.createElement('a');
    const params=new URLSearchParams({set:chapter.group,from:chapter.id});
    quiz.href='./practice.html?'+params.toString();
    quiz.textContent='练这章相关题';
    quiz.setAttribute('aria-label','练这章相关题：'+chapter.title);
    actions.append(quiz,b);
    section.append(actions);
  }
  reading=window.studyReadingProgress?.start({
    track:'saa',chapterIds:[...marks.keys()],mount:document.getElementById('reading-sync'),
    loginHref:'./account.html?mode=login&return='+encodeURIComponent(location.pathname+location.hash),
    onChange(ids,ready){
      const done=new Set(ids);
      if(progress){progress.hidden=false;progress.textContent='已读 '+done.size+'／'+marks.size+' 章';}
      for(const [id,b] of marks){
        b.disabled=!ready;
        b.textContent=done.has(id)?'已读 · 点此取消':'标记这章已读';
        b.setAttribute('aria-pressed',String(done.has(id)));
      }
    }
  });
})();
