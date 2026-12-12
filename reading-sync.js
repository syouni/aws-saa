/* Study Lab reading progress. Guest marks never enter the account outbox. */
(function () {
  'use strict';
  const sessionKey = 'aws-saa-site-auth-v1';
  const table = 'study_reading_progress';
  let sdkLoad;
  function sdk() {
    if (window.supabase?.createClient) return Promise.resolve(window.supabase);
    return sdkLoad ??= new Promise((resolve,reject) => {
      const script = document.createElement('script');
      script.src = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js';
      script.integrity = 'sha384-52qrr4g2otI6DO3GY9aVkrMvpcIQmZsUFXzMF3SqV/x7cWDxfdXmNBaNj1lio1MV';
      script.crossOrigin = 'anonymous';
      const timer = setTimeout(() => fail(), 5000);
      function fail() { clearTimeout(timer); script.remove(); reject(Error('Account script unavailable')); }
      script.onerror = fail;
      script.onload = () => {
        if (!window.supabase?.createClient) return fail();
        clearTimeout(timer); resolve(window.supabase);
      };
      document.head.append(script);
    }).catch(error => { sdkLoad = undefined; throw error; });
  }
  const readJSON = key => { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } };
  const writeJSON = (key,value) => {
    try { localStorage.setItem(key,JSON.stringify(value)); return true; } catch { return false; }
  };
  const putRows = (client,rows,signal,ignoreDuplicates) => client.from(table)
    .upsert(rows,{onConflict:'user_id,track,chapter_id',ignoreDuplicates}).abortSignal(signal);
  const getRows = (client,user,track,signal) => client.from(table).select('chapter_id,is_read')
    .eq('user_id',user).eq('track',track).abortSignal(signal);

  function start({track,chapterIds,mount,loginHref,onChange}) {
    if (!['saa','dva','sap','dop'].includes(track) || !mount) return null;
    const ids = new Set(chapterIds);
    const guestKey = 'study-lab:read:v1:' + track;
    const guestFromStorage = () => {
      const data = readJSON(guestKey);
      return Array.isArray(data) ? data.filter(id=>ids.has(id)) : [];
    };
    const guest = new Set(guestFromStorage());
    const accounts = new Map(); // Separate in-memory state even if browser storage fails.
    let client, active, checking = true, failedSdk = false, seq = 0, bootTimer, connecting;
    const status = document.createElement('span');
    status.setAttribute('role','status');
    const login = document.createElement('a');
    login.href = loginHref;
    login.textContent = '登录后跨设备同步';
    const accountPage = new URL('./account.html', location.href);
    const target = new URL(login.href);
    if (target.origin === accountPage.origin && target.pathname === accountPage.pathname && target.searchParams.has('return')) {
      // The outline can change the fragment without remounting this login control.
      const updateReturn = () => {
        const readingPlace = document.querySelector('.reader-outline a[aria-current="location"]');
        const hash = readingPlace?.getAttribute('href') || location.hash;
        target.searchParams.set('return', location.pathname + location.search + hash);
        login.href = target.href;
      };
      updateReturn();
      addEventListener('hashchange', updateReturn);
      addEventListener('study:reading-place', updateReturn);
      addEventListener('pageshow', updateReturn);
      login.addEventListener('click', updateReturn);
    }
    const retry = document.createElement('button');
    retry.type = 'button'; retry.textContent = '重试同步';
    const transfer = document.createElement('button');
    transfer.type = 'button'; transfer.textContent = '同步本机已读到此账号';
    transfer.title = '仅补充云端没有记录的章节，不覆盖已读或取消已读。';
    mount.replaceChildren(status,login,retry,transfer);
    mount.hidden = false;
    function marks() {
      if (!active) return [...ids].filter(id=>guest.has(id));
      return [...ids].filter(id => {
        const change = active.pending.get(id);
        return change && !change.imported ? change.marked : active.saved.has(id);
      });
    }
    const transferable = state => [...guest].filter(id=>!state.known.has(id) && !state.pending.has(id));
    function render() {
      const state = active;
      const volatile = state && [...state.pending.values()].some(x=>!x.stored);
      const pending = !!state?.pending.size;
      const needsRetry = state?.failed || (failedSdk && !state);
      status.textContent = checking ? '正在检查登录状态…' : !state ?
        (failedSdk ? '账号服务暂不可用 · 仅当前浏览器' : '未登录 · 仅当前浏览器') :
        pending ? (volatile ? '尚未同步 · 请勿关闭此页' : state.failed ? '已保存在本机 · 待同步' : '已登录 · 正在同步…') :
        state.failed ? '已登录 · 暂时无法核对云端进度' :
        state.running || !state.ready ? '已登录 · 正在读取进度…' : '已登录 · 云端已同步';
      login.hidden = checking || !!state;
      retry.hidden = !needsRetry;
      transfer.hidden = !state?.ready || state.failed || !!state.pending.size || !transferable(state).length;
      onChange(marks(),!checking);
    }
    function settle(identity) {
      clearTimeout(bootTimer);
      checking = false; failedSdk = false;
      const user = typeof identity === 'string' ? identity : null;
      if ((active?.user || null) === user) { render(); return; }
      active?.controller?.abort();
      active = null;
      if (user) {
        if (!accounts.has(user)) {
          const key = 'study-lab:read:account:v1:' + user + ':' + track;
          const saved = readJSON(key + ':saved');
          accounts.set(user,{user,key,saved:new Set(Array.isArray(saved)?saved.filter(id=>ids.has(id)):[]),
            known:new Set(),pending:new Map(),ready:false,running:false,failed:false});
        }
        active = accounts.get(user);
        for (const id of ids) {
          const queued = readJSON(active.key+':pending:'+id);
          if (typeof queued?.marked === 'boolean' && typeof queued.token === 'string' && (!queued.imported || queued.marked))
            active.pending.set(id,{...queued,stored:true});
        }
      }
      render();
      if (active) void sync();
    }
    async function connect() {
      if (connecting || client) return;
      const config = window.SAA_SUPABASE;
      if (!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(config?.url||'') ||
          !/^sb_publishable_[A-Za-z0-9_-]+$/.test(config?.publishableKey||'')) return settle(null);
      connecting = true;
      try {
        const api = await sdk();
        client = api.createClient(config.url,config.publishableKey,{auth:{storageKey:sessionKey,detectSessionInUrl:false}});
        bootTimer = setTimeout(() => { if (checking) { checking=false; failedSdk=true; render(); } },5000);
        // No requests within the Supabase auth callback's held lock.
        client.auth.onAuthStateChange((_event,session) => setTimeout(()=>settle(session?.user?.id),0));
      } catch {
        checking=false; failedSdk=true; render();
      } finally { connecting = false; }
    }
    function feedback(marked,style) { window.studyLabReadingFeedback?.(marked,style); }
    async function sync() {
      const state = active;
      if (!client || !state || state.running) return;
      state.running = true; state.failed = false;
      const controller = new AbortController();
      state.controller = controller;
      const current = () => state === active && state.controller === controller && !controller.signal.aborted;
      render();
      async function call(build) {
        const request = new AbortController();
        const stop = () => request.abort();
        controller.signal.addEventListener('abort',stop,{once:true});
        const timer = setTimeout(stop,6500);
        try { if (controller.signal.aborted) stop(); return await build(request.signal); }
        finally { clearTimeout(timer); controller.signal.removeEventListener('abort',stop); }
      }
      try {
        while (current()) {
          while (current() && state.pending.size) {
            const all = [...state.pending];
            const importing = all.every(([,item])=>item.imported===true);
            const batch = all.filter(([,item])=>(item.imported===true)===importing);
            const rows = batch.map(([chapter_id,item])=>({user_id:state.user,track,chapter_id,is_read:item.marked}));
            const {error} = await call(signal=>putRows(client,rows,signal,importing));
            if (!current()) return;
            if (error) throw error;
            for (const [id,item] of batch) {
              state.known.add(id);
              if (!importing) {
                if (item.marked) state.saved.add(id); else state.saved.delete(id);
              }
              if (state.pending.get(id)?.token !== item.token) continue;
              state.pending.delete(id);
              const key=state.key+':pending:'+id;
              try { if (readJSON(key)?.token === item.token) localStorage.removeItem(key); } catch {}
              if (item.notify && item.sequence === seq) feedback(item.marked,'cloud');
            }
            writeJSON(state.key+':saved',[...state.saved]);
            render();
          }
          if (!current()) return;
          const {data,error} = await call(signal=>getRows(client,state.user,track,signal));
          if (!current()) return;
          if (error || !Array.isArray(data)) throw error || Error('Bad progress data');
          state.known = new Set(data.filter(row=>ids.has(row.chapter_id)).map(row=>row.chapter_id));
          state.saved = new Set(data.filter(row=>row.is_read===true && ids.has(row.chapter_id)).map(row=>row.chapter_id));
          writeJSON(state.key+':saved',[...state.saved]);
          state.ready=true;
          render(); // Pending operations are overlaid on these rows, never overwritten by a read.
          if (!state.pending.size) break;
        }
      } catch {
        if (!current()) return;
        state.failed = true;
        for (const item of state.pending.values())
          if (item.notify && item.sequence === seq) feedback(item.marked,item.stored?'queued':'volatile');
      } finally {
        state.running = false;
        if (current()) {
          state.controller=null; render();
          if (state.retryAfter) {state.retryAfter=false;void sync();}
        }
        else if (active === state) void sync();
      }
    }
    function toggle(id) {
      if (checking || !ids.has(id)) return;
      const marked = !marks().includes(id);
      const sequence = ++seq;
      if (!active) {
        if (marked) guest.add(id); else guest.delete(id);
        const saved = writeJSON(guestKey,[...guest]);
        render(); feedback(marked,saved?'guest':'unsaved'); return;
      }
      const item = enqueue(active,id,marked,false,sequence);
      render(); feedback(marked,item.stored?'queued':'volatile');
      void sync();
    }
    function enqueue(state,id,marked,imported,sequence) {
      const token = globalThis.crypto?.randomUUID?.() || Date.now()+'-'+Math.random();
      const item = {marked,imported,token,notify:!imported,sequence};
      item.stored = writeJSON(state.key+':pending:'+id,{marked,imported,token});
      state.pending.set(id,item);
      return item;
    }
    transfer.addEventListener('click',()=>{
      if (!active?.ready || active.failed || active.pending.size) return;
      for (const id of transferable(active)) enqueue(active,id,true,true,0);
      render(); void sync();
    });
    function resume() {
      if (active) {
        if (active.running) active.retryAfter=true;
        else void sync();
      } else if (failedSdk && !client) void connect();
      else if (failedSdk) void client.auth.getSession().then(({data,error})=>{
        if (!error && failedSdk) settle(data.session?.user?.id);
      }).catch(()=>{});
    }
    retry.addEventListener('click',resume);
    window.addEventListener('online',resume);
    window.addEventListener('pageshow',event=>{ if(event.persisted) resume(); });
    document.addEventListener('visibilitychange',()=>{ if(document.visibilityState==='visible') resume(); });
    window.addEventListener('storage',event=>{
      if (event.key === guestKey) { guest.clear(); for (const id of guestFromStorage()) guest.add(id); if (!active) render(); }
      if (event.key === sessionKey) setTimeout(resume,0);
    });
    render();
    void connect();
    return {toggle};
  }
  window.studyReadingProgress = {start};
})();
