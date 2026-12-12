from __future__ import annotations

"""Regression for the shared course bar, reader position, practice and mock layout.

Run with BROWSER_EXECUTABLE and STUDY_READER_FIXTURES as in study-site-ui.py.
Optional STUDY_SCREENSHOTS writes local screenshots. Uses synthetic guest fixture data.
"""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location("flow",Path(__file__).with_name("study-chapter-loop.py"))
flow=importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)
site=flow.site
captures=os.environ.get("STUDY_SCREENSHOTS")

def screenshot(page,name):
    if captures: page.screenshot(path=Path(captures)/(name+'.png'),animations="disabled")

def run(browser,width,mode):
    with browser.new_context(viewport={'width':width,'height':850},color_scheme=mode) as ctx:
        blocked,errors=[],[]
        flow.hook(ctx,blocked,flow.fixture())
        # Account surface only; no external auth calls.
        ctx.add_init_script("""window.supabase = {createClient: () => ({auth: {
          async getSession() { return {data:{session:null},error:null}; },
          onAuthStateChange(callback) {
            setTimeout(() => callback("INITIAL_SESSION",null),0);
            return {data:{subscription:{unsubscribe(){}}}};
          }
        }})};""")
        p=ctx.new_page()
        p.on('pageerror',lambda error:errors.append(str(error)))

        def navigation():
            p.locator('[data-exam="saa"]').wait_for()
            assert p.evaluate("document.documentElement.scrollWidth === innerWidth")
            return p.locator('[data-exam-nav]').evaluate('e=>getComputedStyle(e).gridTemplateColumns').count(' ')

        p.goto(site+'/index.html')
        screenshot(p,'home-'+mode)
        p.goto(site+'/saa.html#network')
        columns=navigation()
        expect(p.locator('.reader-outline a[href="#network"]')).to_have_attribute('aria-current','location')
        p.locator('#storage').evaluate('el=>window.scrollBy(0,el.getBoundingClientRect().top-innerHeight*.17)')
        expect(p.locator('.reader-outline a[href="#storage"]')).to_have_attribute('aria-current','location')
        login=p.locator('#reading-sync a')
        assert parse_qs(urlsplit(login.get_attribute('href')).query)['return']==['/saa.html#storage']
        assert p.url==site+'/saa.html#network'
        login.click()
        expect(p.get_by_role('link',name='返回刚才的教程')).to_have_attribute('href',site+'/saa.html#storage')
        screenshot(p,'account-'+mode)
        p.get_by_role('link',name='返回刚才的教程').click()
        expect(p).to_have_url(site+'/saa.html#storage')

        p.goto(site+'/index.html')
        expect(p.get_by_role('link',name='继续学习')).to_have_attribute('href',site+'/saa.html#storage')
        p.goto(site+'/saa.html')
        screenshot(p,'tutorial-'+mode)
        p.goto(site+'/saa.html#glossary')
        box=p.get_by_role('searchbox',name='搜索术语')
        expect(box).to_be_visible()
        box.fill('ＲＰＯ')
        expect(p.locator('#term-rpo')).to_be_visible()
        expect(p.locator('#term-iam')).to_be_hidden()
        box.fill('无此术语123')
        expect(p.locator('#saa-term-count')).to_contain_text('没有匹配')
        p.evaluate('location.hash="term-rpo"')
        expect(p.locator('#term-rpo')).to_be_visible()
        expect(box).to_have_value('')
        expect(p.locator('#term-rpo')).to_be_in_viewport()

        # Losing all matches used to pull the search box down by >300 px
        # when the browser clamped the scroll position to the shorter page.
        for slug,query in (('saa','RPO'),('dva','GSI'),('sap','RTO'),('dop','EMF')):
            path='/saa.html' if slug=='saa' else '/track.html?course='+slug
            p.goto(site+path+'#glossary')
            search=p.get_by_role('searchbox')
            expect(search).to_be_in_viewport()
            search.focus()
            y=search.bounding_box()['y']
            for text in ('不存在的术语123',query,''):
                search.fill(text)
                expect(search).to_be_focused()
                assert abs(search.bounding_box()['y']-y)<2, (slug,text)
            assert p.url==site+path+'#glossary'

        p.goto(site+'/practice.html')
        assert navigation()==columns
        expect(p.locator('#round-start')).to_be_enabled()
        expect(p.locator('#practice-scope')).not_to_have_attribute('open','')
        expect(p.locator('#practice-wrong')).to_be_disabled()
        screenshot(p,'practice-'+mode)
        p.locator('#round-start').click()
        expect(p.locator('#question-title')).to_be_focused()
        answers=flow.base.fallback_answers('saa')
        choices=p.locator('input[name="choice"]')
        question=p.locator('#question-title').text_content()
        # If a synthetic catalog-only row appears first, its options mirror BANK row 14.
        if question not in answers:
            q=next(q for q in flow.fixture() if q['prompt']==question)
            correct=[option['position'] for option in q['saa_catalog_options'] if option['is_correct']]
        else:
            correct=answers[question]
        wrong=next(index for index in range(choices.count()) if index not in correct)
        for index in [*correct[:-1],wrong]: choices.nth(index).check()
        p.locator('#next').click()
        expect(p.locator('#practice-wrong')).to_have_text(re.compile('错题练习'))
        p.locator('#practice-wrong').click()
        expect(p.locator('#filter')).to_have_value('wrong')
        expect(p.locator('#question-title')).to_have_text(question)
        p.reload()
        expect(p.locator('#round-start')).to_have_text('继续第 1 题')

        p.goto(site+'/mock.html')
        assert navigation()==columns
        expect(p.locator('#paper-start-1')).to_have_text('开始计时')
        expect(p.locator('.mock-brief')).to_contain_text('开始后不能暂停')
        assert p.locator('.mock-brief').evaluate('el=>Boolean(el.compareDocumentPosition(document.querySelector(".paper-picker")) & Node.DOCUMENT_POSITION_FOLLOWING)')
        if width<769:
            assert p.locator('.mock-brief').bounding_box()['y'] < p.locator('#paper-start-1').bounding_box()['y']
        screenshot(p,'mock-'+mode)
        assert not errors,errors
        assert not [row for row in blocked if row[0]!='GET'],blocked
        print(f'{width}px {mode}: current reading place, login return, terms, wrong-question round and preflight passed',flush=True)

if __name__=='__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=os.environ['BROWSER_EXECUTABLE'], args=['--no-sandbox']) as browser:
            run(browser,390,'dark')
            run(browser,1280,'light')
