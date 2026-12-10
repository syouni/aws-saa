/* Account-only surface. Uses the same browser session and confirmed redirect as practice. */
(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const here = new URL(location.href);
  const config = window.SAA_SUPABASE;
  const storageKey = 'aws-saa-site-auth-v1';
  const mode = here.searchParams.get('mode') === 'register' ? 'register' : 'login';
  const callback = new URL('./practice.html', here);
  const home = new URL('./', here);
  const allowedReturn = new Set(['saa.html', 'track.html', 'practice.html', 'track-practice.html']);
  const returnTo = (() => {
    const raw = here.searchParams.get('return');
    if (!raw) return null;
    try {
      const url = new URL(raw, home);
      return url.origin === home.origin && !url.username && !url.password &&
        url.pathname.startsWith(home.pathname) &&
        allowedReturn.has(url.pathname.slice(home.pathname.length)) ? url : null;
    } catch { return null; }
  })();
  if (returnTo) {
    el('account-back').href = returnTo.href;
    el('account-back').textContent = /\/saa\.html$|\/track\.html$/.test(returnTo.pathname) ? '返回刚才的教程' : '返回刚才的练习';
  }
  const modeURL = value => {
    const url = new URL('./account.html', home);
    url.searchParams.set('mode', value);
    if (returnTo) url.searchParams.set('return', returnTo.pathname + returnTo.search + returnTo.hash);
    return url;
  };
  for (const value of ['login','register']) {
    el('mode-'+value).href = modeURL(value).href;
    if (mode === value) el('mode-'+value).setAttribute('aria-current', 'page');
  }

  let client, currentUser, busy = false, initializing = false, registered = false;
  let signupAllowed = null, sequence = 0;
  const configValid = /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(config?.url||'') &&
    /^(sb_publishable_[\w-]+|eyJ[\w.-]+)$/.test(config?.publishableKey||'');
  const notice = (message, error = false) => {
    el('account-status').textContent = message;
    el('account-status').dataset.error = String(error);
  };
  const show = user => {
    currentUser = user || null;
    const member = Boolean(currentUser);
    el('account-title').textContent = member ? '我的账号' : mode === 'register' ? '注册账号' : '登录';
    el('account-intro').textContent = member ? '管理登录与进度同步。' : '使用邮箱在不同设备上继续学习。';
    el('account-access').hidden = member;
    el('account-member').hidden = !member;
    el('account-email').textContent = member ? currentUser.email || '未显示' : '';
    el('account-login').hidden = member || mode !== 'login';
    el('account-register').hidden = member || mode !== 'register' || signupAllowed !== true || registered;
  };
  const unavailable = () => {
    el('account-login').hidden = true;
    el('account-register').hidden = true;
    el('account-member').hidden = true;
    el('account-access').hidden = true;
    el('account-retry').hidden = false;
    notice('暂时无法连接账号服务，可以重试。', true);
  };
  const loadSDK = () => {
    if (window.supabase?.createClient) return Promise.resolve(window.supabase);
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js';
      script.integrity = 'sha384-52qrr4g2otI6DO3GY9aVkrMvpcIQmZsUFXzMF3SqV/x7cWDxfdXmNBaNj1lio1MV';
      script.crossOrigin = 'anonymous';
      const timer = setTimeout(fail, 6000);
      function fail() { clearTimeout(timer); script.remove(); reject(Error('Account SDK unavailable')); }
      script.onerror = fail;
      script.onload = () => {
        if (!window.supabase?.createClient) return fail();
        clearTimeout(timer);
        resolve(window.supabase);
      };
      document.head.append(script);
    });
  };
  const checkSignup = async (version) => {
    if (currentUser || mode !== 'register' || registered) return;
    notice('正在确认注册是否开放…');
    try {
      const response = await fetch(config.url + '/auth/v1/settings', {
        headers: {apikey: config.publishableKey}, signal: AbortSignal.timeout(5000),
      });
      if (!response.ok) throw Error('Registration unavailable');
      const data = await response.json();
      if (version !== sequence || currentUser) return;
      if (typeof data.disable_signup !== 'boolean') throw Error('Missing registration setting');
      signupAllowed = !data.disable_signup && data.external?.email === true && data.mailer_autoconfirm === false;
      show(null);
      notice(signupAllowed ? '' : '暂未开放注册。已有账号可以直接登录。');
    } catch {
      if (version !== sequence || currentUser) return;
      signupAllowed = null;
      show(null);
      el('account-retry').hidden = false;
      notice('暂时查不到注册状态，可以重试或直接登录。', true);
    }
  };
  const start = async () => {
    if (initializing) return;
    initializing = true;
    const version = ++sequence;
    el('account-retry').hidden = true;
    notice('正在确认登录状态…');
    try {
      if (!configValid) throw Error('Account config unavailable');
      if (!client) {
        const sdk = await loadSDK();
        client = sdk.createClient(config.url, config.publishableKey, {
          auth: {storageKey, detectSessionInUrl: false},
        });
        client.auth.onAuthStateChange((event, session) => {
          if (event === 'INITIAL_SESSION' || initializing || busy) return;
          if (event === 'SIGNED_OUT' || session?.user) {
            const latest = ++sequence;
            show(session?.user);
            notice('');
            if (!currentUser) void checkSignup(latest);
          }
        });
      }
      const {data, error} = await client.auth.getSession();
      if (version !== sequence) return;
      if (error) throw error;
      show(data?.session?.user);
      if (currentUser) notice(here.searchParams.get('verified') === '1' ? '邮箱已验证。' : '');
      else if (mode === 'register') await checkSignup(version);
      else notice(here.searchParams.get('notice') === 'expired' ? '验证链接已过期。如果已验证，可以直接登录。' : '');
    } catch {
      if (version === sequence) unavailable();
    } finally { initializing = false; }
  };
  function setBusy(button, value) {
    busy = button.disabled = value;
    el('account-main').setAttribute('aria-busy', String(value));
  }
  el('account-login').addEventListener('submit', async event => {
    event.preventDefault();
    if (!client || busy || currentUser) return;
    const button = event.currentTarget.querySelector('button');
    const password = el('login-password');
    setBusy(button, true);
    notice('正在登录…');
    try {
      const {data,error}=await client.auth.signInWithPassword({email:el('login-email').value.trim(), password:password.value});
      if (error || !data?.session?.user) throw error || Error('No session');
      password.value = '';
      show(data.session.user);
      notice('');
      el('account-title').focus();
    } catch(error) {
      notice(error?.code === 'email_not_confirmed' ? '请先打开验证邮件，再回来登录。' : '登录失败，请检查邮箱、密码或网络。', true);
    } finally { setBusy(button, false); }
  });
  el('account-register').addEventListener('submit', async event => {
    event.preventDefault();
    if (!client || busy || currentUser || signupAllowed !== true || registered) return;
    const password = el('register-password');
    if (new TextEncoder().encode(password.value).length > 72) {
      notice('密码太长，请缩短后重试。', true);
      password.focus();
      return;
    }
    const button = event.currentTarget.querySelector('button');
    setBusy(button, true);
    notice('正在提交注册…');
    try {
      const {data,error} = await client.auth.signUp({
        email: el('register-email').value.trim(), password: password.value,
        options: {emailRedirectTo: callback.href},
      });
      if (error) throw error;
      password.value = '';
      if (data?.session?.user) {
        await client.auth.signOut({scope:'local'});
        signupAllowed = false;
        show(null);
        notice('邮箱验证暂不可用，请稍后再注册。', true);
      } else {
        registered = true;
        show(null);
        notice('如果这个邮箱可以注册，请查看收件箱或垃圾邮件里的验证链接。已有账号可以直接登录。');
        el('mode-login').focus();
      }
    } catch(error) {
      if (error?.code === 'signup_disabled') {
        signupAllowed = false;
        show(null);
        notice('暂未开放注册。已有账号可以直接登录。', true);
      } else {
        notice(error?.code === 'weak_password' ? '请用更强的密码后重试。' :
          ['over_email_send_rate_limit','over_request_rate_limit'].includes(error?.code) ? '请求太频繁，请稍后重试。' :
          '没能提交注册，请检查邮箱或网络后重试。', true);
      }
    } finally { setBusy(button, false); }
  });
  el('account-logout').addEventListener('click', async event => {
    if (!client || busy || !currentUser) return;
    const button = event.currentTarget;
    setBusy(button, true);
    notice('正在退出…');
    try {
      const {error} = await client.auth.signOut({scope:'local'});
      if (error) throw error;
      show(null);
      notice('已退出登录。');
      el('account-title').focus();
      if (mode === 'register') void checkSignup(++sequence);
    } catch { notice('没能退出登录，请检查网络后重试。', true); }
    finally { setBusy(button, false); }
  });
  el('account-retry').addEventListener('click', () => { void start(); });
  addEventListener('pageshow', event => { if (event.persisted && !busy) void start(); });
  void start();
})();
