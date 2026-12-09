'use strict';
(function () {
  const study = window.STUDY_TRACK || null;
  const table = study ? 'study_cert_attempts' : 'saa_attempts';
  const fallbackBank = study ? study.questions.map(q=>({...q,topic:study.domainTitle(q.domain)})) : (window.BANK || []).map((entry, i) => ({
    // Stable IDs: append new questions; do not reorder existing entries.
    id: 'saa-v1-' + String(i + 1).padStart(3, '0'), topic: entry[1], category: 'warmup',
    prompt: entry[2], choices: entry[3], correct: entry[4], explanation: entry[5]
  }));
  let bank = fallbackBank;
  let saaCatalogOnline = false;
  const archivedSaaIds = new Set(['saa-v1-053','saa-v1-054','saa-v1-055']);
  let byId = new Map(bank.map(q => [q.id, q]));
  const el = id => document.getElementById(id);
  const prefix = study ? 'study-lab:'+study.slug+':v1:' : 'saa-practice-v1:';
  const state = { client: null, user: null, data: [], current: null, shown: [], busy: false, epoch: 0, reviewingOutsideRange: false };
  let sdkLoad, rerun = false;
  let authMode = new URLSearchParams(location.search).get('account') === 'register' ? 'signup' : 'login';
  let authPending = false, signupEnabled;
  const accountPanel = el('account-panel');
  if (authMode === 'signup' || location.hash === '#account-panel') accountPanel.open = true;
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
  function renderStats() {
    const current = latest();
    const correct = [...current].filter(([id,a]) => isCorrect(byId.get(id), a.selected)).length;
    const archived = !study && saaCatalogOnline
      ? new Set(state.data.map(a => a.question_id).filter(id => archivedSaaIds.has(id) && !byId.has(id))).size
      : 0;
    el('stats').textContent = `已做 ${current.size} / ${bank.length} · 最近答对 ${correct} · 错题 ${current.size - correct}`
      + (archived ? ` · 已下架题目的作答已保留（${archived} 道）` : '');
  }
  function addedScenario(q) {
    return q.category === 'scenario' && q.id >= 'saa-v1-052' && q.id <= 'saa-v1-083';
  }
  function expansionScenario(q) {
    return q.category === 'scenario' && q.id >= 'saa-v1-084' && q.id <= 'saa-v1-503';
  }
  function matchesGroup(q, group) {
    if (group === 'all') return true;
    if (study) return q.domain === group;
    if (group === 'new') return addedScenario(q);
    if (group === 'expansion') return expansionScenario(q);
    if (/^exp-[1-4]$/.test(group)) return expansionScenario(q) && q.domain === Number(group.slice(-1));
    return q.category === group;
  }
  function filteredRange() {
    const f = el('filter').value, category = el('catalog-type').value, l = latest();
    return bank.filter(q => matchesGroup(q, category) &&
      (f === 'all' || (f === 'unanswered' ? !l.has(q.id) : l.has(q.id) && !isCorrect(q, l.get(q.id).selected))));
  }
  function resetRange() {
    const current=state.current;
    state.shown=filteredRange();
    state.reviewingOutsideRange=false;
    renderQuestion(Math.max(0,state.shown.indexOf(current)),false);
  }
  function updateRangeControls(index) {
    const q=state.current;
    el('previous').disabled=!q || index<=0;
    el('next').disabled=!q || index>=state.shown.length-1;
    el('counter').textContent=!q ? '' : state.reviewingOutsideRange
      ? `当前题已移出筛选 · 符合条件的题还剩 ${state.shown.length-1} 道`
      : `${index+1} / ${state.shown.length} · ${q.topic}`;
  }
  function refreshRangeForReview() {
    const current=state.current;
    if(!current) {resetRange();return;}
    const range=filteredRange();
    let i=range.indexOf(current);
    state.reviewingOutsideRange=i<0;
    if(state.reviewingOutsideRange) {
      // Keep the explanation and selections visible until the learner moves on.
      const remaining=new Set(range);
      const next=bank.slice(bank.indexOf(current)+1).find(q=>remaining.has(q));
      i=next ? range.indexOf(next) : range.length;
      range.splice(i,0,current);
    }
    state.shown=range;
    updateRangeControls(i);
  }
  function moveQuestion(delta) {
    const current=state.current;
    const target=state.shown[state.shown.indexOf(current)+delta];
    if(!current || !target) return;
    if(state.reviewingOutsideRange) {
      state.shown=state.shown.filter(q=>q!==current);
      state.reviewingOutsideRange=false;
    }
    renderQuestion(state.shown.indexOf(target),true);
  }
  function renderQuestion(index, focus) {
    state.current = state.shown[index] || null;
    const q = state.current;
    el('choices').querySelectorAll('label').forEach(n => n.remove());
    el('feedback').hidden = true;
    el('quiz-form').hidden = !q;
    updateRangeControls(index);
    el('question-title').textContent = q?.prompt || '这个范围暂时没有题目。';
    el('choice-legend').textContent = q ? (q.correct.length > 1 ? '多选题（选 ' + q.correct.length + ' 项）' : '单选题') : '';
    el('check').disabled = false;
    q?.choices.forEach((answer,i) => {
      const label = document.createElement('label'); label.className = 'answer';
      const input = document.createElement('input');
      input.type = q.correct.length > 1 ? 'checkbox' : 'radio';
      input.name = 'choice'; input.value = i;
      if(input.type === 'radio') input.required = true;
      label.append(input, document.createTextNode(answer));
      el('choices').append(label);
    });
    if (focus) el('question-title').focus();
  }
  function describeAccount() {
    const user=state.user;
    const ready=!!state.client && !user;
    const registering = authMode === 'signup';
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
    if((user?.id || null) === (state.user?.id || null)) return;
    state.epoch++;
    state.user=user; state.data=read(user);
    describeAccount();
    renderStats(); resetRange();
    if(user) sync();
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
      refreshRangeForReview();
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
    const q=state.current;
    if(!q || el('check').disabled) return;
    const selected=[...new FormData(event.target).getAll('choice')].map(Number);
    const result=el('feedback'); result.hidden=false;
    if(selected.length !== q.correct.length){result.textContent='请按题目要求选择 ' + q.correct.length + ' 项。';return;}
    const answers=q.correct.map(i=>q.choices[i]).join('；');
    result.textContent=(isCorrect(q,selected)?'答对了。':'答错了。')+' 正确答案：'+answers+'。'+q.explanation;
    el('check').disabled=true;
    state.data.push({attempt_id:crypto.randomUUID(),question_id:q.id,selected,answered_at:new Date().toISOString(),pending:!!state.user});
    const saved = persist();
    renderStats();
    refreshRangeForReview();
    if(state.user) sync();
    else if(saved) el('sync-status').textContent='已保存在当前浏览器。';
  });
  el('catalog-type').addEventListener('change', resetRange);
  el('filter').addEventListener('change',resetRange);
  el('previous').addEventListener('click',()=>moveQuestion(-1));
  el('next').addEventListener('click',()=>moveQuestion(1));
  el('sync-now').addEventListener('click',sync);
  window.addEventListener('online',sync);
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
  async function loadStudyCatalog(config) {
    if(!configValid(config))return false;
    const abort=new AbortController();
    const timer=setTimeout(()=>abort.abort(),7000);
    try {
      const p=new URLSearchParams({track:'eq.'+study.slug,select:'id,domain,prompt,choices,correct,explanation',order:'id.asc',limit:'999'});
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
      if(ids.size!==rows.length||!fallbackBank.every(q=>ids.has(q.id)))return false;
      bank=normalized;byId=ids;return true;
    }catch{return false;}finally{clearTimeout(timer);}
  }
  async function loadCatalog(config) {
    if(study)return loadStudyCatalog(config);
    if (!configValid(config)) return false;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 14000);
    try {
      const rows = [];
      const perPage = 600;
      let cursor;
      while (true) {
        const query = new URLSearchParams({
          select: 'id,domain,topic,prompt,category,explanation,saa_catalog_options(position,label,is_correct)',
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
        const {id, domain, topic, prompt, category, explanation} = row;
        const options = [...row.saa_catalog_options].sort((a, b) => a.position - b.position);
        const correct = options.filter(option => option.is_correct === true).map(option => option.position);
        if (!Number.isInteger(domain) || domain < 1 || domain > 4 || !['warmup','review','scenario'].includes(category) ||
            ![topic,prompt,explanation].every(value => typeof value === 'string' && value.trim()) ||
            options.length < 2 || options.length > 5 ||
            !options.every((option, i) => option.position === i && typeof option.label === 'string' && option.label.trim()) ||
            !correct.length || correct.length === options.length) throw Error('Invalid catalog');
        return {id,domain,topic,prompt,category,explanation,choices:options.map(option => option.label),correct};
      });
      const nextById = new Map(remote.map(q => [q.id, q]));
      if (nextById.size !== remote.length || !fallbackBank.every(q => nextById.has(q.id))) return false;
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
    const onlineCatalog = await loadCatalog(config);
    saaCatalogOnline = !study && onlineCatalog;
    const categorySelect = el('catalog-type');
    const available = new Set();
    for (const option of categorySelect.options) {
      if (bank.some(q => matchesGroup(q, option.value))) available.add(option.value);
      option.disabled = !available.has(option.value);
    }
    const requestedGroup = new URLSearchParams(window.location.search).get('set');
    if (available.has(requestedGroup)) categorySelect.value = requestedGroup;
    categorySelect.disabled = !onlineCatalog && !study;
    el('filter').disabled = false;
    el('catalog-status').textContent = onlineCatalog ? `已载入 ${bank.length} 道原创题。` :
      (study?'数据库题库暂时连不上，正在使用这条路线的本站题库。':'完整题库暂时连不上，先练本地基础题。刷新页面可重试。');
    renderStats(); resetRange();
    if (!configValid(config)) {
      el('auth-message').textContent='账号服务暂未配置。仍可在本机练习。';
      return;
    }
    try{
      const sdk=await loadSDK();
      const authLink = new URLSearchParams(location.hash.slice(1));
      state.client=sdk.createClient(config.url,config.publishableKey,{auth:{storageKey:'aws-saa-site-auth-v1'}});
      describeAccount();
      if (authMode==='signup') void checkSignupEnabled();
      if (authLink.has('error_code') || authLink.has('error')) {
        accountPanel.open=true;
        el('auth-message').textContent='此验证链接无效或已过期。如果之前已完成验证，可以直接登录。';
        history.replaceState(null,'',location.pathname+location.search);
      }
      state.client.auth.onAuthStateChange((event,session)=>setTimeout(()=>{
        acceptUser(session?.user || null);
        if (session?.user && authLink.get('type')==='signup' && ['SIGNED_IN','INITIAL_SESSION'].includes(event)) {
          accountPanel.open=true;
          el('auth-message').textContent='邮箱已验证。可以开始刷题了。';
        }
      },0));
    }catch{el('auth-message').textContent='账号服务暂时无法加载。仍可在本机练习。';}
  }
  void init();
})();
