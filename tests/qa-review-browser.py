"""Run this with BROWSER_EXECUTABLE and read-only STUDY_TRACK_CATALOGS fixtures."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('fixture', Path(__file__).with_name('practice-ui-smoke.py'))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

def check(browser, track, number, width, revised, rendered, original=False):
    slug = f'{track}-v1-{number}'
    rows = json.loads((Path(os.environ['STUDY_TRACK_CATALOGS']) / f'{track}-catalog.json').read_text())
    index = next(i for i, q in enumerate(rows) if q['id'] == slug)
    canonical = rows[index]
    if original:
        canonical['explanation'] += '（历史版原解）'
    row = json.loads((base.ROOT / f'{track}-plain-explanations.json').read_text())['entries'][slug]
    if track == 'saa':
        def to_api(q):
            return {**q, 'saa_catalog_options': [
                {'position': i, 'label': c, 'is_correct': i in q['correct']}
                for i, c in enumerate(q['choices'])]}
        api = [to_api(q) for q in rows]
    else:
        api = rows
    blocked, errors = [], []
    with browser.new_context(viewport={'width': width, 'height': 840}) as ctx:
        ctx.add_init_script(base.GUEST_SDK)
        def intercept(route):
            url = urlsplit(route.request.url)
            if url.hostname and url.hostname.endswith('.supabase.co') and url.path in base.CATALOG_PATHS:
                h = {'Access-Control-Allow-Origin': base.ORIGIN,
                     'Access-Control-Allow-Headers': 'apikey,content-type,authorization',
                     'Access-Control-Allow-Methods': 'GET,OPTIONS'}
                if route.request.method == 'OPTIONS':
                    return route.fulfill(status=204, headers=h)
                if route.request.method == 'GET':
                    return route.fulfill(status=200, headers=h, json=api)
            return base.intercept(route, blocked)
        ctx.route('**/*', intercept)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base.ORIGIN + ('/practice.html' if track == 'saa' else f'/track-practice.html?course={track}'))
        expect(page.locator('#catalog-status')).to_contain_text(f'{len(rows)} 道原创题')
        page.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}", index)
        page.locator('#round-start').click()
        expect(page.locator('#question-title')).to_have_text(canonical['prompt'] if original else row.get('prompt', canonical['prompt']))
        for i, text in enumerate(canonical['choices'] if original else row.get('choices', canonical['choices'])):
            expect(page.locator('#choices label').nth(i)).to_contain_text(text)
        for i in canonical['correct']:
            page.locator('#choices input').nth(i).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        panel = page.locator('#qa-answer-content')
        if original:
            expect(panel.locator('.qa-plain,.qa-beginner')).to_have_count(0)
            expect(panel.locator('.qa-overview')).to_contain_text('（历史版原解）')
            assert revised not in panel.text_content()
        else:
            if track=='saa':
                expect(panel.locator('.qa-beginner .qa-beginner-concept').first).to_contain_text(rendered)
            else:
                expect(panel.locator('.qa-learning .qa-worked-example')).to_be_visible()
                expect(panel.locator('.qa-worked-example')).to_contain_text(rendered)
            detailed=panel.locator('.qa-beginner-professional')
            expect(detailed).not_to_have_attribute('open','')
            expect(panel.locator('.qa-overview')).not_to_be_visible()
            detailed.locator('summary').click()
            expect(panel.locator('.qa-choices')).to_be_visible()
            expect(panel.locator('.qa-choices')).to_contain_text(revised)
            expect(panel.locator('a.qa-source')).to_have_attribute('href',row.get('reviewSource',canonical['review_source']))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors and not blocked, (errors, blocked)
    print(slug, width, 'historical original preserved' if original else 'current options, canonical grading, novice example, corrected reasons and source',flush=True)

if __name__ == '__main__':
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ['BROWSER_EXECUTABLE']) as browser:
        check(browser,'saa','504',390,'DMS 资源与目标数据库独立','AWS DMS')
        check(browser,'dva','566',390,'端点策略允许读取实际镜像层','任务换到另一个子网，为什么又拉不到镜像？')
        check(browser,'dop','008',1280,'拍完会删除旧实例','换一台数据库')
        check(browser,'dop','008',390,'拍完会删除旧实例','换一台数据库',original=True)
