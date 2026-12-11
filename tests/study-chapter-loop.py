"""Lesson → relevant practice → explanation → exact lesson.
Run with BROWSER_EXECUTABLE and STUDY_READER_FIXTURES. No live requests.
"""
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("shell", Path(__file__).with_name("study-site-ui.py"))
shell = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell)
base = shell.base
site = base.ORIGIN

def fixture(same_catalog=False):
    sample = json.loads(subprocess.check_output(
        ['node','-e','global.window={};require("./practice-bank.js");console.log(JSON.stringify(window.BANK))'],
        cwd=base.ROOT, encoding='utf-8'))
    remote = [{
        'id':q[6]['id'],'domain':q[0],'topic':q[1],'prompt':q[2],'category':'warmup','explanation':q[5],
        'saa_catalog_options':[{'position':i,'label':label,'is_correct': i in q[4]} for i,label in enumerate(q[3])],
    } for q in sample]
    extra=dict(remote[13])
    extra.update({'id':'saa-v1-556' if same_catalog else 'saa-v1-920','prompt':'合成题：网络考纲匹配用'})
    return sorted(remote+[extra],key=lambda q:q['id'])

def hook(ctx, blocked, remote=None):
    def intercept(route):
        u = urlsplit(route.request.url)
        if u.hostname == 'cdn.jsdelivr.net' and u.path in shell.cdn_assets:
            name, kind = shell.cdn_assets[u.path]
            return route.fulfill(path=shell.assets/name,content_type=kind)
        if remote and u.hostname and u.hostname.endswith('.supabase.co') and u.path=='/rest/v1/saa_catalog_questions':
            cors={'Access-Control-Allow-Origin':site,'Access-Control-Allow-Headers':'apikey,content-type,authorization','Access-Control-Allow-Methods':'GET, OPTIONS'}
            if route.request.method=='OPTIONS': return route.fulfill(status=204,headers=cors)
            if route.request.method=='GET': return route.fulfill(status=200,headers=cors,json=remote)
        return base.intercept(route, blocked)
    ctx.route('**/*',intercept)
    ctx.add_init_script(base.GUEST_SDK)

def solve(page,answers):
    prompt = page.locator('#question-title').text_content()
    for idx in answers[prompt]:
        page.locator('input[name="choice"]').nth(idx).check()
    page.locator('#next').click()
    expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
    return prompt

def learning_flow(browser,width,mode):
    blocked,errors=[],[]
    with browser.new_context(viewport={'width':width,'height':840},color_scheme=mode) as ctx:
        hook(ctx,blocked)
        page=ctx.new_page()
        page.on('pageerror',lambda error: errors.append(str(error)))
        cases=(('saa','network','chapter-network'),('dva','dva-lesson-1','development'),
               ('sap','hybrid','cloud'),('dop','sdlc','sdlc'))
        for slug,chapter,group in cases:
            anchor='#'+(chapter if slug=='saa' else 'section-'+chapter)
            url=site+('/saa.html' if slug=='saa' else '/track.html?course='+slug)+anchor
            page.goto(url)
            source=page.locator(anchor)
            expect(source.locator('a').filter(has_text=re.compile('练这'))).to_be_visible()
            source.locator('a').filter(has_text=re.compile('练这')).click()
            expect(page.locator('#round-start')).to_be_enabled()
            params=parse_qs(urlsplit(page.url).query)
            assert params['from']==[chapter] and params['set']==[group],page.url
            expect(page.locator('#catalog-type')).to_have_value(group)
            if slug=='saa':
                expect(page.locator('#round-start')).to_have_text('开始 3 题')
            answers=base.fallback_answers(slug)
            page.locator('#round-start').click()
            expect(page.locator('#answer-chapter-back')).to_be_hidden()
            prompt=solve(page,answers)
            expect(page.locator('#answer-chapter-back')).to_be_visible()
            page.locator('#answer-chapter-back').focus()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#answer-chapter-back').press('Enter')
            expect(page).to_have_url(url)
            expect(page.locator(f'.reader-outline a[href="{anchor}"]')).to_have_attribute('aria-current','location')
            source.locator('a').filter(has_text=re.compile('练这')).click()
            expect(page.locator('#round-start')).to_have_text('继续第 1 题')
            expect(page.locator('#question-title')).to_have_text(prompt)
            expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
            if slug=='saa':
                for _ in range(2):
                    page.locator('#next').click()
                    solve(page,answers)
                page.locator('#next').click()
                expect(page.locator('#round-result')).to_be_visible()
                page.locator('#round-chapter-back').click()
                expect(page).to_have_url(url)
        page.goto(site+'/practice.html?from=https://invalid.example/&set=chapter-network')
        expect(page.locator('#round-start')).to_be_enabled()
        expect(page.locator('#chapter-back')).to_have_attribute('href','./saa.html#chapters')
        expect(page.locator('#answer-chapter-back')).to_be_hidden()
        assert not errors,errors
        assert not [req for req in blocked if req[0]!='GET'],blocked
    print(f'{width}px {mode}: four chapters → related practice → keyboard review return → resumed response, plus SAA result',flush=True)

def published_catalog_flow(browser):
    with browser.new_context(viewport={'width':390,'height':840}) as ctx:
        blocked=[]
        hook(ctx,blocked,fixture(True))
        page=ctx.new_page()
        page.goto(site+'/practice.html?set=chapter-network&from=network')
        expect(page.locator('#round-start')).to_have_text('开始 2 题')
        expect(page.locator('#catalog-status')).to_contain_text('已载入 21 道原创题')
        page.locator('#round-start').click()
        expect(page.locator('#question-title')).to_be_visible()
        prompt=page.locator('#question-title').text_content()
        assert any(clue in prompt for clue in ('网络考纲匹配','正反向流量','请求和回复走对称路径')),prompt
    with browser.new_context(viewport={'width':390,'height':840}) as ctx:
        hook(ctx,[],fixture(False))
        page=ctx.new_page()
        page.goto(site+'/practice.html?set=chapter-database&from=database')
        expect(page.locator('#round-start')).to_have_text('开始 2 题')
        expect(page.locator('#catalog-status')).to_contain_text('已载入 21 道原创题')
    print('SAA: full catalogue uses mapped guide task; missing matches stay relevant via hand-matched examples',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for width,mode in ((390,'dark'),(1280,'light')):
                learning_flow(browser,width,mode)
            published_catalog_flow(browser)
