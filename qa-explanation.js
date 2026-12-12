'use strict';
(function () {
  function node(tag,text,className) {
    const result=document.createElement(tag);
    if(text!=null) result.textContent=text;
    if(className) result.className=className;
    return result;
  }
  const optionLabel=i=>String.fromCharCode(65+i);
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
  window.StudyQaExplanation=Object.freeze({render,validReasons});
})();
