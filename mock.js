(() => {
'use strict';
const STORAGE='aws-saa-exam-mock-v1', DURATION=130*60*1000, LIMITS=[20,17,15,13];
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
function shuffle(input, rnd=Math.random){
  const arr=input.slice();
  for(let i=arr.length-1;i>0;i--){const j=Math.floor(rnd()*(i+1));[arr[i],arr[j]]=[arr[j],arr[i]];}
  return arr;
}
function choose(index, seen, rnd=Math.random){
  const selected=[];
  for(let d=1;d<=4;d++){
    const pool=index.filter(q=>q.domain===d),need=LIMITS[d-1];
    if(pool.length<need)throw new Error('题库暂时缺少'+NAMES[d-1]+'的题目，未开始计时。');
    const unseen=shuffle(pool.filter(q=>!seen.has(q.id)),rnd);
    selected.push(...unseen.slice(0,need),...shuffle(pool.filter(q=>seen.has(q.id)),rnd).slice(0,Math.max(0,need-unseen.length)));
  }
  return shuffle(selected,rnd);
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
function validateSaved(data){
  if(!data||typeof data!=='object')return {current:null,history:[],drawn:[]};
  const drawn=Array.isArray(data.drawn)?[...new Set(data.drawn.filter(s=>typeof s==='string'&&ID.test(s)))].slice(0,1000):[];
  const history=Array.isArray(data.history)?data.history.filter(h=>h&&Number.isFinite(h.at)&&h.at>0
    &&Number.isInteger(h.right)&&h.right>=0&&h.right<=65&&Number.isInteger(h.reused)&&h.reused>=0&&h.reused<=65).slice(0,12):[];
  const a=data.current;
  const current=a&&Array.isArray(a.questions)&&a.questions.length===65&&a.questions.every(validQuestion)
    &&unique(a.questions.map(q=>q.id))&&exact(LIMITS,NAMES.map((_,i)=>a.questions.filter(q=>q.domain===i+1).length))
    &&Number.isFinite(a.start)&&Number.isFinite(a.deadline)&&a.deadline===a.start+DURATION
    &&Number.isInteger(a.reused)&&a.reused>=0&&a.reused<=65
    &&Number.isInteger(a.pos)&&a.pos>=0&&a.pos<65&&['active','submitted','expired'].includes(a.state)
    &&(a.state==='active'||Number.isFinite(a.ended))
    &&a.answers&&typeof a.answers==='object'&&a.flags&&typeof a.flags==='object'
    &&a.questions.every(q=>{
      const x=a.answers[q.id];
      return x===undefined||Array.isArray(x)&&x.length<=q.correct.length&&x.every((n,i)=>Number.isInteger(n)&&n>=0&&n<q.choices.length&&(!i||x[i-1]<n));
    })?a:null;
  return {current,history,drawn};
}
function read(){
  try{return validateSaved(JSON.parse(localStorage.getItem(STORAGE)||'null'));}
  catch{return validateSaved(null);}
}
let data=read(), screen='intro', tick=null, fetching=false, reviewAll=false, warned=0;
let persistent=true;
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
function showIntro(){
  show('intro');
  by('resume-result').hidden=!data.current||data.current.state==='active';
  by('history-panel').hidden=data.history.length===0;
  by('history').replaceChildren(...data.history.map(h=>element('li',
    new Date(h.at).toLocaleString('zh-CN')+'：答对 '+h.right+' / 65，'+(h.reused?'有 '+h.reused+' 题重复抽到':'与本浏览器的历史模拟不重题'))));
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
  by('position').textContent='第 '+(a.pos+1)+' / 65 题 · '+NAMES[q.domain-1];
  by('question').textContent=q.prompt;
  by('rule').textContent='请选择 '+q.correct.length+' 项。';
  box.replaceChildren(...q.choices.map((choice,i)=>{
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
  show('exam');warned=0;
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
  expired=expired||Date.now()>=a.deadline;
  a.state=expired?'expired':'submitted';a.ended=expired?a.deadline:Math.max(a.start,Date.now());
  if(by('submit-dialog').open)by('submit-dialog').close();
  data.history.unshift({at:a.ended,right:stats(a).right,reused:a.reused});data.history=data.history.slice(0,12);save();
  showResult(true);
}
function renderReview(){
  const a=data.current,out=[];
  a.questions.forEach((q,i)=>{
    const mine=a.answers[q.id]||[],ok=exact(mine,q.correct);
    if(ok&&!reviewAll)return;
    const li=element('li'),detail=element('details'),summary=element('summary');
    const text=element('div');
    summary.textContent=(i+1)+'. '+(ok?'答对':mine.length?'答错或未选满':'未答')+' · '+q.prompt;
    const formatted=indices=>indices.map(n=>'ABCDEFG'[n]+'. '+q.choices[n]).join('；')||'未选择';
    text.append(element('p','你的答案：'+formatted(mine)));
    const explanation=element('div');
    window.StudyQaExplanation.render(explanation,q,mine);
    text.append(explanation);
    detail.append(summary,text);li.append(detail);out.push(li);
  });
  by('review').replaceChildren(...out);
  by('toggle-review').textContent=reviewAll?'只看错题和未答题':'查看全部解析';
}
function showResult(focus){
  const a=data.current,s=stats(a),min=Math.round((a.ended-a.start)/60000);
  show('result');reviewAll=true;
  by('result-title').textContent='答对 '+s.right+' / 65 · '+(100*s.right/65).toFixed(1)+'%';
  by('result-meta').textContent=(a.state==='expired'?'时间到，已自动交卷':'已交卷')+' · 用时约 '+min+' 分钟 · 已答 '+s.answered+' / 65'+(s.partial?' · 未选满 '+s.partial:'')+'。'+drawMessage(a);
  by('domain-results').replaceChildren(...s.domains.map((d,i)=>element('li',NAMES[i]+' '+d.right+' / '+d.total)));
  renderReview();if(focus)by('result-title').focus();
}
async function catalogRequest(config,query,signal){
  const r=await fetch(config.url+'/rest/v1/saa_catalog_questions?'+query,{headers:{apikey:config.publishableKey},signal,cache:'no-store'});
  if(!r.ok)throw new Error('题库暂时无法访问（'+r.status+'）。未开始计时，可以再试一次。');
  const rows=await r.json();if(!Array.isArray(rows))throw new Error('题库没有返回有效数据。');
  return rows;
}
async function prepare(){
  if(fetching)return;fetching=true;by('start').disabled=true;status('正在抽题，加载完成后才开始计时…');
  const controller=new AbortController(),abort=setTimeout(()=>controller.abort(),20000);
  try{
    const config=window.SAA_SUPABASE;
    if(!config||typeof config.url!=='string'||!/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(config.url)||!/^sb_publishable_[a-zA-Z0-9_-]+$/.test(config.publishableKey||''))
      throw new Error('题库暂时未配置，未开始计时。');
    let index=[];
    for(let offset=0;offset<1000;offset+=200){
      const p=new URLSearchParams({select:'id,domain',category:'eq.scenario',is_published:'eq.true',order:'id.asc',offset:String(offset),limit:'200'});
      const page=await catalogRequest(config,p,controller.signal);index=index.concat(page);if(page.length<200)break;
    }
    if(!unique(index.map(r=>r.id))||index.some(r=>!domain(r.domain)||typeof r.id!=='string'||!ID.test(r.id)))throw new Error('题库数据格式不符，模拟未开始。');
    const prev=new Set(data.drawn),chosen=choose(index,prev),ids=chosen.map(q=>q.id),p=new URLSearchParams({
      id:'in.('+ids.join(',')+')',is_published:'eq.true',select:'id,domain,prompt,explanation,option_reasons,review_source,saa_catalog_options(position,label,is_correct)',limit:'65'});
    const selected=await catalogRequest(config,p,controller.signal);
    const mapped=new Map(selected.map(r=>{
      const opts=Array.isArray(r.saa_catalog_options)?r.saa_catalog_options.slice().sort((a,b)=>a.position-b.position):[];
      if(!opts.every((o,i)=>o&&o.position===i&&typeof o.is_correct==='boolean'))throw new Error('有题目选项不完整，模拟未开始。');
      const q={id:r.id,domain:r.domain,prompt:r.prompt,explanation:r.explanation,option_reasons:r.option_reasons,review_source:r.review_source,choices:opts.map(o=>o.label),correct:opts.filter(o=>o.is_correct).map(o=>o.position)};
      return [q.id,q];
    }));
    const questions=ids.map(id=>mapped.get(id));
    if(selected.length!==65||mapped.size!==65||!questions.every(validQuestion)
      ||!questions.every((q,i)=>q.domain===chosen[i].domain))throw new Error('抽中的题目未全部加载，未开始计时。');
    const start=Date.now();
    data.current={start,deadline:start+DURATION,pos:0,state:'active',reused:ids.filter(id=>prev.has(id)).length,questions,answers:{},flags:{}};
    data.drawn=[...new Set([...data.drawn,...ids])];save();status('');startExam();
  }catch(error){status(error.name==='AbortError'?'连接题库超时，未开始计时，可以再试一次。':(error.message==='Failed to fetch'?'网络未连通，未开始计时，可以再试一次。':error.message||'题库暂时不可用，可以再试一次。'));}
  finally{clearTimeout(abort);fetching=false;by('start').disabled=false;}
}
function bind(){
  by('start').addEventListener('click',prepare);by('resume-result').addEventListener('click',()=>showResult(true));
  by('return-intro').addEventListener('click',()=>{showIntro();by('start').focus();});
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
  if(data.current?.state==='active')startExam();else showIntro();
}
bind();
})();
