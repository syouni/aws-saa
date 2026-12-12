'use strict';
(function(root){
  // The historical filename and SAA API stay stable for older Pages URLs.
  const courseOf=q=>/^(saa|dva|sap|dop)-v1-[0-9]{3}$/.exec(q?.id||'')?.[1]||null;
  const isSaa=q=>courseOf(q)==='saa';
  const fields=['scene','why','trap'];
  const labels=['这题在问什么？','为什么这么选？','最容易选错的地方'];
  const clean=(s,max)=>typeof s==='string'&&s.trim()===s&&s.length>0&&s.length<=max;
  const validCopy=x=>x&&fields.every((f,i)=>clean(x[f],[110,175,120][i]));
  function validExample(x){
    return !!x&&clean(x.title,45)&&clean(x.roles,180)&&
      Array.isArray(x.steps)&&x.steps.length===3&&new Set(x.steps).size===3&&
      x.steps.every(step=>clean(step,150))&&clean(x.limit,150);
  }
  function digest(text){
    let code=2166136261;
    for(let i=0;i<text.length;i++)code=Math.imul(code^text.charCodeAt(i),16777619);
    return (code>>>0).toString(16).padStart(8,'0');
  }
  const fingerprint=q=>digest(JSON.stringify([q.prompt,q.choices,q.correct]));
  const reviewFingerprint=q=>digest(JSON.stringify([q.explanation,q.option_reasons,q.review_source]));
  // Tie coordinated display-only corrections to the exact technical copy as well.
  const matches=(q,row,course)=>courseOf(q)===course&&!!course&&Array.isArray(q.choices)&&
    Array.isArray(q.correct)&&validCopy(row)&&row.revision===fingerprint(q)&&
    (row.reviewRevision===undefined||row.reviewRevision===reviewFingerprint(q));
  const isFor=(q,row)=>matches(q,row,'saa');
  const pending=new Map(), editorial=new Map(), targets=new WeakMap();
  let detailsId=0, saaBeginnerFailed=false;
  const editions=Object.freeze({saa:'-saa-009',dva:'-dva-022',sap:'-sap-021',dop:'-dop-022'});
  function bank(course){
    if(!pending.has(course)){
      const p=fetch('./'+course+'-plain-explanations.json?v=20261212-review'+(editions[course]||''),{cache:'no-cache',signal:AbortSignal.timeout(6000)})
        .then(r=>{if(!r.ok)throw Error('Plain explanations unavailable');return r.json();})
        .then(value=>{
          if(value?.version!==1||(course!=='saa'&&value.track!==course)||
             !value.entries||Array.isArray(value.entries)||typeof value.entries!=='object')
            throw Error('Invalid plain explanations');
          editorial.set(course,value.entries);
          return value.entries;
        })
        .catch(()=>{pending.delete(course);return null;});
      pending.set(course,p);
    }
    return pending.get(course);
  }
  function displayFor(q, row, course='saa') {
    if(!matches(q,row,course))return q;
    const prompt=clean(row.prompt,1800)?row.prompt:q.prompt;
    const choices=Array.isArray(row.choices)&&row.choices.length===q.choices.length&&
      new Set(row.choices).size===q.choices.length&&row.choices.every(c=>clean(c,900)) ? row.choices : q.choices;
    const explanation=row.professional?.previous===q.explanation&&clean(row.professional?.text,3000)
      ?row.professional.text:q.explanation;
    const option_reasons=row.reviewRevision&&Array.isArray(row.optionReasons)&&
      row.optionReasons.length===q.choices.length&&row.optionReasons.every(r=>clean(r,1000)) ? row.optionReasons : q.option_reasons;
    const review_source=row.reviewRevision&&clean(row.reviewSource,3000) ? row.reviewSource : q.review_source;
    return prompt===q.prompt&&choices===q.choices&&explanation===q.explanation&&
      option_reasons===q.option_reasons&&review_source===q.review_source
      ?q:{...q,prompt,choices,explanation,option_reasons,review_source};
  }
  // Presentation only. Keep the canonical question object for grades and snapshots.
  function display(q) {
    const course=courseOf(q), entries=editorial.get(course);
    return entries&&Object.hasOwn(entries,q.id)?displayFor(q,entries[q.id],course):q;
  }
  const loadSaa=()=>{
    const editorial=bank('saa'), beginner=root.StudySaaBeginner?.load();
    return beginner?Promise.all([editorial,beginner]).then(([data,book])=>{
      saaBeginnerFailed=book===null;
      return data;
    }):editorial;
  };
  const loadCourse=course=>course==='saa'?loadSaa():['dva','sap','dop'].includes(course)?bank(course):null;
  function exampleCard(example){
    const el=(tag,text,cls)=>{
      const node=document.createElement(tag);
      if(text)node.textContent=text;
      if(cls)node.className=cls;
      return node;
    };
    const c=el('section',null,'qa-beginner-concept qa-worked-example');
    const roles=el('p');
    roles.append(el('strong','谁来做'),document.createTextNode(example.roles));
    const steps=el('ol',null,'qa-beginner-flow');
    example.steps.forEach((step,i)=>{
      const li=el('li');
      li.append(el('b',['先有什么：','中间怎么做：','最后得到什么：'][i]),document.createTextNode(step));
      steps.append(li);
    });
    const limit=el('p',null,'qa-beginner-boundary');
    limit.append(el('strong','别搞混'),document.createTextNode(example.limit));
    c.append(el('h4',example.title),roles,steps,limit);
    return c;
  }
  function explainSaaRetry(target,q,row,isCurrent,content,shortcut){
    const beginner=root.StudySaaBeginner, feedback=target.closest('#feedback');
    const activeVerdict=()=>!feedback?.hidden&&['right','wrong'].includes(feedback?.dataset.outcome);
    if(!saaBeginnerFailed||!beginner?.select||root.location?.pathname.split('/').at(-1)!=='practice.html'||
       target.id!=='qa-answer-content'||!feedback?.closest('#round-question')||!activeVerdict()||
       row.reviewRevision!==reviewFingerprint(q))return;
    const notice=document.createElement('div');
    notice.className='qa-saa-example-retry';
    const status=document.createElement('p');
    status.setAttribute('role','status');
    status.textContent='零基础示例暂未载入，已有解析仍可看。';
    const retry=document.createElement('button');
    retry.type='button';
    retry.className='qa-plain-jump';
    retry.textContent='重试零基础示例';
    notice.append(status,retry);
    shortcut.after(notice);
    let loading=false;
    const stillHere=()=>notice.isConnected&&activeVerdict()&&isCurrent()&&matches(q,row,'saa')&&
      row.reviewRevision===reviewFingerprint(q);
    retry.addEventListener('click',async()=>{
      if(loading||!stillHere())return;
      loading=true;
      // Keep the current keyboard focus and deduplicate via the existing loader.
      retry.setAttribute('aria-disabled','true');
      status.textContent='正在重试零基础示例…';
      const book=await beginner.load().catch(()=>null);
      saaBeginnerFailed=book===null;
      if(!stillHere())return;
      loading=false;
      if(!book){
        status.textContent='零基础示例还没载入。可继续查看已有解析，或再试一次。';
        retry.removeAttribute('aria-disabled');
        return;
      }
      const focus=document.activeElement, followingRetry=focus===retry;
      const usingPlain=focus===shortcut||content.contains(focus);
      const heldPosition=!followingRetry&&target.contains(focus)?focus.getBoundingClientRect():null;
      if(!beginner.select(q,row,book)?.walk||!beginner.render(target,q,row)){
        status.textContent='这道题的零基础示例暂不可用，仍可查看已有解析。';
        if(followingRetry){status.tabIndex=-1;status.focus({preventScroll:true});}
        retry.remove();
        return;
      }
      notice.remove();
      // Don't remove the plain explanation while the learner is using it.
      if(!usingPlain){content.remove();shortcut.remove();}
      if(followingRetry){
        const heading=target.querySelector(':scope > .qa-learning > h3');
        const professional=target.querySelector(':scope > .qa-beginner-professional');
        if(professional)professional.open=false;
        if(heading){
          heading.tabIndex=-1;
          heading.focus({preventScroll:true});
          heading.scrollIntoView({block:'nearest'});
        }
      }else if(heldPosition&&heldPosition.top<root.innerHeight&&heldPosition.bottom>0&&document.activeElement===focus){
        // The new lesson is inserted above the existing explanations.
        const delta=focus.getBoundingClientRect().top-heldPosition.top;
        if(Math.abs(delta)>1)root.scrollBy({top:delta,behavior:'instant'});
      }
    });
  }
  function add(target,q){
    const token={}, overview=target.firstElementChild;
    targets.set(target,token);
    const course=courseOf(q);
    if(!course)return;
    void bank(course).then(entries=>{
      const row=entries&&Object.hasOwn(entries,q.id)?entries[q.id]:null;
      const isCurrent=()=>targets.get(target)===token&&target.isConnected&&target.firstElementChild===overview;
      if(!isCurrent()||!matches(q,row,course))return;
      if(course==='saa'&&root.StudySaaBeginner?.render(target,q,row))return;
      if(course!=='saa'&&validExample(row.example)&&root.StudyQaExplanation?.introduce?.(
        target,q,row,{worked:exampleCard(row.example),context:row.scene}))return;
      const content=document.createElement('details');
      content.className='qa-plain';
      content.id='answer-plain-'+(++detailsId);
      const summary=document.createElement('summary');
      summary.textContent='用大白话解释';
      content.append(summary);
      fields.forEach((field,i)=>{
        const p=document.createElement('p'), title=document.createElement('strong');
        title.textContent=labels[i];
        p.append(title,document.createTextNode(row[field]));
        content.append(p);
        if(i===0&&course!=='saa'&&validExample(row.example))content.append(exampleCard(row.example));
      });
      target.append(content);
      const shortcut=document.createElement('button');
      shortcut.type='button';
      shortcut.className='qa-plain-jump';
      shortcut.textContent='直接看大白话 ↓';
      shortcut.setAttribute('aria-controls',content.id);
      shortcut.setAttribute('aria-expanded','false');
      content.addEventListener('toggle',()=>shortcut.setAttribute('aria-expanded',String(content.open)));
      shortcut.addEventListener('click',()=>{
        content.open=true;
        summary.focus({preventScroll:true});
        summary.scrollIntoView({block:'start'});
      });
      if(overview)overview.after(shortcut);
      if(course==='saa')explainSaaRetry(target,q,row,isCurrent,content,shortcut);
    });
  }
  const api=Object.freeze({add,fingerprint,reviewFingerprint,isSaa,isFor,validCopy,validExample,courseOf,matches,displayFor,display,loadSaa,loadCourse});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.StudySaaPlain=api;
})(typeof window!=='undefined'?window:globalThis);
