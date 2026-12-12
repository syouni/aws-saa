"""Practice and reopen concrete examples from a current, read-only catalog capture."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('smoke',Path(__file__).with_name('practice-ui-smoke.py'))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

def run(browser,track,suffix,width,mode,history=False,failure=False):
    rows=json.loads((Path(os.environ['STUDY_TRACK_CATALOGS'])/f'{track}-catalog.json').read_text())
    authored=json.loads((base.ROOT/f'{track}-plain-explanations.json').read_text())['entries']
    prompts={authored[q['id']].get('prompt',q['prompt']):q for q in rows}
    prompts.update({q['prompt']:q for q in rows})
    index=next(i for i,q in enumerate(rows) if q['id']==f'{track}-v1-{suffix}')
    errors,blocked=[],[]
    with browser.new_context(viewport={'width':width,'height':840},color_scheme=mode) as ctx:
        ctx.add_init_script(base.GUEST_SDK)
        def intercept(r):
            u=urlsplit(r.request.url)
            if failure and u.path==f'/{track}-plain-explanations.json':
                return r.fulfill(status=503)
            if u.hostname and u.hostname.endswith('.supabase.co') and u.path=='/rest/v1/study_cert_questions':
                h={'Access-Control-Allow-Origin':base.ORIGIN,'Access-Control-Allow-Headers':'apikey,content-type,authorization','Access-Control-Allow-Methods':'GET,OPTIONS'}
                if r.request.method=='OPTIONS': return r.fulfill(status=204,headers=h)
                if r.request.method=='GET' and parse_qs(u.query).get('track')==[f'eq.{track}']:
                    return r.fulfill(status=200,headers=h,json=rows)
            return base.intercept(r,blocked)
        ctx.route('**/*',intercept)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base.ORIGIN+f'/track-practice.html?course={track}')
        expect(page.locator('#catalog-status')).to_contain_text('500 道原创题')
        page.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}",index)
        page.locator('#round-start').click()
        target=rows[index]
        expect(page.locator('#question-title')).to_have_text(target['prompt'] if failure else authored[target['id']].get('prompt',target['prompt']))
        expect(page.locator('.qa-worked-example')).to_have_count(0)
        def answer(q):
            for k in q['correct']:
                page.locator('#choices input').nth(k).check()
            page.locator('#next').click()
            expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        def check(panel):
            ex=authored[target['id']]['example']
            content=panel.locator('.qa-learning')
            expect(content.locator('.qa-decision')).to_be_visible()
            expect(panel.locator('.qa-beginner-professional')).not_to_have_attribute('open','')
            expect(panel.locator('.qa-overview')).not_to_be_visible()
            card=content.locator('.qa-worked-example')
            expect(card).to_be_visible()
            expect(card.get_by_role('heading')).to_have_text(ex['title'])
            expect(card.locator('ol > li')).to_have_count(3)
            for i,step in enumerate(ex['steps']):
                expect(card.locator('ol > li').nth(i)).to_contain_text(step)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        answer(target)
        if failure:
            expect(page.locator('#qa-answer-content .qa-overview')).to_be_visible()
            expect(page.locator('.qa-worked-example')).to_have_count(0)
        else:
            check(page.locator('#qa-answer-content'))
        if history:
            page.locator('#next').click()
            for i in range(2,21):
                expect(page.locator('#counter')).to_contain_text(f'第 {i} / 20 题')
                q=prompts[page.locator('#question-title').text_content()]
                answer(q)
                page.locator('#next').click()
            expect(page.locator('#round-score-value')).to_have_text('100%')
            page.reload()
            expect(page.locator('#round-score-value')).to_have_text('100%')
            page.locator('#round-result-history').click()
            item=page.locator('.qa-history-item').first
            item.locator(':scope > summary').click()
            check(item)
    assert not blocked,blocked
    assert not errors,errors
    print(f'{track} {width}px {mode}: '+('missing asset preserves original solution' if failure else 'worked examples, original grading'+(', history after refresh' if history else '')),flush=True)

if __name__=='__main__':
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ['BROWSER_EXECUTABLE']) as browser:
        for track,suffix in [('dva',645),('sap',991),('dop',733)]:
            run(browser,track,suffix,390,'dark',history=True)
            run(browser,track,suffix,1280,'light')
        run(browser,'dva',998,390,'light',failure=True)
