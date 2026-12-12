'use strict';
(function(root){
  const revision='bb2a22178dcf';
  let pending, book;
  const clean=(s,max)=>typeof s==='string'&&s.length>0&&s.length<=max&&s.trim()===s;
  const steps=v=>Array.isArray(v)&&v.length>=2&&v.length<=5&&v.every(s=>clean(s,155));
  const card=c=>c&&clean(c.title,42)&&clean(c.what,210)&&steps(c.steps)&&clean(c.boundary,200);
  function select(q,row,value){
    if(!q||!/^saa-v1-\d{3}$/.test(q.id)||!row||!value?.entries||!Array.isArray(value.cards)||
       !Object.hasOwn(value.entries,q.id))return null;
    const entry=value.entries[q.id];
    if(!entry||entry.revision!==row.revision||!Array.isArray(entry.concepts)||
       ![1,2].includes(entry.concepts.length)||new Set(entry.concepts).size!==entry.concepts.length||
       !entry.concepts.every(i=>Number.isInteger(i)&&i>=0&&card(value.cards[i]))||
       (entry.walk!==undefined&&!steps(entry.walk)))return null;
    return {cards:entry.concepts.map(i=>value.cards[i]),walk:entry.walk};
  }
  function load(){
    if(!pending)pending=fetch('./saa-beginner.json?v='+revision,{cache:'no-cache',signal:AbortSignal.timeout(3500)})
      .then(r=>{if(!r.ok)throw Error('Beginner notes unavailable');return r.json();})
      .then(v=>{
        if(v?.version!==1||v.track!=='saa'||!Array.isArray(v.cards)||!v.entries||Array.isArray(v.entries))throw Error('Invalid beginner notes');
        book=v;return book;
      }).catch(()=>{pending=null;return null;});
    return pending;
  }
  function el(tag,s,cls){
    const v=document.createElement(tag);
    if(s!=null)v.textContent=s;
    if(cls)v.className=cls;
    return v;
  }
  function flow(items){
    const list=el('ol',null,'qa-beginner-flow');
    for(const step of items)list.append(el('li',step));
    return list;
  }
  function fillConcept(target,c,withHeading){
    const about=el('p');
    about.append(el('strong','它是干嘛的'),document.createTextNode(c.what));
    if(withHeading)target.append(el('h5',c.title));
    target.append(about,el('p','实际怎么做','qa-beginner-label'),flow(c.steps));
    const boundary=el('p',null,'qa-beginner-boundary');
    boundary.append(el('strong','注意区别'),document.createTextNode(c.boundary));
    target.append(boundary);
  }
  function render(target,q,row){
    const info=select(q,row,book);
    if(!info)return false; // Older question snapshots still get their original explanation.
    const professional=el('details',null,'qa-beginner-professional');
    professional.append(el('summary','逐项解析与官方文档'),...target.childNodes);
    const root=el('section',null,'qa-beginner');
    root.setAttribute('aria-label','零基础解析');
    root.append(el('h3','零基础解析'),el('h4','1. 先看要解决什么'),el('p',row.scene),
      el('h4','2. 先认识这里用到的服务'));
    const [first,second]=info.cards;
    const concept=el('section',null,'qa-beginner-concept');
    fillConcept(concept,first,true);root.append(concept);
    if(second){
      const more=el('details',null,'qa-beginner-more');
      more.append(el('summary',second.title));fillConcept(more,second,false);root.append(more);
    }
    root.append(el('h4','3. 跟着这道题走一遍'));
    if(info.walk)root.append(flow(info.walk));
    else root.append(el('p',row.why));
    const answer=el('p',null,'qa-beginner-answer');
    answer.append(el('strong','正确答案：'+q.correct.map(i=>String.fromCharCode(65+i)).join('、')));
    if(info.walk)answer.append(document.createTextNode(row.why));
    root.append(answer,el('h4','4. 为什么另一个办法不行'),el('p',row.trap));
    target.replaceChildren(root,professional);
    return true;
  }
  const api=Object.freeze({load,render,select});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.StudySaaBeginner=api;
})(typeof window!=='undefined'?window:globalThis);
