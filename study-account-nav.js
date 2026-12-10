/* Homepage navigation only: the session never authorizes access here. */
(() => {
  'use strict';
  const menu = document.querySelector('[data-account-nav]');
  if (!menu) return;
  const links = [...menu.querySelectorAll('[data-account-view]')];
  const key = 'aws-saa-site-auth-v1'; // Existing Supabase session across lessons and practice.
  const config = window.SAA_SUPABASE;
  let state = 'loading', revision = 0, client, clientLoad;

  const render = (next) => {
    state = next;
    menu.setAttribute('aria-busy', String(next === 'loading'));
    links.forEach(link => { link.hidden = link.dataset.accountView !== next; });
  };
  const hasSessionHint = () => {
    // Presence only avoids requesting the SDK for guests. It does not show "我的账号".
    try { return Boolean(localStorage.getItem(key)); } catch { return false; }
  };
  const loadSDK = () => {
    if (window.supabase?.createClient) return Promise.resolve(window.supabase);
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js';
      script.integrity = 'sha384-52qrr4g2otI6DO3GY9aVkrMvpcIQmZsUFXzMF3SqV/x7cWDxfdXmNBaNj1lio1MV';
      script.crossOrigin = 'anonymous';
      const timer = setTimeout(fail, 5000);
      function fail() { clearTimeout(timer); script.remove(); reject(Error('Account script unavailable')); }
      script.onerror = fail;
      script.onload = () => {
        if (!window.supabase?.createClient) return fail();
        clearTimeout(timer);
        resolve(window.supabase);
      };
      document.head.append(script);
    });
  };
  const getClient = () => client ? Promise.resolve(client) : (clientLoad ??= loadSDK().then(sdk => {
    client = sdk.createClient(config.url, config.publishableKey, {
      auth: { storageKey: key, detectSessionInUrl: false, autoRefreshToken: false },
    });
    client.auth.onAuthStateChange((event, session) => {
      // Use getSession for the initial state so an offline error isn't treated as signed out.
      if (event === 'INITIAL_SESSION') return;
      if (event === 'SIGNED_OUT' || (session?.user && hasSessionHint())) {
        revision++;
        render(event === 'SIGNED_OUT' ? 'guest' : 'member');
      }
    });
    return client;
  }).catch(error => {
    clientLoad = undefined;
    throw error;
  }));

  const sync = async () => {
    const check = ++revision;
    if (!hasSessionHint()) { render('guest'); return; }
    if (!config?.url || !config.publishableKey) { render('unknown'); return; }
    if (state !== 'member') render('loading');
    const showUnavailable = () => {
      if (check === revision) render(hasSessionHint() ? 'unknown' : 'guest');
    };
    const timer = setTimeout(showUnavailable, 4500);
    try {
      const { data, error } = await (await getClient()).auth.getSession();
      if (check !== revision) return;
      if (error) showUnavailable();
      else render(data?.session?.user && hasSessionHint() ? 'member' : 'guest');
    } catch {
      showUnavailable();
    } finally {
      clearTimeout(timer);
    }
  };
  addEventListener('storage', event => {
    if (event.key === key || event.key === null) void sync();
  });
  addEventListener('pageshow', event => { if (event.persisted) void sync(); });
  void sync();
})();
