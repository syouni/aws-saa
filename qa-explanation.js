'use strict';
(function () {
  function node(tag,text,className) {
    const result=document.createElement(tag);
    if(text!=null) result.textContent=text;
    if(className) result.className=className;
    return result;
  }
  const optionLabel=i=>String.fromCharCode(65+i);
  let disclosureId=0;
  // The active answer has its own shortcut; each history or mock answer has a
  // separate disclosure. Never search an entire history list for the first one.
  const reasonShortcut=target=>target.id==='qa-answer-content'
    ? target.closest('#feedback')?.querySelector('#jump-to-reasons') : null;
  function mountLesson(target,lesson) {
    const focused=target.contains(document.activeElement)?document.activeElement:null;
    const label=target.querySelector('.qa-choice > p')?'逐项解析':'选项对错';
    const title=label+(target.querySelector('.qa-source')?'与官方文档':'');
    const detail=node('details',null,'qa-beginner-professional');
    const summary=node('summary',title);
    detail.id='qa-review-reasons-'+(++disclosureId);
    detail.open=!!focused;
    detail.append(summary,...target.childNodes);
    target.replaceChildren(lesson,detail);
    let shortcut=reasonShortcut(target);
    if(!shortcut&&lesson.classList.contains('qa-learning')){
      shortcut=node('button',label+' ↓','qa-learning-jump');
      shortcut.type='button';
      lesson.querySelector('.qa-decision').after(shortcut);
      shortcut.addEventListener('click',()=>{
        detail.open=true;
        summary.focus({preventScroll:true});
        summary.scrollIntoView({block:'start'});
      });
    }
    if(shortcut){
      shortcut.textContent=label+' ↓';
      shortcut.setAttribute('aria-controls',detail.id);
      const sync=()=>{
        if(detail.isConnected&&shortcut.getAttribute('aria-controls')===detail.id)
          shortcut.setAttribute('aria-expanded',String(detail.open));
      };
      sync();
      detail.addEventListener('toggle',sync);
    }
    // Don't hide or drop focus if a manifest arrived while someone was
    // already following a link in the original explanation.
    focused?.focus({preventScroll:true});
  }
  function introduce(target,q,row,{worked,reference,context}={}){
    if(!worked)return false;
    const lesson=node('section',null,'qa-beginner qa-learning');
    const heading=node('h3','零基础解析');
    heading.id='qa-lesson-'+(disclosureId+1);
    lesson.setAttribute('aria-labelledby',heading.id);
    const answer=node('p',null,'qa-beginner-answer qa-decision');
    answer.append(node('strong','正确答案：'+q.correct.map(optionLabel).join('、')),document.createTextNode(row.why));
    if(context)worked.insertBefore(node('p',context,'qa-example-context'),worked.children[1]??null);
    const trap=node('p',null,'qa-learning-trap');
    trap.append(node('strong','别搞混'),document.createTextNode(row.trap));
    lesson.append(heading,answer,worked,trap);
    if(reference)lesson.append(reference);
    mountLesson(target,lesson);
    return true;
  }
  function validReasons(q) {
    return Array.isArray(q.option_reasons) && q.option_reasons.length===q.choices.length &&
      q.option_reasons.every(reason=>typeof reason==='string' && reason.trim());
  }
  function officialLink(raw) {
    try {
      const u=new URL(raw);
      if(u.protocol==='https:' && (u.hostname==='aws.amazon.com' || u.hostname==='docs.aws.amazon.com' ||
        u.hostname==='awsstatic.com' || u.hostname.endsWith('.awsstatic.com')) && !u.username && !u.password) return u;
    } catch {}
    return null;
  }
  // q has the exact options that the learner saw; do not mistake answer labels for reasons.
  function render(target,q,selected=[]) {
    target.replaceChildren();
    const shortcut=reasonShortcut(target);
    if(shortcut){
      shortcut.removeAttribute('aria-controls');
      shortcut.removeAttribute('aria-expanded');
    }
    const display=window.StudySaaPlain?.display?.(q)??q;
    const correctText=q.correct.map(i=>optionLabel(i)).join('、');
    const summary=node('p',`正确答案：${correctText}。 ${display.explanation}`,'qa-overview');
    const detailed=validReasons(display);
    const heading=node('h3',detailed?'逐项解析':'选项对错','qa-heading');
    const list=node('ol',null,'qa-choices');
    display.choices.forEach((text,i)=>{
      const valid=q.correct.includes(i);
      const item=node('li',null,'qa-choice');
      const label=node('strong',`${optionLabel(i)} · ${valid?'正确':'不选'}`,'qa-badge');
      label.dataset.correct=String(valid);
      item.append(label,node('span',text,'qa-option'));
      if(selected.includes(i)) item.append(node('span','你的选择','qa-mine'));
      if(detailed) item.append(node('p',display.option_reasons[i]));
      list.append(item);
    });
    target.append(summary,heading,list);
    if(!detailed) target.append(node('p','这道旧题已有总体讲解，逐项理由尚未校订。','qa-note'));
    const link=officialLink(display.review_source);
    if(link) {
      const source=node('a','核对考点：AWS 官方文档','qa-source');
      source.href=link.href; source.target='_blank'; source.rel='noopener noreferrer';
      target.append(source);
    }
    const terms=window.StudyQaGlossary?.find([
      q.topic,display.prompt,...display.choices,display.explanation,...(detailed?display.option_reasons:[])
    ].filter(Boolean).join(' ')) || [];
    if(terms.length) {
      const glossary=node('dl',null,'qa-terms');
      for(const {term,full,zh} of terms) glossary.append(node('dt',term),node('dd',`${full}（${zh}）`));
      target.append(node('h3','本题英文缩写','qa-heading'),glossary);
    }
    window.StudySaaPlain?.add(target,q);
  }
  window.StudyQaExplanation=Object.freeze({render,validReasons,mountLesson,introduce});
})();
