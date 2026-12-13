'use strict';
(function () {
  const study = window.STUDY_TRACK || null;
  const table = study ? 'study_cert_attempts' : 'saa_attempts';
  const fallbackBank = study ? study.questions.map(q=>({...q,topic:study.domainTitle(q.domain)})) : (window.BANK || []).map((entry, i) => ({
    // Edition-aware open content; old generated IDs remain supported during deployment.
    id: entry[6]?.id || ('saa-v1-' + String(i + 1).padStart(3, '0')), topic: entry[1], category: 'warmup',
    prompt: entry[2], choices: entry[3], correct: entry[4], explanation: entry[5], domain:entry[0],
    option_reasons:entry[6]?.option_reasons,review_source:entry[6]?.review_source,exam_style_reviewed:entry[6]?.exam_style_reviewed===true
  }));
  let bank = fallbackBank;
  let saaCatalogOnline = false, onlinePracticeBank = false;
  const guideGroups=new Map((study ? study.coverage || [] : Array.isArray(window.SAA_COVERAGE) ? window.SAA_COVERAGE : [])
    .flatMap(d=>d.tasks.map(t=>['guide-'+t.id.replace('.','-'),t])));
  const archivedSaaIds = new Set(['saa-v1-053','saa-v1-054','saa-v1-055']);
  const archive=new Map();
  const questionById=id=>byId.get(id)||archive.get(id);
  let byId = new Map(bank.map(q => [q.id, q]));
  const el = id => document.getElementById(id);
  const originParams = new URLSearchParams(location.search);
  const originKey = originParams.get('from');
  const sourceChapter = !study ? window.StudySaaChapters?.lookup(originKey) : null;
  const chapterBack = study?.chapterBack || sourceChapter;
  const sourceTask = chapterBack ? null : guideGroups.get(originKey);
  const coveragePage = study ? './track-coverage.html?course='+study.slug : './saa-coverage.html';
  const taskBackHref = sourceTask?.ids.length ? coveragePage+'#'+originKey : null;
  // A temporary map failure must not present a general round as representative practice.
  const guideEntry = /^guide-([1-9])-[1-9]$/.exec(originKey || '');
  const missingSourceTask = !chapterBack && guideGroups.size===0 && guideEntry &&
    Number(guideEntry[1]) <= (study?.domainIds.length || 4) && originParams.get('set')===originKey;
  const sourceGuideIds = new Set(guideGroups.get(sourceChapter?.guide)?.ids || []);
  let useSourceGuide = false;
  if (sourceChapter && el('chapter-back')) {
    el('chapter-back').href = sourceChapter.href;
    el('chapter-back').textContent = '返回章节：' + sourceChapter.title;
  }
  if ((taskBackHref || missingSourceTask) && el('chapter-back')) {
    el('chapter-back').href=taskBackHref || coveragePage+'#'+originKey;
    el('chapter-back').textContent='返回考纲：'+(sourceTask?.id || originKey.slice(6).replace('-','.'));
    el('chapter-back').hidden=false;
  }
  if (chapterBack || taskBackHref) for (const id of ['answer-chapter-back','round-chapter-back']) {
    const link=el(id);
    if (!link) continue;
    link.href=taskBackHref || chapterBack.href;
    if (taskBackHref) link.textContent='回到考纲任务';
    link.setAttribute('aria-label',taskBackHref
      ? '回到考纲任务：'+sourceTask.id+' '+sourceTask.title
      : '回到原章节：'+chapterBack.title);
    link.hidden=false;
  }
  const modernPractice = document.body.classList.contains('saa-practice-page');
  const prefix = study ? 'study-lab:'+study.slug+':v1:' : 'saa-practice-v1:';
  const state = { client: null, user: null, data: [], current: null, busy: false, epoch: 0 };
  let sdkLoad, rerun = false;
  const accountRequest = new URLSearchParams(location.search).get('account');
  let authMode = accountRequest === 'register' ? 'signup' : 'login';
  let authPending = false, signupEnabled;
  const accountPanel = el('account-panel');
  if (accountRequest === 'register' || accountRequest === 'login' || location.hash === '#account-panel') {
    accountPanel.hidden = false;
    accountPanel.open = true;
  }
  const accountPageLink = el('account-page-link');
  const accountCheckLink = el('practice-account-check');
  const accountNotice = el('practice-account-notice');
  const updateAccountReturn = () => {
    if (!accountPageLink && !accountCheckLink) return;
    const currentPage = new URL(location.href);
    currentPage.searchParams.delete('account');
    const accountPage = new URL('./account.html', currentPage);
    accountPage.searchParams.set('return', currentPage.pathname + currentPage.search);
    if(accountPageLink)accountPageLink.href=accountPage.href;
    if(accountCheckLink)accountCheckLink.href=accountPage.href;
  };
  updateAccountReturn();
  accountPageLink?.addEventListener('click', updateAccountReturn);
  accountCheckLink?.addEventListener('click', updateAccountReturn);
  const revealLegacyAccount = () => {
    if (location.hash === '#account-panel') {
      accountPanel.hidden = false;
      accountPanel.open = true;
    }
  };
  addEventListener('hashchange', revealLegacyAccount);
  const key = user => prefix + (user?.id || 'guest');
  const read = user => {
    try { const raw = JSON.parse(localStorage.getItem(key(user)) || '[]'); return Array.isArray(raw) ? raw : []; }
    catch { return []; }
  };
  const persist = () => {
    try { localStorage.setItem(key(state.user), JSON.stringify(state.data)); return true; }
    catch { el('sync-status').textContent = '浏览器无法保存本地记录。'; return false; }
  };
  const ordered = rows => [...rows].sort((a,b) => a.answered_at.localeCompare(b.answered_at) || a.attempt_id.localeCompare(b.attempt_id));
  const latest = () => new Map(ordered(state.data).filter(a => byId.has(a.question_id)).map(a => [a.question_id, a]));
  const isCorrect = (q, a) => q.correct.length === a.length && q.correct.every(x => a.includes(x));
  function renderStats(eligible) {
    const current = latest();
    const correct = [...current].filter(([id,a]) => isCorrect(byId.get(id), a.selected)).length;
    const wrongCount=current.size-correct;
    const emptyWrongScope=wrongCount && catalogReady && authReady && onlinePracticeBank &&
      el('catalog-type').value!=='all' && el('filter').value==='wrong' && (eligible??filteredRange().length)===0;
    const wrongAction=el('practice-wrong');
    if (wrongAction && catalogReady && authReady) {
      wrongAction.disabled=!wrongCount;
      wrongAction.textContent=wrongCount
        ? (emptyWrongScope?'本课全部错题':'错题练习')+'（'+wrongCount+'）' : '暂无错题';
    }
    const archived = new Set(state.data.map(a=>a.question_id).filter(id=>
      !byId.has(id) && (archive.has(id) || (!study && saaCatalogOnline && archivedSaaIds.has(id))))).size;
    el('stats').textContent = `已做 ${current.size} / ${bank.length} · 最近答对 ${correct} · 错题 ${current.size - correct}`
      + (archived ? ` · 已下架题目的作答已保留（${archived} 道）` : '');
    if (el('saa-stat-done')) {
      el('saa-stat-done').textContent = `${current.size} / ${bank.length}`;
      el('saa-stat-right').textContent = correct;
      el('saa-stat-wrong').textContent = current.size - correct;
      const historical = el('saa-stat-archive');
      historical.hidden = !archived;
      historical.textContent = archived ? `已保留下架题目的 ${archived} 条作答。` : '';
    }
    return emptyWrongScope;
  }
  function addedScenario(q) {
    return q.category === 'scenario' && q.id >= 'saa-v1-052' && q.id <= 'saa-v1-083';
  }
  function expansionScenario(q) {
    return q.category === 'scenario' && ((q.id >= 'saa-v1-084' && q.id <= 'saa-v1-503') || q.exam_style_reviewed===true);
  }
  function matchesGroup(q, group) {
    if (group === 'all') return true;
    if (group === 'exam-reviewed') return q.exam_style_reviewed===true;
    if (sourceChapter && group === sourceChapter.group) {
      return useSourceGuide ? sourceGuideIds.has(Number(q.id.slice(-3))) :
        sourceChapter.examples.includes(q.id);
    }
    if (group.startsWith('guide-')) {
      return guideGroups.get(group)?.ids.includes(study ? q.id : Number(q.id.slice(-3))) || false;
    }
    if (study) return q.domain === group;
    if (group === 'new') return addedScenario(q);
    if (group === 'expansion') return expansionScenario(q);
    if (/^exp-[1-4]$/.test(group)) return expansionScenario(q) && q.domain === Number(group.slice(-1));
    return q.category === group;
  }
  const roundSize = 20;
  const roundTable = 'study_practice_rounds';
  const track = study?.slug || 'saa';
  async function loadArchive() {
    try {
      const r=await fetch('./qa-archive-'+track+'.json?v='+(track==='saa'?'4':'8'),{signal:AbortSignal.timeout(5000)});
      if(!r.ok)return;
      const rows=await r.json();
      if(!Array.isArray(rows))return;
      const idPattern=new RegExp('^'+track+'-v1-[0-9]{3}$');
      for(const q of rows) if(q && idPattern.test(q.id) && typeof q.prompt==='string' &&
          typeof q.explanation==='string' && Array.isArray(q.choices) && q.choices.every(v=>typeof v==='string') &&
          Array.isArray(q.correct) && q.correct.length>0 && q.correct.every(i=>Number.isInteger(i) && i>=0 && i<q.choices.length))
        archive.set(q.id,{...q,topic:study?study.domainTitle(q.domain):q.topic});
    } catch {}
  }
  const rangeNames = {all:'全部题目',unanswered:'未做',wrong:'错题'};
  const dateLabel = new Intl.DateTimeFormat('zh-CN', {dateStyle:'medium',timeStyle:'short'});
  const inMemory = new Map();
  let activeRound = null, completed = null, records = [], historyLimit = 10;
  let roundsSyncing = -1, roundsQueued = false, catalogReady = false, authReady = false;
  let roundSyncError = false, roundLocalError = false, roundHistoryLoaded = false;
  const historyRetry = el('round-history-retry');
  const historySignatures=new WeakMap();
  let historyReviewId=0;
  const resultViewKey='studyLabPracticeResult';
  function rememberResultView(id=null) {
    // A navigation entry may remember which result was open. No score or answer enters the URL.
    try {
      const entry=history.state;
      if(id===null && !Object.hasOwn(entry||{},resultViewKey))return;
      const next={...entry};
      if(id===null)delete next[resultViewKey];
      else next[resultViewKey]={track,id};
      history.replaceState(next,'');
    } catch {/* History is optional; the result remains available below. */}
  }
  const hold = name => key(state.user) + ':round-v1:' + name;
  const storeLocal = (name, value) => {
    const id = hold(name);
    inMemory.set(id,value);
    try {
      if (value === null) localStorage.removeItem(id);
      else localStorage.setItem(id, JSON.stringify(value));
      return true;
    } catch {return false;}
  };
  const loadLocal = (name, fallback) => {
    const id = hold(name);
    if (inMemory.has(id)) return inMemory.get(id);
    try {return JSON.parse(localStorage.getItem(id)) ?? fallback;} catch {return fallback;}
  };
  const roundKey = () => 'active:'+el('catalog-type').value+':'+el('filter').value;
  const categoryLabel = id => [...el('catalog-type').options].find(o => o.value===id)?.textContent || id;
  const correctPercent = record => new Intl.NumberFormat('zh-CN',{style:'percent',maximumFractionDigits:1})
    .format(record.correct_count / record.total_count);
  const roundTotals = record => `答对 ${record.correct_count} / ${record.total_count} · 答错 ${record.total_count-record.correct_count}`;
  const validAnswer = a => a && typeof a.question_id==='string' && typeof a.correct==='boolean' &&
    Array.isArray(a.selected) && a.selected.length>=1 && a.selected.length<=5 &&
    a.selected.every(index=>Number.isInteger(index) && index>=0 && index<=4);
  const validRecord = r => r && typeof r.round_id==='string' && Number.isFinite(Date.parse(r.completed_at)) &&
    Number.isInteger(r.total_count) && r.total_count>=1 && r.total_count<=roundSize && Number.isInteger(r.correct_count) &&
    r.correct_count>=0 && r.correct_count<=r.total_count && Object.hasOwn(rangeNames,r.filter_mode) &&
    typeof r.category==='string' && Array.isArray(r.answers) && r.answers.length===r.total_count &&
    r.answers.every(validAnswer) && r.answers.filter(a=>a.correct).length===r.correct_count;
  const validRound = r => r && typeof r.round_id==='string' && Array.isArray(r.ids) && r.ids.length>0 &&
    r.ids.length<=roundSize && r.ids.every(id=>typeof id==='string') && new Set(r.ids).size===r.ids.length &&
    Number.isInteger(r.index) && r.index>=0 && r.index<r.ids.length &&
    Array.isArray(r.answers) && r.answers.length<=r.ids.length && r.index<=r.answers.length &&
    r.answers.every((a,i)=>validAnswer(a) && a.question_id===r.ids[i]);
  const chapterResumeLink=el('saa-chapter-resume');
  function recoverableSaaChapter() {
    if (study || location.search || !catalogReady || !authReady || !state.client ||
        !accountNotice?.hidden || activeRound || completed ||
        el('catalog-type').value!=='all' || el('filter').value!=='all') return null;
    const saved=loadLocal('range',{});
    if (typeof saved?.category!=='string' || !saved.category.startsWith('chapter-') ||
        !Object.hasOwn(rangeNames,saved.filter)) return null;
    const chapter=window.StudySaaChapters?.lookup(saved.category.slice('chapter-'.length));
    if (!chapter || chapter.group!==saved.category || !chapter.examples.some(id=>byId.has(id))) return null;
    // Only advertise a known selectable chapter with a real current-bank draft.
    // The original practice entry retains responsibility for loading that draft.
    const round=loadLocal('active:'+chapter.group+':'+saved.filter,null);
    if (!validRound(round) || round.category!==chapter.group || round.filter_mode!==saved.filter ||
        !round.answers.length || !round.ids.every(id=>byId.has(id))) return null;
    return {chapter,round};
  }
  function renderSaaChapterResume() {
    if (!chapterResumeLink) return;
    const resume=recoverableSaaChapter();
    if (!resume) {
      chapterResumeLink.hidden=true;
      chapterResumeLink.removeAttribute('href');
      return;
    }
    const {chapter,round}=resume;
    const params=new URLSearchParams({set:chapter.group,from:chapter.id});
    if(round.filter_mode!=='all') params.set('range',round.filter_mode);
    const label=`「${chapter.title}」还有未完成的章节练习，继续第 ${round.index+1} 题`;
    const href='./practice.html?'+params;
    if(chapterResumeLink.getAttribute('href')!==href) chapterResumeLink.setAttribute('href',href);
    if(chapterResumeLink.textContent!==label) chapterResumeLink.textContent=label;
    chapterResumeLink.hidden=false;
  }
  if(chapterResumeLink) addEventListener('storage',event=>{
    if (authReady && (event.key===null || event.key===hold('range') || event.key?.startsWith(hold('active:chapter-'))))
      renderSaaChapterResume();
  });
  function filteredRange(f = el('filter').value) {
    const category = el('catalog-type').value, l = latest();
    return bank.filter(q => matchesGroup(q, category) &&
      (f === 'all' || (f === 'unanswered' ? !l.has(q.id) : l.has(q.id) && !isCorrect(q,l.get(q.id).selected))));
  }
  function renderEligibleCount(eligible) {
    const count=el('saa-eligible-count');
    if(!count)return;
    count.hidden=false;
    count.textContent=(onlinePracticeBank ? '符合条件 ' : '备用题中符合条件 ')+eligible+' 题';
  }
  function updateAvailability(revealScope=false) {
    if (!catalogReady || !authReady) return;
    const eligible=filteredRange().length;
    const emptyWrongScope=renderStats(eligible);
    const n=Math.min(roundSize,eligible);
    renderEligibleCount(eligible);
    const guideSelection=el('saa-guide-selection');
    if(guideSelection){
      const task=guideGroups.get(el('catalog-type').value);
      guideSelection.hidden=!task;
      el('saa-guide-name').textContent=task?task.id+' '+task.title:'';
    }
    const categorySelect=el('catalog-type'), filterSelect=el('filter');
    for (const option of categorySelect.querySelectorAll('[data-legacy]')) {
      option.hidden = !option.selected;
    }
    const scope=el('practice-scope');
    const applied=[categorySelect,filterSelect].filter(select=>select.value!=='all')
      .map(select=>select.selectedOptions[0]?.textContent.trim()).filter(Boolean);
    const appliedSummary=el('practice-filter-summary');
    if(appliedSummary){
      appliedSummary.textContent=applied.join(' · ');
      appliedSummary.hidden=!applied.length;
    }
    // Deep links and explicitly changed ranges reveal their controls. Normal
    // question navigation must respect a manually closed disclosure.
    if (scope && revealScope && applied.length && !scope.open) scope.open=true;
    const start=el('round-start');
    const unavailable=activeRound && activeRound.ids.some(id=>!questionById(id));
    start.disabled=activeRound ? !!unavailable : !n || !window.StudyPracticeSampler;
    start.textContent=activeRound ? `继续第 ${activeRound.index+1} 题` : n ? `开始 ${n} 题` : '开始练习';
    el('round-again').disabled=!n || !window.StudyPracticeSampler;
    const retryWrong=el('round-retry-wrong');
    if (retryWrong) {
      const wrongCount=completed && window.StudyPracticeSampler && el('filter').value!=='wrong'
        ? filteredRange('wrong').length : 0;
      retryWrong.hidden=!wrongCount;
      if (wrongCount) retryWrong.textContent='练本范围错题（'+wrongCount+'）';
    }
    const scopeMissing=missingSourceTask && new URLSearchParams(location.search).get('set')===originKey;
    if (scopeMissing) start.setAttribute('aria-describedby','round-range');
    else start.removeAttribute('aria-describedby');
    const emptyScopeHasQuestions=n===0 && bank.some(q=>matchesGroup(q,categorySelect.value));
    el('round-range').textContent=unavailable ? '未完成的一轮有题目暂时无法加载，进度已保留。请刷新页面重试。'
      : scopeMissing ? '原考纲任务未载入。当前是普通练习，不限定在原任务；可刷新重试或返回考纲。'
      : activeRound ? `本轮 ${activeRound.ids.length} 题。切换范围会保留这轮进度。`
      : !window.StudyPracticeSampler ? '抽题组件没载入，请刷新页面。'
      : n===0 && guideGroups.has(categorySelect.value) && !emptyScopeHasQuestions
        ? '本次未加载此考点的代表题，可以刷新重试或返回考纲。'
      : emptyScopeHasQuestions && emptyWrongScope
        ? '当前范围没有错题。可把作答状态改为「不限状态」。'
      : n===0 ? '当前筛选没有题目，试试切换题库或作答状态。'
      : n<roundSize ? `这个范围只有 ${n} 道符合条件的题，本轮按 ${n} 题计分。`
      : '每轮随机抽 20 题，不重复，优先抽常错和少做的题。';
    // The existing account notice may settle later in this same browser task.
    if(chapterResumeLink) queueMicrotask(renderSaaChapterResume);
  }
  function restoreRange(restorePreferences=false,revealScope=restorePreferences) {
    if (!catalogReady || !authReady) return;
    if (restorePreferences) {
      const prefs=loadLocal('range',{});
      const category=el('catalog-type');
      const params=new URLSearchParams(location.search);
      const requestedGroup=params.get('set'), requestedRange=params.get('range');
      const available = value => [...category.options].some(o=>o.value===value && !o.disabled);
      category.value=params.has('set') ? (available(requestedGroup) ? requestedGroup : 'all')
        : available(prefs?.category) ? prefs.category : 'all';
      el('filter').value=params.has('set') || params.has('range') ?
        (Object.hasOwn(rangeNames,requestedRange) ? requestedRange : 'all') :
        prefs?.category===category.value && Object.hasOwn(rangeNames,prefs?.filter) ? prefs.filter : 'all';
    }
    const old=loadLocal(roundKey(),null);
    activeRound=validRound(old)?old:null;
    completed=null;
    el('round-result').hidden=true;
    updateAvailability(revealScope);
    renderRoundQuestion(false);
    const last=restorePreferences && !activeRound && history.state?.[resultViewKey];
    // Only inspect the records already loaded for the current user or guest.
    const localResult=last?.track===track && records.find(record=>record.round_id===last.id &&
      record.category===el('catalog-type').value && record.filter_mode===el('filter').value);
    if(localResult) {
      showCompletedResult(localResult,false);
      requestAnimationFrame(()=>{
        if (completed===localResult && !location.hash && document.activeElement===document.body)
          el('round-result').scrollIntoView({block:'start'});
      });
    }
  }
  function selectRange() {
    rememberResultView();
    const category=el('catalog-type').value, filter=el('filter').value;
    storeLocal('range',{category,filter});
    const url=new URL(location.href);
    // An explicit lesson/blueprint link chooses the initial range, not every reload.
    if(url.searchParams.has('set')||url.searchParams.has('range')){
      url.searchParams.set('set',category);
      url.searchParams.set('range',filter);
      history.replaceState(history.state,'',url);
      updateAccountReturn();
    }
    restoreRange(false,true);
  }
  function focusSection(id, scrollId=id) {
    el(id).focus({preventScroll:true});
    el(scrollId).scrollIntoView({block:'start'});
  }
  function focusCurrentQuestion() {
    focusSection('question-title',modernPractice?'round-question':'question-title');
  }
  function startRound() {
    if (!authReady) return;
    if (activeRound) {
      rememberResultView();
      if(state.current)focusCurrentQuestion();
      return;
    }
    if(!window.StudyPracticeSampler)return;
    const picked=window.StudyPracticeSampler.draw(filteredRange(),state.data,roundSize);
    if (!picked.length) {updateAvailability();return;}
    rememberResultView();
    activeRound={round_id:crypto.randomUUID(),category:el('catalog-type').value,
      filter_mode:el('filter').value,ids:picked.map(q=>q.id),index:0,answers:[]};
    storeLocal('range',{category:activeRound.category,filter:activeRound.filter_mode});
    const saved=storeLocal(roundKey(),activeRound);
    completed=null;
    el('round-result').hidden=true;
    updateAvailability();
    renderRoundQuestion(true);
    if(!saved) el('round-warning').textContent='浏览器无法保存这轮进度；刷新前请先做完。';
  }
  // Review navigation is local to this answer. Do not change round state or browser history.
  const reviewReturn=el('back-to-answer');
  reviewReturn?.addEventListener('click',()=>focusSection('saa-feedback-title','feedback'));
  el('back-to-question')?.addEventListener('click',focusCurrentQuestion);
  const reasonJump=el('jump-to-reasons');
  reasonJump?.addEventListener('click',()=>{
    const content=el('qa-answer-content');
    const details=content.querySelector('.qa-beginner-professional');
    if(details)details.open=true;
    const destination=details?.querySelector('summary')||content.querySelector('#active-choice-review-title');
    if(!destination)return;
    destination.focus({preventScroll:true});
    destination.scrollIntoView({block:'start'});
  });
  function renderPracticeExplanation(target,q,selected,showOfficialTabHint=true) {
    window.StudyQaExplanation.render(target,q,selected);
    const source=modernPractice && showOfficialTabHint && target.querySelector('a.qa-source[target="_blank"]');
    if(source)source.textContent='AWS 官方文档 · 新标签页';
    const terms=target.querySelector(':scope > .qa-terms');
    if(!modernPractice || !terms)return;
    // A separate tab leaves this answer, and any other draft or open review,
    // where it is. Not every detected acronym has a matching course term ID.
    const link=document.createElement('a');
    link.className='qa-course-glossary';
    link.href=study ? './track.html?course='+study.slug+'#glossary' : './saa.html#glossary';
    link.target='_blank';
    link.rel='noopener noreferrer';
    link.textContent='查本考试缩写 · 新标签页';
    link.setAttribute('aria-label','查本考试缩写（新标签页，关闭后回到当前解析）');
    terms.after(link);
  }
  function renderAnswer(q,record) {
    el('answer-selection').hidden=true;
    const feedback=el('feedback');
    feedback.dataset.outcome=record.correct?'right':'wrong';
    feedback.hidden=false;
    el('qa-answer-status').textContent=record.correct?'答对了。':'答错了。';
    if(reviewReturn){
      reviewReturn.hidden=false;
      const letters=indices=>indices.map(i=>String.fromCharCode(65+i)).join('、');
      const comparison=el('answer-comparison');
      comparison.textContent='你选了 '+letters(record.selected);
      if(!record.correct){
        const correction=document.createElement('strong');
        correction.textContent='正确答案 '+letters(q.correct);
        comparison.append(' ',correction);
      }
    }
    el('choices').querySelectorAll('label.answer').forEach((label,i)=>{
      const selected=record.selected.includes(i);
      const correct=q.correct.includes(i);
      const badge=label.querySelector('.saa-option-grade');
      if(!badge) return;
      label.dataset.grade=correct?(selected?'right':'missed'):(selected?'wrong':'unpicked');
      badge.textContent=correct?(selected?'选对了':'正确选项 · 未选'):(selected?'选错了':'');
      badge.hidden=!badge.textContent;
    });
    const progress=el('round-progress');
    if(progress && activeRound)progress.value=activeRound.answers.length;
    const content=el('qa-answer-content');
    renderPracticeExplanation(content,q,record.selected);
    // Before a beginner lesson is attached, archived/backup answers already
    // have an in-flow options list. Make the same shortcut useful there.
    if(reasonJump){
      const choices=content.querySelector('.qa-choices');
      const title=choices?.previousElementSibling;
      reasonJump.hidden=!title?.classList.contains('qa-heading');
      if(!reasonJump.hidden){
        choices.id='active-choice-review';
        title.id='active-choice-review-title';
        title.tabIndex=-1;
        reasonJump.textContent=title.textContent+' ↓';
        reasonJump.setAttribute('aria-controls',choices.id);
      }
    }
  }
  const selectedNow=()=>[...new FormData(el('quiz-form')).getAll('choice')].map(Number);
  const roundWarning=el('round-warning');
  const warningHome=roundWarning.parentElement;
  function resetRoundWarning(){
    roundWarning.textContent='';
    if(roundWarning.parentElement!==warningHome)warningHome.prepend(roundWarning);
    return roundWarning;
  }
  function reflectSelection(q, selected, answered=false){
    const note=el('answer-selection');
    note.hidden=answered||q.correct.length===1;
    note.textContent=note.hidden?'':`已选 ${selected.length} / ${q.correct.length} 项`;
  }
  function readDraft(round,q){
    const d=round.draft;
    // Do not restore draft positions against another question or treat a draft as a graded answer.
    if(d?.id!==q.id||!Array.isArray(d.selected)||d.selected.length>q.correct.length||
       new Set(d.selected).size!==d.selected.length||
       !d.selected.every(i=>Number.isInteger(i)&&i>=0&&i<q.choices.length))return [];
    return d.selected;
  }
  function nextLabel(round) {
    if(!round.answers[round.index])return '提交并看解析';
    return round.index===round.ids.length-1?'查看本轮结果':'下一题';
  }
  function renderRoundQuestion(focus) {
    const round=activeRound;
    const q=round && round.ids.every(id=>questionById(id)) ? questionById(round.ids[round.index]) : null;
    state.current=q || null;
    el('round-question').hidden=!q;
    resetRoundWarning();
    el('choices').querySelectorAll('label').forEach(n=>n.remove());
    el('feedback').hidden=true;
    if(reviewReturn)reviewReturn.hidden=true;
    if(reasonJump){
      reasonJump.hidden=true;
      reasonJump.removeAttribute('aria-controls');
      reasonJump.removeAttribute('aria-expanded');
    }
    delete el('feedback').dataset.outcome;
    el('qa-answer-content').replaceChildren();
    el('quiz-form').hidden=!q;
    if(!q) return;
    const index=round.index;
    const record=round.answers[index];
    const selected=record?.selected||readDraft(round,q);
    el('previous').disabled=index===0;
    el('next').disabled=false;
    el('next').textContent=nextLabel(round);
    el('counter').textContent=`第 ${index+1} / ${round.ids.length} 题 · ${q.topic}`;
    const display=window.StudySaaPlain?.display?.(q)??q;
    el('question-title').textContent=display.prompt;
    const progress=el('round-progress');
    if(progress){progress.max=round.ids.length;progress.value=round.answers.length;}
    el('choice-legend').textContent=q.correct.length>1 ? `多选题（选 ${q.correct.length} 项）` : '单选题';
    display.choices.forEach((answer,i)=>{
      const label=document.createElement('label'); label.className='answer';
      const input=document.createElement('input');
      input.type=q.correct.length>1?'checkbox':'radio';
      input.name='choice'; input.value=i;
      input.checked=selected.includes(i);
      input.disabled=!!record;
      const content=document.createElement('span');
      content.textContent=answer;
      if(modernPractice){
        const key=document.createElement('span');
        key.className='saa-option-key';key.setAttribute('aria-hidden','true');key.textContent=String.fromCharCode(65+i);
        const badge=document.createElement('span');
        badge.className='saa-option-grade';badge.hidden=true;
        content.append(' ',badge);
        label.append(input,key,content);
      } else {
        label.append(input,content);
      }
      el('choices').append(label);
    });
    reflectSelection(q,selected,!!record);
    if(record) renderAnswer(q,record);
    if(focus)focusCurrentQuestion();
  }
  function recordAnswer() {
    const q=state.current, round=activeRound;
    if (!q || !round) return false;
    if (round.answers[round.index]) return true;
    const warning=resetRoundWarning();
    const selected=selectedNow();
    if (selected.length!==q.correct.length) {
      // Replace the text node so the alert is announced even for a repeated press.
      warning.append(document.createTextNode(!selected.length
        ? '还没有选择答案，请先选再继续。' : `这道题需要选 ${q.correct.length} 项，选齐再继续。`));
      return false;
    }
    const record={question_id:q.id,selected,correct:isCorrect(q,selected)};
    round.answers.push(record);
    delete round.draft;
    state.data.push({attempt_id:crypto.randomUUID(),question_id:q.id,selected,answered_at:new Date().toISOString(),pending:!!state.user});
    const saved=persist();
    const activeSaved=storeLocal(roundKey(),round);
    el('round-warning').textContent=activeSaved?'':'浏览器无法保存这轮进度；刷新前请先做完。';
    renderAnswer(q,record);
    el('next').textContent=nextLabel(round);
    el('choices').querySelectorAll('input').forEach(input=>{input.disabled=true;});
    renderStats();
    // The current round stays fixed; only the filtered bank count changes after grading.
    if(el('filter').value!=='all') renderEligibleCount(filteredRange().length);
    if(state.user) void sync();
    else if(saved) el('sync-status').textContent='已保存在当前浏览器。';
    return true;
  }
  function moveRound(delta) {
    if(!activeRound || !state.current) return;
    if(delta===1 && !activeRound.answers[activeRound.index]) {
      // Submitting must never skip the explanation, including after the final question.
      if(recordAnswer()) {
        if(modernPractice) focusSection('saa-feedback-title','feedback');
        else el('qa-answer-status').scrollIntoView({block:'start'});
      } else el('round-warning').scrollIntoView({block:'nearest'});
      return;
    }
    if(delta===1 && activeRound.index===activeRound.ids.length-1) {finishRound();return;}
    activeRound.index=Math.max(0,activeRound.index+delta);
    const saved=storeLocal(roundKey(),activeRound);
    renderRoundQuestion(true);
    updateAvailability();
    if(!saved) el('round-warning').textContent='浏览器无法保存这轮进度；刷新前请先做完。';
  }
  function finishRound() {
    const r=activeRound;
    if(!r || r.answers.length!==r.ids.length) return;
    completed={round_id:r.round_id,category:r.category,filter_mode:r.filter_mode,
      completed_at:new Date().toISOString(),answers:r.answers,total_count:r.ids.length,
      correct_count:r.answers.filter(a=>a.correct).length,pending:!!state.user};
    records=[completed,...records.filter(x=>x.round_id!==completed.round_id)];
    roundLocalError=!storeLocal('history',records);
    storeLocal(roundKey(),null);
    activeRound=null;
    renderRoundQuestion(false);
    rememberResultView(completed.round_id);
    showCompletedResult(completed,true);
    if(state.user) void syncRoundHistory();
  }
  function showCompletedResult(record,focus) {
    completed=record;
    updateAvailability();
    el('round-result').hidden=false;
    const value=el('round-score-value'), right=el('round-score-right'), wrong=el('round-score-wrong');
    if(value && right && wrong){
      value.textContent=correctPercent(completed);
      right.textContent=completed.correct_count+' / '+completed.total_count+' 题';
      wrong.textContent=(completed.total_count-completed.correct_count)+' 题';
    } else {
      el('round-result-score').textContent='正确率 '+correctPercent(completed)+' · '+roundTotals(completed);
    }
    const wrongReview=el('round-result-history-wrong');
    if(wrongReview)wrongReview.hidden=completed.correct_count===completed.total_count;
    el('round-result-history').textContent='回看本轮全部解析';
    renderHistory();
    if(focus)focusSection('round-result-title');
  }
  function setHistoryWrongOnly(details,onlyWrong) {
    const scope=details.querySelector(':scope > .saa-review-scope input');
    const right=details.querySelector(':scope > .saa-review-groups > [data-outcome="right"]');
    if(!scope || !right)return;
    scope.checked=right.hidden=onlyWrong;
  }
  function reviewContents(details,record) {
    if(details.querySelector('.round-review')) return;
    const createReviewList=()=>{
      const list=document.createElement('ol');
      list.className='round-review';
      list.setAttribute('role','list');
      return list;
    };
    const addReviewItem=(list,answer,i)=>{
      const q=questionById(answer.question_id);
      const li=document.createElement('li');li.value=i+1;
      const label=`第 ${i+1} 题 · ${answer.correct?'答对':'答错'}`;
      if(!q){
        if(modernPractice){
          li.className='saa-review-unavailable';
          li.textContent=label+' · 解析暂不可用。';
        } else li.textContent=`题目 ${answer.question_id} 当前不可查看。`;
        list.append(li);
        return;
      }
      const item=document.createElement('details');item.className='qa-history-item';
      const heading=document.createElement('summary');
      heading.textContent=label+' · '+(window.StudySaaPlain?.display?.(q)??q).prompt;
      item.append(heading);
      item.addEventListener('toggle',()=>{
        if(!item.open || item.querySelector('.qa-explanation'))return;
        const content=document.createElement('div');content.className='qa-explanation';
        renderPracticeExplanation(content,q,answer.selected,!answer.correct && byId.has(q.id));item.append(content);
      });
      li.append(item);list.append(li);
    };
    const order=record.answers.map((a,i)=>({a,i}));
    if(!modernPractice){
      const list=createReviewList();
      for(const {a,i} of order.sort((x,y)=>Number(x.a.correct)-Number(y.a.correct)))addReviewItem(list,a,i);
      details.append(list);
      return;
    }
    const groups=document.createElement('div');groups.className='saa-review-groups';
    for(const correct of [false,true]){
      const matches=order.filter(({a})=>a.correct===correct);
      if(!matches.length)continue;
      const group=document.createElement('div');group.className='saa-review-group';
      group.dataset.outcome=correct?'right':'wrong';
      const title=document.createElement('h3');
      title.textContent=(correct?'答对 ':'错题 ')+matches.length;
      if(!correct)title.tabIndex=-1;
      const list=createReviewList();
      for(const {a,i} of matches)addReviewItem(list,a,i);
      group.append(title,list);
      groups.append(group);
    }
    const wrong=groups.querySelector('[data-outcome="wrong"]');
    const right=groups.querySelector('[data-outcome="right"]');
    if(wrong&&right){
      const label=document.createElement('label');
      label.className='saa-review-scope';
      const filter=document.createElement('input');
      filter.type='checkbox';
      right.id='history-correct-'+(++historyReviewId);
      filter.setAttribute('aria-controls',right.id);
      filter.addEventListener('change',()=>setHistoryWrongOnly(details,filter.checked));
      label.append(filter,document.createTextNode('只看错题'));
      details.append(label);
    }
    details.append(groups);
  }
  function renderHistory(rebuild=true) {
    const pending=records.some(r=>r.pending);
    el('round-history-status').textContent=!authReady?'正在读取成绩…'
      : !state.user ? (roundLocalError?'浏览器无法保存成绩；只能在当前页面查看。':'游客成绩只保存在这个浏览器。')
      : roundSyncError ? '成绩暂时未能同步。可点「重新同步」重试。'
      : pending?'有成绩等待同步…' : roundsSyncing===state.epoch?'正在同步成绩…':'成绩随账号同步。';
    if(completed) {
      const saved=records.find(r=>r.round_id===completed.round_id);
      el('round-result-status').textContent=state.user ?
        (saved?.pending ? (roundSyncError?'暂未同步，请稍后重试。':'正在同步成绩…') : '成绩已同步到账号。')
        : roundLocalError?'成绩暂时只在当前页面。':'成绩已保存到当前浏览器。';
    }
    // An empty cache does not mean the signed-in account has no history.
    el('round-history-empty').hidden=!authReady || records.length>0 || (!!state.user && !roundHistoryLoaded);
    if(historyRetry) historyRetry.hidden=!state.user || !roundSyncError;
    if(!rebuild) return;
    const list=el('round-history-list'),more=el('round-history-more');
    const focused=modernPractice ? document.activeElement : null;
    const focusedRow=focused?.closest('#round-history-list > li');
    const focusedRound=focusedRow?.firstElementChild.dataset.roundId;
    const existing=new Map([...list.children].map(li=>[li.firstElementChild.dataset.roundId,li]));
    more.hidden=records.length<=historyLimit;
    const sorted=[...records].sort((a,b)=>Date.parse(b.completed_at)-Date.parse(a.completed_at)||b.round_id.localeCompare(a.round_id));
    const selected=new Set();
    for(const [i,record] of sorted.slice(0,historyLimit).entries()) {
      const when=dateLabel.format(new Date(record.completed_at));
      const category=categoryLabel(record.category), filter=rangeNames[record.filter_mode];
      const chapter=modernPractice && !study && category===record.category && category.startsWith('chapter-')
        ? window.StudySaaChapters?.lookup(category.slice('chapter-'.length)) : null;
      const scope=chapter?.group===record.category ? '章节相关题：'+chapter.title : category;
      // A known question subset can include every answer status without being the entire catalog.
      const status=modernPractice && record.filter_mode==='all' && record.category!=='all' && scope!==record.category
        ? '不限状态' : filter;
      const range=scope===status?scope:scope+' · '+status;
      const totals=roundTotals(record);
      const signature=JSON.stringify([when,range,totals,record.answers.map(a=>[a.question_id,a.correct,a.selected])]);
      let li=existing.get(record.round_id);
      if(!li||historySignatures.get(li)!==signature){
        const wasOpen=li?.firstElementChild.open;
        const wasOnlyWrong=li?.querySelector('.saa-review-scope input')?.checked===true;
        li=document.createElement('li');
        const details=document.createElement('details'),summary=document.createElement('summary');
        const score=document.createElement('strong');score.textContent=correctPercent(record);
        if(modernPractice){
          summary.className='saa-round-history-summary';
          const meta=document.createElement('span');
          meta.className='saa-round-history-meta';
          const time=document.createElement('time');time.dateTime=record.completed_at;time.textContent=when;
          const mode=document.createElement('span');mode.textContent=range;
          meta.append(time,mode);
          const recap=document.createElement('span');recap.className='saa-round-history-recap';
          const count=document.createElement('span');count.textContent=totals;
          recap.append(score,count);
          summary.append(meta,recap);
        } else {
          summary.append(score,document.createTextNode(totals+' · '+when+' · '+category+' / '+filter));
        }
        details.dataset.roundId=record.round_id;
        details.append(summary);
        details.addEventListener('toggle',()=>{if(details.open)reviewContents(details,record);});
        if(wasOpen){
          details.open=true;
          reviewContents(details,record);
          setHistoryWrongOnly(details,wasOnlyWrong);
        }
        li.append(details);
        historySignatures.set(li,signature);
      }
      // A cloud acknowledgement often changes only sync status; keep expanded answers,
      // their nested plain-language details and focus in the existing DOM in that case.
      if(list.children[i]!==li)list.insertBefore(li,list.children[i]||null);
      selected.add(li);
    }
    for(const li of [...list.children])if(!selected.has(li))li.remove();
    // A newer synced result can push the focused round out of the current page.
    if(focusedRound && document.activeElement===document.body){
      const replacement=[...selected].find(li=>li.firstElementChild.dataset.roundId===focusedRound);
      const target=(focused.isConnected?focused:replacement?.querySelector('summary'))
        || (!more.hidden ? more : el('round-history-title'));
      target.focus({preventScroll:true});
      target.scrollIntoView({block:'nearest'});
    }
  }
  function setupHistory() {
    completed=null;
    const local=loadLocal('history',[]);
    records=Array.isArray(local)?local.filter(validRecord):[];
    historyLimit=10;
    roundHistoryLoaded=false;
    roundSyncError=false;
    roundLocalError=false;
    roundsQueued=false;
    el('round-history-list').replaceChildren();
    renderHistory();
  }
  async function syncRoundHistory() {
    if(!state.user || !state.client) return;
    const epoch=state.epoch, uid=state.user.id;
    const current=()=>epoch===state.epoch && state.user?.id===uid;
    if(roundsSyncing===epoch){roundsQueued=true;return;}
    roundsSyncing=epoch;
    roundHistoryLoaded=false;
    roundSyncError=false;
    renderHistory(false);
    try{
      const pending=records.filter(r=>r.pending);
      for(let n=0;n<pending.length;n+=50){
        if(!current())return;
        const batch=pending.slice(n,n+50).map(({round_id,completed_at,filter_mode,category,total_count,correct_count,answers})=>
          ({user_id:uid,track,round_id,completed_at,filter_mode,category,total_count,correct_count,answers}));
        const {error}=await state.client.from(roundTable).upsert(batch,{onConflict:'user_id,track,round_id',ignoreDuplicates:true});
        if(error)throw error;
      }
      const remote=[];
      for(let from=0;;from+=100){
        if(!current())return;
        const {data,error}=await state.client.from(roundTable)
          .select('round_id,completed_at,filter_mode,category,total_count,correct_count,answers')
          .eq('user_id',uid).eq('track',track).order('completed_at',{ascending:false})
          .order('round_id',{ascending:false}).range(from,from+99);
        if(error || !Array.isArray(data) || !data.every(validRecord))throw error||Error('Invalid round history');
        remote.push(...data);
        if(data.length<100)break;
      }
      if(!current())return;
      const merged=new Map(records.map(r=>[r.round_id,r]));
      for(const r of remote)merged.set(r.round_id,r);
      records=[...merged.values()];
      roundHistoryLoaded=true;
      roundLocalError=!storeLocal('history',records);
    } catch {
      if(current()) roundSyncError=true;
    } finally {
      if(roundsSyncing===epoch) roundsSyncing=-1;
      if(current()) {
        const retry=roundsQueued;
        roundsQueued=false;
        renderHistory();
        if(retry)void syncRoundHistory();
      }
    }
  }
  function describeAccount() {
    const user=state.user;
    const ready=!!state.client && !user;
    const registering = authMode === 'signup';
    if (accountPageLink) accountPageLink.textContent = user ? '管理账号' : authReady ? '登录 / 注册' : '账号入口';
    el('account-summary').textContent = user ? '已登录 · 进度同步' : '登录 / 注册 · 同步进度';
    el('sign-in').hidden = !ready || registering;
    el('sign-up').hidden = !ready || !registering || signupEnabled !== true;
    el('auth-mode').hidden = !ready;
    el('auth-mode').textContent = registering ? '已有账号？去登录' : '注册账号';
    el('sign-out').hidden = !user;
    el('sync-now').hidden = !user;
    el('auth-message').textContent = user ? '已登录。这里只加载该账号的刷题记录。' :
      !ready ? '正在连接账号服务。游客也可以练习。' :
      !registering ? '登录后可跨设备同步。游客练习保存在当前浏览器，不会自动并入账号。' :
      signupEnabled === false ? '本站暂未开放自助注册。已有账号仍可登录。' :
      signupEnabled === null ? '暂时无法连接注册服务。可以先登录，或稍后重试。' :
      signupEnabled === undefined ? '正在检查注册服务…' : '';
  }
  async function checkSignupEnabled() {
    const config = window.SAA_SUPABASE;
    if (!state.client || !configValid(config)) return;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch(config.url+'/auth/v1/settings',
        {headers:{apikey:config.publishableKey},signal:controller.signal});
      if(!response.ok) throw Error('Unable to check signup availability.');
      const settings = await response.json();
      if (typeof settings.disable_signup !== 'boolean') throw Error('Invalid auth settings.');
      signupEnabled = !settings.disable_signup && settings.external?.email === true && settings.mailer_autoconfirm === false;
    } catch { signupEnabled = null; }
    finally {
      clearTimeout(timer);
      if (authMode === 'signup' && !authPending && !state.user) {
        describeAccount();
        if (signupEnabled && document.activeElement===el('auth-mode')) el('signup-email').focus();
      }
    }
  }
  function setupAuthMode(mode, focus = false) {
    authMode = mode;
    describeAccount();
    if (focus) (mode === 'signup' && signupEnabled !== true ? el('auth-mode') :
      el(mode === 'signup' ? 'signup-email' : 'email')).focus();
    if (mode === 'signup') void checkSignupEnabled();
  }
  function acceptUser(user) {
    if((user?.id || null) === (state.user?.id || null) && authReady) return;
    state.epoch++;
    state.user=user; state.data=read(user);
    authReady=true;
    describeAccount(); setupHistory();
    renderStats(); restoreRange(true);
    if(user) {void sync(); void syncRoundHistory();}
    else el('sync-status').textContent='游客模式 · 仅本机保存';
  }
  async function sync() {
    if (!state.user || !state.client) return;
    if (state.busy) { rerun = true; return; }
    state.busy = true;
    const epoch = state.epoch, uid = state.user.id;
    const current = () => epoch === state.epoch && state.user?.id === uid;
    el('sync-status').textContent = '正在同步…';
    try {
      const pending = state.data.filter(a => a.pending);
      for(let n=0;n<pending.length;n+=100) {
        if(!current()) return;
        const batch = pending.slice(n,n+100).map(({attempt_id,question_id,selected,answered_at}) => ({user_id:uid,attempt_id,question_id,selected,answered_at,...(study?{track:study.slug}:{})}));
        const {error} = await state.client.from(table).upsert(batch,{onConflict:'user_id,attempt_id',ignoreDuplicates:true});
        if(error) throw error;
      }
      const remote=[];
      for(let from=0;;from+=500){
        if(!current()) return;
        let q = state.client.from(table).select('attempt_id,question_id,selected,answered_at').eq('user_id',uid);
        if(study) q=q.eq('track',study.slug);
        const {data,error}=await q.order('created_at',{ascending:true}).order('attempt_id',{ascending:true}).range(from,from+499);
        if(error) throw error;
        remote.push(...data);
        if(data.length<500) break;
      }
      if(!current()) return;
      const merged=new Map(state.data.map(a => [a.attempt_id,a]));
      for(const a of remote) merged.set(a.attempt_id,a);
      state.data=[...merged.values()];
      persist(); renderStats();
      updateAvailability();
      el('sync-status').textContent = state.data.some(a=>a.pending) ? '有新记录等待同步。' : '已同步，可在另一台设备登录查看。';
    } catch {
      if(current()) el('sync-status').textContent='暂时无法同步；本机记录保留。请检查连接后点「重新同步」。';
    } finally {
      state.busy=false;
      if(rerun) {rerun=false; if(state.user) void sync();}
    }
  }
  el('quiz-form').addEventListener('submit',event=>{
    event.preventDefault();
    moveRound(1);
  });
  el('quiz-form').addEventListener('change',event=>{
    const round=activeRound,q=state.current;
    if(!round||!q||round.answers[round.index]||event.target.name!=='choice')return;
    const warning=resetRoundWarning();
    const selected=selectedNow();
    if(selected.length>q.correct.length){
      event.target.checked=false;
      const option=modernPractice && getComputedStyle(warningHome).position==='static'
        ? event.target.closest('label.answer') : null;
      // One live alert. Put it next to the attempted choice when the pager is not pinned.
      if(option)option.before(warning);
      warning.textContent=`最多选 ${q.correct.length} 项，想换选项请先取消一项。`;
      if(option)warning.scrollIntoView({block:'nearest'});
      return;
    }
    round.draft={id:q.id,selected};
    reflectSelection(q,selected);
    if(!storeLocal(roundKey(),round))warning.textContent='浏览器未保存本次选择；刷新前请先提交。';
  });
  el('catalog-type').addEventListener('change',selectRange);
  el('filter').addEventListener('change',selectRange);
  el('round-start').addEventListener('click',startRound);
  el('practice-wrong')?.addEventListener('click',()=>{
    el('catalog-type').value='all';
    el('filter').value='wrong';
    selectRange();
    if(!el('round-start').disabled) startRound();
    else focusSection('progress-title');
  });
  el('round-again').addEventListener('click',startRound);
  el('round-retry-wrong')?.addEventListener('click',()=>{
    if (!completed || !authReady || !filteredRange('wrong').length) { updateAvailability(); return; }
    el('filter').value='wrong';
    selectRange();
    // Keep an unfinished wrong-question round if the same range already has one.
    if (el('round-start').disabled) focusSection('progress-title');
    else startRound();
  });
  el('qa-reviewed-start').addEventListener('click',()=>{
    el('catalog-type').value='exam-reviewed';
    el('filter').value='all';
    selectRange();
    if(activeRound) renderRoundQuestion(true);
    else startRound();
  });
  el('previous').addEventListener('click',()=>moveRound(-1));
  const syncAll=()=>{void sync();void syncRoundHistory();};
  el('sync-now').addEventListener('click',syncAll);
  historyRetry?.addEventListener('click',()=>{
    el('round-history-title').focus({preventScroll:true});
    syncAll();
  });
  window.addEventListener('online',syncAll);
  el('round-history-more').addEventListener('click',()=>{
    const list=el('round-history-list');
    const previousCount=list.children.length;
    historyLimit+=10;
    renderHistory();
    if(modernPractice){
      const firstNewSummary=list.children[previousCount]?.querySelector('summary');
      if(firstNewSummary){
        firstNewSummary.focus({preventScroll:true});
        firstNewSummary.scrollIntoView({block:'nearest'});
      }
    }
  });
  const plainClick=e=>!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey;
  el('round-history-link').addEventListener('click',e=>{
    if(plainClick(e)){e.preventDefault();focusSection('round-history-title');}
  });
  el('round-history-back').addEventListener('click',e=>{
    if(plainClick(e)){e.preventDefault();focusSection('progress-title');}
  });
  function openResultReview(e,onlyWrong) {
    if(!plainClick(e))return;
    e.preventDefault();
    const item=[...el('round-history-list').querySelectorAll(':scope > li > details')]
      .find(d=>d.dataset.roundId===completed?.round_id);
    if(!item){focusSection('round-history-title');return;}
    item.open=true;
    reviewContents(item,completed);
    setHistoryWrongOnly(item,onlyWrong);
    const destination=(onlyWrong && item.querySelector('.saa-review-group[data-outcome="wrong"] h3'))
      || item.querySelector('summary');
    destination.focus({preventScroll:true});
    destination.scrollIntoView({block:'start'});
  }
  el('round-result-history').addEventListener('click',e=>openResultReview(e,false));
  el('round-result-history-wrong')?.addEventListener('click',e=>openResultReview(e,true));
  el('auth-mode').addEventListener('click',()=>{
    if (authPending) return;
    el('signup-password').value = '';
    el('password').value = '';
    setupAuthMode(authMode === 'signup' ? 'login' : 'signup', true);
  });
  el('sign-in').addEventListener('submit',async e=>{
    e.preventDefault(); if(!state.client || authPending || state.user)return;
    const button=e.currentTarget.querySelector('button');
    authPending=button.disabled=el('auth-mode').disabled=true;
    const password=el('password');
    el('auth-message').textContent='正在登录…';
    try {
      const {data,error}=await state.client.auth.signInWithPassword({email:el('email').value.trim(),password:password.value});
      if(error) throw error;
      password.value='';
      acceptUser(data.session?.user || null);
    } catch(error) {
      el('auth-message').textContent=error?.code==='email_not_confirmed' ?
        '请先打开注册验证邮件，再来登录。' : '登录失败。请确认邮箱、密码和网络。';
    } finally {authPending=button.disabled=el('auth-mode').disabled=false;}
  });
  el('sign-up').addEventListener('submit',async e=>{
    e.preventDefault();
    if(!state.client || authPending || state.user || signupEnabled !== true)return;
    const button=el('signup-submit'), password=el('signup-password');
    const email=el('signup-email').value.trim();
    if(new TextEncoder().encode(password.value).length>72) {
      el('auth-message').textContent='密码太长，请缩短后重试。';
      password.focus();
      return;
    }
    authPending=button.disabled=el('auth-mode').disabled=true;
    el('auth-message').textContent='正在提交注册…';
    try {
      const {data,error}=await state.client.auth.signUp({
        email,password:password.value, options:{emailRedirectTo:new URL('./practice.html',location.href).href}
      });
      if(error) throw error;
      password.value='';
      if (data.session?.user) {
        await state.client.auth.signOut({scope:'local'});
        signupEnabled=false;
        describeAccount();
        el('auth-message').textContent='注册配置暂时不可用，请稍后重试。';
        return;
      }
      el('email').value=email;
      setupAuthMode('login',true);
      el('auth-message').textContent='如果该邮箱可以注册，请到收件箱或垃圾邮件里查看验证链接。已有账号可直接登录。';
    } catch(error) {
      const code=error?.code;
      if(code==='signup_disabled') {
        signupEnabled=false;
        describeAccount();
        el('auth-mode').focus();
      } else {
        el('auth-message').textContent=code==='weak_password' ? '请使用更强的密码后重试。' :
          code==='over_email_send_rate_limit'||code==='over_request_rate_limit' ? '请求过于频繁，请稍后再试。' :
          code==='email_address_not_authorized' ? '本站暂时无法向该邮箱发送验证邮件，请稍后再试。' :
          '没能提交注册。请检查邮箱和网络，稍后再试。';
      }
    } finally {authPending=button.disabled=el('auth-mode').disabled=false;}
  });
  el('sign-out').addEventListener('click',async()=>{
    if(!state.client)return;
    try {
      const {error}=await state.client.auth.signOut({scope:'local'});
      if(error) throw error;
    } catch {el('auth-message').textContent='暂时无法退出，请重试。';}
  });
  function loadSDK(){
    return sdkLoad ??= new Promise((resolve,reject)=>{
      const s=document.createElement('script');
      s.src='https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js';
      s.integrity='sha384-52qrr4g2otI6DO3GY9aVkrMvpcIQmZsUFXzMF3SqV/x7cWDxfdXmNBaNj1lio1MV';
      s.crossOrigin='anonymous';
      s.onload=()=>window.supabase?.createClient ? resolve(window.supabase) : reject(Error('SDK missing'));
      s.onerror=reject;
      document.head.append(s);
    });
  }
  function configValid(config) {
    return /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(config?.url || '') &&
      /^sb_publishable_[A-Za-z0-9_-]+$/.test(config?.publishableKey || '');
  }
  async function loadStudyCatalog(config, archiveReady) {
    if(!configValid(config))return false;
    const abort=new AbortController();
    const timer=setTimeout(()=>abort.abort(),7000);
    try {
      const p=new URLSearchParams({track:'eq.'+study.slug,select:'id,domain,prompt,choices,correct,explanation,exam_style_reviewed,option_reasons,review_source',order:'id.asc',limit:'999'});
      const resp=await fetch(config.url+'/rest/v1/study_cert_questions?'+p,{headers:{apikey:config.publishableKey},signal:abort.signal});
      if(!resp.ok)return false;
      const rows=await resp.json();
      if(!Array.isArray(rows)||!rows.length||rows.some(q=>!new RegExp('^'+study.slug+'-v1-[0-9]{3}$').test(q?.id)||
          !study.domainIds.includes(q.domain)||![q.prompt,q.explanation].every(t=>typeof t==='string'&&t.trim())||
          !Array.isArray(q.choices)||!Array.isArray(q.correct)||![1,2].includes(q.correct.length)||
          q.choices.length!==q.correct.length+3||!q.choices.every(t=>typeof t==='string'&&t.trim())||
          !q.correct.every((n,k)=>Number.isInteger(n)&&n>=0&&n<q.choices.length&&(k===0||n>q.correct[k-1]))))return false;
      const normalized=rows.map(q=>({...q,topic:study.domainTitle(q.domain)}));
      const ids=new Map(normalized.map(q=>[q.id,q]));
      if(ids.size!==rows.length||rows.length<fallbackBank.length)return false;
      const retiredSamples=fallbackBank.filter(q=>!ids.has(q.id));
      if(retiredSamples.length){
        await archiveReady;
        // Bundled offline examples can be retired from the online edition,
        // but their original keys must still be available for older attempts.
        if(!retiredSamples.every(q=>{
          const old=archive.get(q.id);
          return old?.prompt===q.prompt&&JSON.stringify(old.choices)===JSON.stringify(q.choices)&&
            JSON.stringify(old.correct)===JSON.stringify(q.correct);
        }))return false;
      }
      bank=normalized;byId=ids;return true;
    }catch{return false;}finally{clearTimeout(timer);}
  }
  async function loadCatalog(config, archiveReady) {
    if(study)return loadStudyCatalog(config, archiveReady);
    if (!configValid(config)) return false;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 14000);
    try {
      const rows = [];
      const perPage = 600;
      let cursor;
      while (true) {
        const query = new URLSearchParams({
          select: 'id,domain,topic,prompt,category,explanation,exam_style_reviewed,option_reasons,review_source,saa_catalog_options(position,label,is_correct)',
          is_published: 'eq.true',
          order: 'id.asc',
          limit: String(perPage)
        });
        if (cursor) query.set('id', 'gt.' + cursor);
        const response = await fetch(config.url + '/rest/v1/saa_catalog_questions?' + query, {
          headers: {apikey: config.publishableKey}, signal: controller.signal
        });
        if (!response.ok) return false;
        const page = await response.json();
        if (!Array.isArray(page) || page.length > perPage || rows.length + page.length > 999) return false;
        for (const row of page) {
          if (!/^saa-v1-[0-9]{3}$/.test(row?.id) || (cursor && row.id <= cursor)) return false;
          cursor = row.id;
          rows.push(row);
        }
        if (page.length < perPage) break;
      }
      if (rows.length <= fallbackBank.length) return false;
      const remote = rows.map(row => {
        const {id, domain, topic, prompt, category, explanation, exam_style_reviewed, option_reasons, review_source} = row;
        const options = [...row.saa_catalog_options].sort((a, b) => a.position - b.position);
        const correct = options.filter(option => option.is_correct === true).map(option => option.position);
        if (!Number.isInteger(domain) || domain < 1 || domain > 4 || !['warmup','review','scenario'].includes(category) ||
            ![topic,prompt,explanation].every(value => typeof value === 'string' && value.trim()) ||
            options.length < 2 || options.length > 5 ||
            !options.every((option, i) => option.position === i && typeof option.label === 'string' && option.label.trim()) ||
            !correct.length || correct.length === options.length) throw Error('Invalid catalog');
        return {id,domain,topic,prompt,category,explanation,exam_style_reviewed,option_reasons,review_source,choices:options.map(option => option.label),correct};
      });
      const nextById = new Map(remote.map(q => [q.id, q]));
      const hasNewWarmups=fallbackBank.every(q=>nextById.has(q.id));
      const hasPriorWarmups=fallbackBank.every((_,i)=>nextById.has('saa-v1-'+String(i+1).padStart(3,'0')));
      if (nextById.size !== remote.length || (!hasNewWarmups && !hasPriorWarmups)) return false;
      bank = remote;
      byId = nextById;
      return true;
    } catch {
      return false;
    } finally {
      clearTimeout(timer);
    }
  }
  async function init(){
    state.data=read(null); describeAccount();
    const config=window.SAA_SUPABASE;
    // Download the SDK beside the study assets. Client creation and auth
    // still wait for the catalog, archive and editorial readiness barrier.
    const sdkReady=configValid(config)?loadSDK().catch(()=>null):null;
    const archiveReady=loadArchive();
    const [onlineCatalog]=await Promise.all([loadCatalog(config,archiveReady),archiveReady,
      window.StudySaaPlain?.loadCourse?.(study?.slug??'saa')]);
    onlinePracticeBank = onlineCatalog;
    saaCatalogOnline = !study && onlineCatalog;
    useSourceGuide = saaCatalogOnline && bank.some(q=>sourceGuideIds.has(Number(q.id.slice(-3))));
    const categorySelect = el('catalog-type');
    if (sourceChapter) categorySelect.add(new Option('章节相关题：'+sourceChapter.title,sourceChapter.group));
    if(guideGroups.size) {
      const group=document.createElement('optgroup');
      group.label='按官方考纲任务练习';
      for(const [k,t] of guideGroups) if(t.ids.length) group.append(new Option(t.id+' '+t.title,k));
      categorySelect.append(group);
    }
    for (const option of categorySelect.options) {
      // When a guide task launched the page, retain that scope even if its questions are offline.
      const fromGuide = taskBackHref && option.value === originKey;
      option.disabled = !fromGuide && !bank.some(q => matchesGroup(q,option.value));
    }
    categorySelect.disabled = !onlineCatalog && !study && !sourceChapter && !taskBackHref;
    const catalogStatus=el('catalog-status');
    const offlineNotice=el('saa-offline-notice');
    if(!onlineCatalog && offlineNotice){
      offlineNotice.append(catalogStatus);
      offlineNotice.hidden=false;
    }
    catalogStatus.textContent = onlineCatalog ? ('已载入 '+bank.length+' 道原创题。 其中 '+bank.filter(q=>window.StudyQaExplanation?.validReasons(q)).length+' 道有逐项解析。') :
      (study?'暂用本站题库的备用题。':'暂用本地基础题。');
    el('qa-reviewed-note').hidden=!bank.some(q=>q.exam_style_reviewed===true);
    catalogReady=true;
    renderStats();
    if (!configValid(config)) {
      acceptUser(null);
      el('filter').disabled=false;
      el('auth-message').textContent='账号服务暂未配置。仍可在本机练习。';
      return;
    }
    try{
      const sdk=await sdkReady;
      if(!sdk)throw Error('SDK unavailable');
      const authLink = new URLSearchParams(location.hash.slice(1));
      state.client=sdk.createClient(config.url,config.publishableKey,{auth:{storageKey:'aws-saa-site-auth-v1'}});
      describeAccount();
      if (authMode==='signup') void checkSignupEnabled();
      if (authLink.has('error_code') || authLink.has('error')) {
        if (authLink.get('type') === 'signup' || authLink.get('error_code') === 'otp_expired') {
          location.replace(new URL('./account.html?mode=login&notice=expired', location.href));
          return;
        }
        accountPanel.hidden=false;
        accountPanel.open=true;
        el('auth-message').textContent='此验证链接无效或已过期。如果之前已完成验证，可以直接登录。';
        history.replaceState(null,'',location.pathname+location.search);
      }
      state.client.auth.onAuthStateChange((event,session)=>setTimeout(()=>{
        const verifiedSignup = session?.user && authLink.get('type')==='signup' && ['SIGNED_IN','INITIAL_SESSION'].includes(event);
        if (verifiedSignup && session.access_token && session.access_token === authLink.get('access_token')) {
          location.replace(new URL('./account.html?verified=1', location.href));
          return;
        }
        if(accountNotice)accountNotice.hidden=true;
        acceptUser(session?.user || null);
        el('filter').disabled=false;
        if (verifiedSignup) {
          accountPanel.hidden=false;
          accountPanel.open=true;
          el('auth-message').textContent='邮箱已验证。可以开始刷题了。';
        }
      },0));
    }catch{
      acceptUser(null);
      el('filter').disabled=false;
      el('auth-message').textContent='账号服务暂时无法加载。仍可在本机练习。';
      if(accountNotice)accountNotice.hidden=false;
    }
  }
  void init();
})();
