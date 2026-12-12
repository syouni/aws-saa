(() => {
'use strict';
const STORAGE='aws-saa-exam-mock-v1', DURATION=130*60*1000, LIMITS=[20,17,15,13];
const PAPER_COUNT=10, PLAN_URL='./mock-paper-plan.json?v=1';
const NAMES=['安全架构','韧性架构','高性能架构','成本优化架构'], ID=/^saa-v1-\d{3}$/;
const by=(id)=>document.getElementById(id);
const exact=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
const unique=(arr)=>new Set(arr).size===arr.length;
const domain=(n)=>Number.isInteger(n)&&n>=1&&n<=4;
const validQuestion=q=>q&&typeof q.id==='string'&&ID.test(q.id)&&domain(q.domain)
  &&[q.prompt,q.explanation].every(t=>typeof t==='string'&&t.trim())
  &&Array.isArray(q.choices)&&[4,5].includes(q.choices.length)&&unique(q.choices)
  &&q.choices.every(s=>typeof s==='string'&&s.trim())
  &&Array.isArray(q.correct)&&q.correct.length>0&&q.correct.length<q.choices.length
  &&q.correct.every((n,i,a)=>Number.isInteger(n)&&n>=0&&n<q.choices.length&&(!i||a[i-1]<n));
const paperNumber=(n)=>Number.isInteger(n)&&n>=1&&n<=PAPER_COUNT;
const paperName=(n)=>paperNumber(n)?'第 '+n+' 套':'随机模拟';
const matchesQuota=questions=>exact(LIMITS,LIMITS.map((_,i)=>questions.filter(q=>q.domain===i+1).length));
function validatePlan(plan){
  if(plan?.version!==1||!Array.isArray(plan.papers)||plan.papers.length!==PAPER_COUNT
    ||!plan.papers.every(p=>p&&paperNumber(p.id)&&Array.isArray(p.ids)&&p.ids.length===65
      &&p.ids.every(id=>typeof id==='string'&&ID.test(id))&&unique(p.ids))
    ||!unique(plan.papers.map(p=>p.id)))
    throw new Error('套卷清单不完整，未开始计时。请稍后再试。');
  return new Map(plan.papers.map(p=>[p.id,p.ids.slice()]));
}
function stats(attempt){
  const out={answered:0,partial:0,right:0,domains:NAMES.map(()=>({right:0,total:0}))};
  for(const q of attempt.questions){
    const answer=attempt.answers[q.id]||[],d=out.domains[q.domain-1];d.total++;
    if(answer.length===q.correct.length)out.answered++;
    else if(answer.length)out.partial++;
    if(exact(answer,q.correct)){out.right++;d.right++;}
  }
  return out;
}
function validAttempt(a){
  return !!(a&&Array.isArray(a.questions)&&a.questions.length===65&&a.questions.every(validQuestion)
    &&unique(a.questions.map(q=>q.id))&&matchesQuota(a.questions)
    &&Number.isFinite(a.start)&&Number.isFinite(a.deadline)&&a.deadline===a.start+DURATION
    &&Number.isInteger(a.reused)&&a.reused>=0&&a.reused<=65
    &&(a.paper===undefined||paperNumber(a.paper))
    &&Number.isInteger(a.pos)&&a.pos>=0&&a.pos<65&&['active','submitted','expired'].includes(a.state)
    &&(a.state==='active'||Number.isFinite(a.ended))
    &&a.answers&&typeof a.answers==='object'&&a.flags&&typeof a.flags==='object'
    &&a.questions.every(q=>{
      const x=a.answers[q.id];
      return x===undefined||Array.isArray(x)&&x.length<=q.correct.length&&x.every((n,i)=>Number.isInteger(n)&&n>=0&&n<q.choices.length&&(!i||x[i-1]<n));
    }));
}
function validateSaved(raw){
  const data=raw&&typeof raw==='object'?raw:{};
  const drawn=Array.isArray(data.drawn)?[...new Set(data.drawn.filter(s=>typeof s==='string'&&ID.test(s)))].slice(0,2000):[];
  const history=Array.isArray(data.history)?data.history.filter(h=>h&&Number.isFinite(h.at)&&h.at>0
    &&Number.isInteger(h.right)&&h.right>=0&&h.right<=65&&Number.isInteger(h.reused)&&h.reused>=0&&h.reused<=65
    &&(h.paper===undefined||paperNumber(h.paper))):[];
  const results=Object.create(null);
  // Keep one scored snapshot per numbered paper, plus the last legacy random attempt.
  for(let key=0;key<=PAPER_COUNT;key++){
    const a=data.results?.[key];
    if(validAttempt(a)&&a.state!=='active'&&(a.paper??0)===key)results[key]=a;
  }
  let current=validAttempt(data.current)?data.current:null;
  if(current&&current.state!=='active'){
    const key=current.paper??0;
    if(!results[key]||results[key].ended<current.ended)results[key]=current;
    current=null;
  }
  return {current,history,drawn,results};
}
function read(recover=true){
  try{return validateSaved(JSON.parse(localStorage.getItem(STORAGE)||'null'));}
  catch{return recover?validateSaved(null):null;}
}
let data=read(), screen='intro', tick=null, fetching=false, reviewAll=false, warned=0;
let persistent=true, result=null, plan=null, loadingPaper=null, starterPaper=1;
// Only the paper number goes in the address. Scores and answers remain local.
function savedResultFromUrl(){
  const key=new URLSearchParams(location.search).get('result');
  return /^(?:[0-9]|10)$/.test(key??'')?data.results[Number(key)]:null;
}
function setResultUrl(key=null){
  const url=new URL(location.href);
  if(key===null&&!url.searchParams.has('result'))return;
  if(key===null)url.searchParams.delete('result');
  else if(url.searchParams.get('result')===String(key))return;
  else url.searchParams.set('result',String(key));
  try{history.replaceState(history.state,'',url);}catch{/* The result is still viewable. */}
}
const status=(s)=>{by('load-status').textContent=s;};
const announce=(s)=>{by('a11y-message').textContent=s;};
const element=(tag,text,clazz)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(clazz)n.className=clazz;return n;};
function save(){
  try{localStorage.setItem(STORAGE,JSON.stringify(data));}
  catch{persistent=false;announce('浏览器未允许保存，刷新或关闭可能丢失本轮模拟。');}
}
function show(which){
  screen=which;
  for(const panel of ['intro','exam','result'])by(panel).hidden=panel!==which;
  if(which!=='exam'&&tick!==null){clearInterval(tick);tick=null;}
}
function renderPapers(){
  const list=by('paper-plans');
  list.replaceChildren(...Array.from({length:PAPER_COUNT},(_,index)=>{
    const paper=index+1,last=data.results[paper],card=element('li',undefined,'paper-preview');
    const title=element('h3',paperName(paper));
    const score=element('p',last?'最近：'+stats(last).right+' / 65':'尚未完成','paper-preview-score');
    const actions=element('div',undefined,'paper-preview-actions');
    const start=element('button',last?'重做并计时':'开始计时','primary paper-start');
    start.id='paper-start-'+paper;start.type='button';start.disabled=fetching;
    start.setAttribute('aria-label',(last?'重做并计时 ':'开始计时 ')+paperName(paper));
    if(loadingPaper===paper)start.textContent='加载中…';
    start.addEventListener('click',()=>prepare(paper));
    actions.append(start);
    if(last){
      const review=element('button','看解析');review.type='button';review.disabled=fetching;
      review.setAttribute('aria-label','查看'+paperName(paper)+'最近解析');
      review.addEventListener('click',()=>showResult(last,true));actions.append(review);
    }
    card.append(title,score,actions);return card;
  }));
  by('resume-result').hidden=!data.results[0];by('resume-result').disabled=fetching;
}
function showIntro(){
  setResultUrl();show('intro');
  renderPapers();
  by('history-panel').hidden=data.history.length===0;
  by('history').replaceChildren(...data.history.map(h=>element('li',
    paperName(h.paper)+' · '+new Date(h.at).toLocaleString('zh-CN')+'：答对 '+h.right+' / 65')));
  if(!persistent)status('浏览器未允许保存，刷新或关闭可能丢失本轮模拟。');
}
function timer(){
  const a=data.current;
  if(!a||screen!=='exam'||a.state!=='active')return false;
  const seconds=Math.max(0,Math.ceil((a.deadline-Date.now())/1000)),clock=by('clock');
  clock.textContent=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
  clock.classList.toggle('urgent',seconds<=300);
  if(seconds===0){submit(true);return false;}
  if(seconds<=60&&warned<2){announce('模拟考试剩余约 1 分钟。');warned=2;}
  else if(seconds<=300&&warned<1){announce('模拟考试剩余约 5 分钟。');warned=1;}
  return true;
}
function drawMessage(a){
  if(paperNumber(a.paper))return '本套题目和顺序固定。'+(a.reused?' 本浏览器此前在模拟中见过其中 '+a.reused+' 题。':'');
  return a.reused
    ? '本卷有 '+a.reused+' 道题此前已在本浏览器的模拟中抽到过，其余'+(65-a.reused)+'道在本浏览器的模拟中未抽到。'
    : '本卷 65 道题未与本浏览器的历史模拟重题；普通练习中可能做过。';
}
function setNavigator(){
  const box=by('navigator'),a=data.current;
  for(let i=0;i<a.questions.length;i++){
    const q=a.questions[i],button=box.children[i],n=(a.answers[q.id]||[]).length,complete=n===q.correct.length,marked=!!a.flags[q.id];
    button.textContent=String(i+1)+(marked?'⚑':'');
    button.classList.toggle('complete',complete);
    button.classList.toggle('partial',n>0&&!complete);
    button.classList.toggle('marked',marked);
    if(i===a.pos)button.setAttribute('aria-current','true');
    else button.removeAttribute('aria-current');
    button.setAttribute('aria-label','第 '+(i+1)+' 题，'+(complete?'已答':n?'未选满':'未答')+(marked?'，已标记':''));
    button.title=button.getAttribute('aria-label');
  }
  const sum=stats(a);by('answer-count').textContent='已答 '+sum.answered+' / 65'+(sum.partial?' · 未选满 '+sum.partial:'');
}
function updateSelection(q,input){
  const a=data.current;let next;
  if(q.correct.length===1){next=[Number(input.value)];}
  else{
    const value=Number(input.value),prev=a.answers[q.id]||[];
    next=input.checked?[...new Set([...prev,value])]:prev.filter(n=>n!==value);
    if(next.length>q.correct.length){
      input.checked=false;
      announce('本题最多选择 '+q.correct.length+' 项，请先取消一项。');
      return;
    }
  }
  a.answers[q.id]=next.sort((x,y)=>x-y);save();setNavigator();selectionNote(q);
}
function selectionNote(q){
  const n=(data.current.answers[q.id]||[]).length;
  by('selection-note').textContent='已选 '+n+' / '+q.correct.length;
}
function focusExamItem(id){
  const node=by(id), bar=by('open-submit').closest('.sticky');
  by('exam').style.setProperty('--mock-sticky-height',bar.offsetHeight+'px');
  node.focus({preventScroll:true});
  node.scrollIntoView({block:'start',behavior:'instant'});
}
function renderQuestion(focus){
  if(!timer())return;
  const a=data.current,q=a.questions[a.pos],box=by('option-list'),answer=a.answers[q.id]||[];
  const display=window.StudySaaPlain?.display?.(q)??q;
  by('position').textContent='第 '+(a.pos+1)+' / 65 题 · '+NAMES[q.domain-1];
  by('question').textContent=display.prompt;
  by('rule').textContent='请选择 '+q.correct.length+' 项。';
  box.replaceChildren(...display.choices.map((choice,i)=>{
    const control=element('label',undefined,'option'),input=element('input');
    input.type=q.correct.length===1?'radio':'checkbox';
    input.name='answer'; input.value=String(i); input.checked=answer.includes(i);
    input.addEventListener('change',()=>{if(timer())updateSelection(q,input);});
    control.append(input,element('b','ABCDEFG'[i]+'.'),element('span',choice));
    return control;
  }));
  const marked=!!a.flags[q.id];
  by('flag').setAttribute('aria-pressed',String(marked));
  by('flag').textContent=marked?'取消标记':'标记稍后查看';
  by('previous').disabled=a.pos===0;by('next').disabled=a.pos===64;
  selectionNote(q);setNavigator();
  if(focus)focusExamItem('question');
}
function jump(i){
  if(!timer()||!Number.isInteger(i)||i<0||i>=65)return;
  data.current.pos=i;save();renderQuestion(true);
}
function startExam(){
  setResultUrl();show('exam');warned=0;
  by('exam-title').textContent=paperName(data.current?.paper);
  if(!timer())return;
  by('draw-note').textContent=drawMessage(data.current)+(persistent?'':' 浏览器不允许保存，刷新会丢失本轮。');
  by('navigator').replaceChildren(...data.current.questions.map((q,i)=>{
    const b=element('button',String(i+1));b.type='button';b.addEventListener('click',()=>jump(i));return b;
  }));
  if(tick!==null)clearInterval(tick);
  tick=setInterval(timer,450);
  renderQuestion(true);
}
function submit(expired){
  const a=data.current;if(!a||a.state!=='active')return;
  if(persistent){
    const latest=read(false),scored=latest?.results?.[a.paper??0];
    if(scored?.start===a.start){
      data=latest;showResult(scored,true);return;
    }
    if(latest?.current&&latest.current.start!==a.start){
      data=latest;startExam();return;
    }
  }
  expired=expired||Date.now()>=a.deadline;
  a.state=expired?'expired':'submitted';a.ended=expired?a.deadline:Math.max(a.start,Date.now());
  if(by('submit-dialog').open)by('submit-dialog').close();
  data.history.unshift({at:a.ended,right:stats(a).right,reused:a.reused,...(a.paper?{paper:a.paper}:{})});
  data.results[a.paper??0]=a;data.current=null;save();
  showResult(a,true);
}
function renderReview(){
  const a=result,out=[];
  if(!a)return;
  a.questions.forEach((q,i)=>{
    const mine=a.answers[q.id]||[],ok=exact(mine,q.correct);
    const display=window.StudySaaPlain?.display?.(q)??q;
    if(ok&&!reviewAll)return;
    const li=element('li'),detail=element('details'),summary=element('summary');
    summary.textContent=(i+1)+'. '+(ok?'答对':mine.length?(mine.length===q.correct.length?'答错':'未选满'):'未答')+' · '+display.prompt;
    detail.append(summary);
    detail.addEventListener('toggle',()=>{
      if(!detail.open||detail.querySelector('.mock-review-explanation'))return;
      const text=element('div',undefined,'mock-review-explanation');
      const chosen=mine.map(n=>'ABCDEFG'[n]+'. '+display.choices[n]).join('；')||'未选择';
      text.append(element('p','你的答案：'+chosen));
      const explanation=element('div');
      text.append(explanation);
      detail.append(text);
      window.StudyQaExplanation.render(explanation,q,mine);
    });
    li.append(detail);out.push(li);
  });
  by('review').replaceChildren(...out);
  by('toggle-review').textContent=reviewAll?'只看错题和未答题':'查看全部 65 题解析';
  by('toggle-review').setAttribute('aria-pressed',String(reviewAll));
  by('review-status').textContent=out.length ?
    (reviewAll?'全部 '+out.length+' 题，点题目展开解析。':'错题和未答题共 '+out.length+' 道，点题目展开解析。') :
    '本卷全部答对。切换到全部解析仍可回顾。';
}
function showResult(a,focus){
  if(!a||a.state==='active')return;
  result=a;
  if(a.paper)starterPaper=a.paper;
  const s=stats(a),min=Math.round((a.ended-a.start)/60000);
  setResultUrl(a.paper??0);show('result');reviewAll=s.right===a.questions.length;
  by('result-title').textContent=paperName(a.paper)+' · 答对 '+s.right+' / 65 · '+(100*s.right/65).toFixed(1)+'%';
  by('result-meta').textContent=(a.state==='expired'?'时间到，已自动交卷':'已交卷')+' · 用时约 '+min+' 分钟 · 已答 '+s.answered+' / 65'+(s.partial?' · 未选满 '+s.partial:'')+'。'+drawMessage(a);
  by('domain-results').replaceChildren(...s.domains.map((d,i)=>element('li',NAMES[i]+' '+d.right+' / '+d.total)));
  renderReview();if(focus)by('result-title').focus();
}
async function catalogRequest(config,query,signal){
  const r=await fetch(config.url+'/rest/v1/saa_catalog_questions?'+query,{headers:{apikey:config.publishableKey},signal,cache:'no-store'});
  if(!r.ok)throw new Error('题库暂时无法访问（'+r.status+'）。未开始计时，可以再试一次。');
  let rows;
  try{rows=await r.json();}catch{throw new Error('题库返回无效数据，未开始计时。');}
  if(!Array.isArray(rows))throw new Error('题库返回无效数据，未开始计时。');
  return rows;
}
async function paperPlan(signal){
  if(plan)return plan;
  const response=await fetch(PLAN_URL,{signal,cache:'no-store'});
  if(!response.ok)throw new Error('套卷清单暂时无法访问，未开始计时。请稍后再试。');
  let value;
  try{value=await response.json();}
  catch{throw new Error('套卷清单无法读取，未开始计时。请稍后再试。');}
  plan=validatePlan(value);
  return plan;
}
function activate(paper,questions){
  // If another tab started during the network load, keep and resume that single attempt.
  if(persistent){const latest=read(false);if(latest&&(latest.current||!data.current))data=latest;}
  if(data.current?.state==='active'){
    status('已继续本浏览器尚未交卷的模拟。');startExam();return;
  }
  const start=Date.now(),prev=new Set(data.drawn),ids=questions.map(q=>q.id);
  data.current={paper,start,deadline:start+DURATION,pos:0,state:'active',reused:ids.filter(id=>prev.has(id)).length,questions,answers:{},flags:{}};
  data.drawn=[...new Set([...data.drawn,...ids])];save();status('');startExam();
}
async function prepare(paper){
  if(fetching||!paperNumber(paper))return;
  if(data.current?.state==='active'){startExam();return;}
  fetching=true;loadingPaper=paper;starterPaper=paper;
  status('正在加载'+paperName(paper)+'，加载完成后才开始计时…');
  renderPapers();by('paper-start-'+paper)?.focus({preventScroll:true});
  const controller=new AbortController(),abort=setTimeout(()=>controller.abort(),20000);
  try{
    const config=window.SAA_SUPABASE;
    if(!config||typeof config.url!=='string'||!/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(config.url)||!/^sb_publishable_[a-zA-Z0-9_-]+$/.test(config.publishableKey||''))
      throw new Error('题库暂时未配置，未开始计时。');
    const ids=(await paperPlan(controller.signal)).get(paper);
    const p=new URLSearchParams({
      id:'in.('+ids.join(',')+')',category:'eq.scenario',is_published:'eq.true',select:'id,domain,category,is_published,prompt,explanation,option_reasons,review_source,saa_catalog_options(position,label,is_correct)',limit:'65'});
    const selected=await catalogRequest(config,p,controller.signal);
    const mapped=new Map(selected.map(r=>{
      if(r.category!=='scenario'||r.is_published!==true)throw new Error('套卷题目已变更，未开始计时。');
      const opts=Array.isArray(r.saa_catalog_options)?r.saa_catalog_options.slice().sort((a,b)=>a.position-b.position):[];
      if(!opts.every((o,i)=>o&&o.position===i&&typeof o.is_correct==='boolean'))throw new Error('有题目选项不完整，模拟未开始。');
      const q={id:r.id,domain:r.domain,prompt:r.prompt,explanation:r.explanation,option_reasons:r.option_reasons,review_source:r.review_source,choices:opts.map(o=>o.label),correct:opts.filter(o=>o.is_correct).map(o=>o.position)};
      return [q.id,q];
    }));
    const questions=ids.map(id=>mapped.get(id));
    if(selected.length!==65||mapped.size!==65||!questions.every(validQuestion)||!matchesQuota(questions))
      throw new Error('套卷题目未全部加载或领域题数不匹配，未开始计时。');
    await window.StudySaaPlain?.loadSaa?.();
    const commit=()=>activate(paper,questions);
    if(navigator.locks?.request)await navigator.locks.request(STORAGE+'-start',commit);
    else commit();
  }catch(error){status(error.name==='AbortError'?'连接题库超时，未开始计时，可以再试一次。':(error.message==='Failed to fetch'?'网络未连通，未开始计时，可以再试一次。':error.message||'题库暂时不可用，可以再试一次。'));}
  finally{
    clearTimeout(abort);fetching=false;loadingPaper=null;
    if(screen==='intro'){renderPapers();by('paper-start-'+paper)?.focus({preventScroll:true});}
  }
}
function bind(){
  by('resume-result').addEventListener('click',()=>showResult(data.results[0],true));
  by('return-intro').addEventListener('click',()=>{showIntro();by('paper-start-'+starterPaper)?.focus();});
  by('previous').addEventListener('click',()=>jump(data.current.pos-1));
  by('next').addEventListener('click',()=>jump(data.current.pos+1));
  by('flag').addEventListener('click',()=>{
    if(!timer())return;
    const a=data.current,id=a.questions[a.pos].id;a.flags[id]=!a.flags[id];save();
    by('flag').setAttribute('aria-pressed',String(a.flags[id]));by('flag').textContent=a.flags[id]?'取消标记':'标记稍后查看';setNavigator();
  });
  by('open-navigator').addEventListener('click',()=>{if(timer())focusExamItem('nav-title');});
  by('back-to-question').addEventListener('click',()=>{if(timer())focusExamItem('question');});
  by('open-submit').addEventListener('click',()=>{
    if(!timer())return;
    const s=stats(data.current);by('submit-text').textContent='已答 '+s.answered+' / 65，'+(65-s.answered)+' 道未答或未选满。交卷后不能修改。';
    const d=by('submit-dialog');
    if(typeof d.showModal==='function'){d.returnValue='';d.showModal();}
    else if(window.confirm(by('submit-text').textContent))submit(false);
  });
  by('submit-dialog').addEventListener('close',(e)=>{if(e.currentTarget.returnValue==='confirm')submit(false);});
  by('toggle-review').addEventListener('click',()=>{reviewAll=!reviewAll;renderReview();});
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')timer();});
  window.addEventListener('pageshow',()=>{if(screen==='exam')timer();});
  window.addEventListener('storage',e=>{
    if(e.key!==STORAGE||typeof e.newValue!=='string')return;
    let newest;try{newest=validateSaved(JSON.parse(e.newValue));}catch{return;}
    const previous=data.current;
    data=newest;
    if(screen==='exam'&&previous){
      if(data.current?.start===previous.start)renderQuestion(false);
      else if(data.current)startExam();
      else if(data.results[previous.paper??0])showResult(data.results[previous.paper??0],false);
      else showIntro();
    }else if(screen==='intro'&&!fetching)showIntro();
  });
  const savedResult=savedResultFromUrl();
  if(data.current?.state==='active')startExam();
  else if(savedResult)showResult(savedResult,false);
  else showIntro();
}
if(data.current?.state==='active'||savedResultFromUrl()) {
  // For saved runs, load display copy without restarting the original clock.
  Promise.resolve(window.StudySaaPlain?.loadSaa?.()).then(bind);
} else {
  void window.StudySaaPlain?.loadSaa?.();
  bind();
}
})();
