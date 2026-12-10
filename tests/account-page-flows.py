"""Exercise the standalone account surface using the pinned SDK and local synthetic responses."""
import importlib.util
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("home", Path(__file__).with_name("home-account-nav.py"))
home = importlib.util.module_from_spec(spec)
spec.loader.exec_module(home)
base = home.base
origin = base.ORIGIN + '/aws-saa/'


def routes(ctx, *, settings_status=200, allow_signup=True):
    session = home.session(int(time.time())+3600)
    calls, unknown = [], []
    def intercept(rt):
        request = rt.request
        u = urlsplit(request.url)
        if request.url.startswith(origin) and request.method == "GET":
            name = u.path.removeprefix('/aws-saa/') or 'index.html'
            p = (base.ROOT / name).resolve()
            if p.is_relative_to(base.ROOT) and p.is_file():
                return rt.fulfill(path=p, content_type=base.mimetypes.guess_type(p)[0] or 'application/octet-stream')
        if u.hostname == 'cdn.jsdelivr.net' and '@supabase/supabase-js@2.120.0' in u.path:
            return rt.fulfill(path=home.sdk, content_type='text/javascript', headers={'Access-Control-Allow-Origin':'*'})
        if u.hostname and u.hostname.endswith('.supabase.co'):
            headers = {'Access-Control-Allow-Origin':base.ORIGIN,'Access-Control-Allow-Headers':'*',
                       'Access-Control-Allow-Methods':'GET,OPTIONS,POST'}
            if request.method == 'OPTIONS':
                return rt.fulfill(status=204, headers=headers)
            calls.append((request.method,u.path,u.query))
            def body(payload,status=200):
                return rt.fulfill(status=status,headers=headers,json=payload)
            if u.path in base.CATALOG_PATHS:
                return body({'error':'offline fixture'},503)
            if u.path == '/auth/v1/settings':
                return body({'disable_signup':not allow_signup,'external':{'email':True},'mailer_autoconfirm':False},settings_status)
            if u.path == '/auth/v1/token' and request.method == 'POST':
                if request.post_data_json['password']=='invalid':
                    return body({'error_code':'invalid_credentials','msg':'Invalid login credentials'},400)
                return body(session)
            if u.path == '/auth/v1/signup' and request.method == 'POST':
                return body(session['user'])
            if u.path == '/auth/v1/user':
                return body(session['user'])
            if u.path == '/auth/v1/logout' and request.method == 'POST':
                return rt.fulfill(status=204,headers=headers)
            if u.path.startswith('/rest/v1/') and request.method == 'GET':
                return body([])
        unknown.append((request.method,u.hostname,u.path))
        return rt.abort()
    ctx.route('**/*',intercept)
    return session,calls,unknown


def unaffiliated(page):
    assert page.locator('#round-start,[data-exam-nav],#round-history,#account-panel').count()==0
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    expect(page.get_by_role('main')).to_have_count(1)


def exercise(browser,width,scheme):
    with browser.new_context(viewport={'width':width,'height':830},color_scheme=scheme) as ctx:
        session,calls,unknown=routes(ctx)
        page=ctx.new_page()
        errors=[]
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(origin)
        page.get_by_role('link',name='登录',exact=True).click()
        expect(page).to_have_url(re.compile(r'/aws-saa/account\.html\?mode=login$'))
        unaffiliated(page)
        want=origin+'track-practice.html?course=dva&set=daily'
        page.goto(origin+'account.html?mode=login&'+urlencode({'return':want}))
        expect(page.get_by_role('link',name='返回刚才的练习')).to_have_attribute('href',want)
        page.locator('input[type=email]:visible').fill('fixture@example.invalid')
        page.locator('input[type=password]:visible').fill('invalid')
        page.get_by_role('button',name='登录').click()
        expect(page.locator('#account-status')).to_contain_text('登录失败')
        page.locator('input[type=password]:visible').fill('a-fixture-password')
        page.get_by_role('button',name='登录').click()
        expect(page.get_by_role('heading',name='我的账号')).to_be_focused()
        expect(page.locator('#account-email')).to_have_text('fixture@example.invalid')
        expect(page.locator('input[type=password]:visible')).to_have_count(0)
        unaffiliated(page)
        page.reload()
        expect(page.get_by_role('button',name='退出登录')).to_be_visible()
        page.goto(origin+'account.html?'+urlencode({'return':'https://third-party.invalid/collect'}))
        expect(page.get_by_role('link',name='返回学习实验室',exact=True)).to_have_attribute('href','./')
        page.get_by_role('button',name='退出登录').click()
        expect(page.locator('#account-status')).to_have_text('已退出登录。')
        expect(page.get_by_role('heading',name='登录')).to_be_focused()
        expect(page.locator('#account-email')).to_have_text('')
        assert any(path=='/auth/v1/logout' and parse_qs(query).get('scope')==['local'] for _,path,query in calls)
        page.get_by_role('link',name='注册',exact=True).click()
        expect(page.get_by_role('heading',name='注册账号')).to_be_visible()
        page.locator('input[type=email]:visible').fill('fixture@example.invalid')
        page.locator('input[type=password]:visible').fill('a-fixture-password')
        page.get_by_role('button',name='发送验证邮件').click()
        expect(page.locator('#account-status')).to_contain_text('验证链接')
        expect(page.get_by_role('button',name='发送验证邮件')).to_have_count(0)
        assert any(path=='/auth/v1/signup' and parse_qs(query).get('redirect_to')==[origin+'practice.html'] for _,path,query in calls)
        page.goto(origin+'practice.html#'+urlencode({
            'access_token':session['access_token'],'refresh_token':session['refresh_token'],
            'expires_in':'3600','expires_at':session['expires_at'],'token_type':'bearer','type':'signup',
        }))
        expect(page).to_have_url(re.compile(r'/aws-saa/account\.html\?verified=1$'))
        expect(page.locator('#account-status')).to_have_text('邮箱已验证。')
        unaffiliated(page)
        page.goto(origin+'track-practice.html?course=dva')
        expect(page.locator('#round-start')).to_be_enabled()
        expect(page.locator('#account-panel')).to_be_hidden()
        page.get_by_role('link',name='管理账号').click()
        expect(page.get_by_role('link',name='返回刚才的练习')).to_have_attribute('href',origin+'track-practice.html?course=dva')
        assert not errors,errors
        assert not unknown,unknown
    with browser.new_context(viewport={'width':width,'height':830},color_scheme=scheme) as ctx:
        _,calls,unknown=routes(ctx,allow_signup=False)
        page=ctx.new_page()
        page.goto(origin+'account.html?mode=register')
        expect(page.locator('#account-status')).to_contain_text('暂未开放注册')
        expect(page.get_by_role('button',name='发送验证邮件')).to_have_count(0)
        page.goto(origin+'practice.html#error=access_denied&error_code=otp_expired')
        expect(page).to_have_url(re.compile(r'/account\.html\?mode=login&notice=expired$'))
        expect(page.locator('#account-status')).to_contain_text('验证链接已过期')
        page.goto(origin+'practice.html?account=login#account-panel')
        expect(page.locator('#account-panel')).to_be_visible()
        expect(page.locator('#account-panel')).to_have_attribute('open','')
        assert not unknown,unknown
    with browser.new_context(viewport={'width':width,'height':830},color_scheme=scheme) as ctx:
        _,_,unknown=routes(ctx,settings_status=503)
        page=ctx.new_page()
        page.goto(origin+'account.html?mode=register')
        expect(page.get_by_role('button',name='重试连接')).to_be_visible()
        expect(page.get_by_role('link',name='登录',exact=True)).to_be_visible()
        unaffiliated(page)
        assert not unknown,unknown
    print(f'{width}px {scheme}: isolated account, login error/success, logout, signup, actual callback, legacy URL, failed/closed registration, safe return',flush=True)


if __name__ == '__main__':
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for width,scheme in ((390,'dark'),(1280,'light')):
                exercise(browser,width,scheme)
