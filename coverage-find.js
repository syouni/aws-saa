(() => {
  'use strict';
  const taskHash=/^#guide-[1-9][0-9]*-[1-9][0-9]*$/;
  const fold=text=>text.normalize('NFKC').toLowerCase();
  const words=text=>fold(text).split(/[\p{P}\s]+/u).filter(Boolean);

  function mount(root) {
    const form=document.getElementById('coverage-find');
    const field=document.getElementById('coverage-query');
    const clear=document.getElementById('coverage-clear');
    const status=document.getElementById('coverage-find-count');
    if(!root || !form || !field || !clear || !status)return;
    const groups=[...root.querySelectorAll(':scope > .domain')].map(domain=>{
      const title=domain.querySelector('h2')?.firstChild?.textContent||'';
      const items=[...domain.querySelectorAll(':scope > .task[id]')].map(task=>({
        task, text:words([title,task.querySelector('h3')?.textContent,task.querySelector('p')?.textContent].join(' ')).join(' ')
      }));
      return {domain,items};
    });
    const total=groups.reduce((n,group)=>n+group.items.length,0);
    if(!total)return;
    let first;
    function update(){
      const query=fold(field.value.trim());
      const numbered=/^(?:任务\s*)?([1-9][0-9]*)\s*[.\-]\s*([1-9][0-9]*)$/u.exec(query);
      const pieces=words(query);
      const key=numbered?'guide-'+numbered[1]+'-'+numbered[2]:null;
      clear.disabled=!field.value;
      first=null;
      let shown=0;
      for(const {domain,items} of groups){
        let inDomain=0;
        for(const {task,text} of items){
          const match=key?task.id===key:pieces.every(piece=>text.includes(piece));
          task.hidden=!match;
          if(match){first??=task;inDomain++;}
        }
        domain.hidden=!inDomain;
        shown+=inDomain;
      }
      status.textContent=shown
        ? (pieces.length ? `${shown} / ${total} 项任务 · 回车跳到首项` : `全部 ${total} 项任务`)
        : '没找到任务。试试任务编号或更短的关键词。';
    }
    function reset(focus=false) {
      field.value='';
      update();
      if(focus)field.focus({preventScroll:true});
    }
    const reveal = target => {
      if(target.hidden)reset();
      target.focus({preventScroll:true});
      target.scrollIntoView({block:'start',behavior:'instant'});
    };
    form.addEventListener('submit', event=>{
      event.preventDefault();
      if(!first || !words(field.value).length)return;
      const hash='#'+first.id;
      if(location.hash===hash)reveal(first);
      else location.hash=hash;
    });
    field.addEventListener('input',update);
    field.addEventListener('keydown',event=>{
      if(event.key!=='Escape'||event.isComposing||!field.value)return;
      event.preventDefault();
      reset(true);
    });
    clear.addEventListener('click',()=>reset(true));
    addEventListener('hashchange',()=>{
      const hash=location.hash;
      if(!taskHash.test(hash))return;
      const target=document.getElementById(hash.slice(1));
      if(target && root.contains(target))reveal(target);
    });
    form.hidden=false;
    update();
  }

  window.StudyCoverageFind=Object.freeze({mount});
})();
