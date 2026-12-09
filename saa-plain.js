'use strict';
(function(root){
  const isSaa=q=>/^saa-v1-[0-9]{3}$/.test(q?.id||'');
  const fields=['scene','why','trap'];
  const labels=['这题在问什么？','为什么这么选？','最容易选错的地方'];
  const clean=(s,max)=>typeof s==='string'&&s.trim()===s&&s.length>0&&s.length<=max;
  const validCopy=x=>x&&fields.every((f,i)=>clean(x[f],[110,175,120][i]));
  function fingerprint(q){
    const text=JSON.stringify([q.prompt,q.choices,q.correct]);
    let code=2166136261;
    for(let i=0;i<text.length;i++)code=Math.imul(code^text.charCodeAt(i),16777619);
    return (code>>>0).toString(16).padStart(8,'0');
  }
  const isFor=(q,row)=>isSaa(q)&&Array.isArray(q.choices)&&Array.isArray(q.correct)&&validCopy(row)&&row.revision===fingerprint(q);
  let loading;
  const targets=new WeakMap();
  function bank(){
    if(!loading) loading=fetch('./saa-plain-explanations.json',{cache:'no-cache',signal:AbortSignal.timeout(6000)})
      .then(r=>{if(!r.ok)throw Error('Plain explanations unavailable');return r.json();})
      .then(value=>{
        if(value?.version!==1||!value.entries||Array.isArray(value.entries)||typeof value.entries!=='object')
          throw Error('Invalid plain explanations');
        return value.entries;
      })
      .catch(()=>{loading=null;return null;});
    return loading;
  }
  function add(target,q){
    const token={};
    targets.set(target,token);
    if(!isSaa(q))return;
    void bank().then(entries=>{
      const row=entries&&Object.hasOwn(entries,q.id)?entries[q.id]:null;
      if(targets.get(target)!==token||!isFor(q,row))return;
      const content=document.createElement('details');
      content.className='qa-plain';
      const summary=document.createElement('summary');
      summary.textContent='用大白话解释';
      content.append(summary);
      fields.forEach((field,i)=>{
        const p=document.createElement('p'), title=document.createElement('strong');
        title.textContent=labels[i];
        p.append(title,document.createTextNode(row[field]));
        content.append(p);
      });
      target.append(content);
    });
  }
  const api=Object.freeze({add,fingerprint,isSaa,isFor,validCopy});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.StudySaaPlain=api;
})(typeof window!=='undefined'?window:globalThis);
