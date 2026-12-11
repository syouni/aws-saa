"""Check clear Chinese, simple explanations and preserved scores without live account or DB writes."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+'.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

coverage = load('coverage-practice-return')
mock = load('mock-result-reload')
base = mock.base

def copy_for(q):
    opts = q.get('saa_catalog_options')
    original = dict(id=q['id'], prompt=q['prompt'],
                    choices=[o['label'] for o in opts] if opts else q['choices'],
                    correct=[o['position'] for o in opts if o['is_correct']] if opts else q['correct'])
    fp = subprocess.check_output(
        ['node','-e',"process.stdout.write(require('./saa-plain').fingerprint(JSON.parse(process.argv[1])))",
         json.dumps(original, ensure_ascii=False)], cwd=base.ROOT, text=True
    )
    return dict(revision=fp, prompt='把必要的数据先放在哪儿？',
                choices=['把数据先放在近处。', '让请求直接去另一端。', '每次都重新取。', '暂时关闭读取。'],
                scene='想让大家快一点拿到数据。', why='先把常用的数据放到近处，读的时候少跑一趟。',
                trap='每次都去远处取，还是会遇到原来的等待。')

def run(browser, width, mode):
    blocked,errors=[],[]
    practice_rows,_,correct=coverage.rows('saa','3.3','saa-v1-545',3)
    daily=next(q for q in practice_rows if q['id']=='saa-v1-545')
    first=mock.PLAN['papers'][0]['ids'][0]
    mock_first=mock.question(1,0,first,1)
    with browser.new_context(viewport={'width':width,'height':850},color_scheme=mode) as ctx:
        def handle(route):
            u=urlsplit(route.request.url)
            if u.path=='/saa-plain-explanations.json' and u.netloc=='127.0.0.1:8089':
                data={daily['id']:copy_for(daily)} if '/practice.html' in route.request.frame.url \
                     else {first:copy_for(mock_first)}
                return route.fulfill(json={'version':1,'entries':data})
            if u.hostname and u.hostname.endswith('.supabase.co') and u.path=='/rest/v1/saa_catalog_questions':
                cors={**mock.CORS,'Access-Control-Allow-Headers':'apikey,content-type,authorization'}
                if route.request.method=='OPTIONS':
                    return route.fulfill(status=204,headers=cors)
                if route.request.method=='GET':
                    if 'id' not in parse_qs(u.query):
                        return route.fulfill(status=200,headers=cors,json=practice_rows)
                    ids=parse_qs(u.query)['id'][0][4:-1].split(',')
                    domains=[d for d,n in enumerate(mock.SIZES,1) for _ in range(n)]
                    rows=[mock.question(1,i,qid,d) for i,(qid,d) in enumerate(zip(ids,domains))]
                    return route.fulfill(status=200,headers=cors,json=rows)
            return base.intercept(route,blocked)

        ctx.route('**/*', handle)
        ctx.add_init_script(base.GUEST_SDK)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base.ORIGIN+'/practice.html?set=guide-3-3&from=guide-3-3')
        page.locator('#round-start').click()
        expect(page.locator('#question-title')).to_have_text('把必要的数据先放在哪儿？')
        expect(page.locator('#choices label').first).to_contain_text('把数据先放在近处。')
        expect(page.locator('.qa-plain')).to_have_count(0)
        for i in correct:
            page.locator('input[name="choice"]').nth(i).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        expect(page.locator('.qa-overview')).to_contain_text(daily['explanation'])
        expect(page.locator('.qa-plain')).to_be_visible()
        expect(page.locator('.qa-plain')).not_to_have_attribute('open','')
        page.get_by_role('button',name='直接看大白话').click()
        expect(page.locator('.qa-plain')).to_contain_text('读的时候少跑一趟。')
        page.locator('#next').click()
        expect(page.locator('#round-score-value')).to_contain_text('100%')
        page.reload()
        expect(page.locator('#round-score-value')).to_contain_text('100%')
        page.locator('#round-result-history').click()
        expect(page.locator('.qa-history-item summary').first).to_contain_text('把必要的数据先放在哪儿？')

        page.goto(mock.URL)
        page.locator('#paper-start-1').click()
        expect(page.locator('#question')).to_have_text('把必要的数据先放在哪儿？')
        expect(page.locator('#option-list label').first).to_contain_text('把数据先放在近处。')
        before=page.evaluate("""k=>{const v=JSON.parse(localStorage.getItem(k)).current;
          return [v.deadline,v.questions[0].prompt,v.questions[0].choices,v.questions[0].correct]}""", mock.STORAGE)
        assert before[1:]==[mock_first['prompt'],['0','1','2','3'],[0]], before
        page.locator('#option-list input').first.check()
        page.reload()
        expect(page.locator('#question')).to_have_text('把必要的数据先放在哪儿？')
        expect(page.locator('#option-list input').first).to_be_checked()
        assert page.evaluate("k=>JSON.parse(localStorage.getItem(k)).current.deadline",mock.STORAGE)==before[0]
        page.locator('#open-submit').click()
        page.get_by_role('button',name='确认交卷').click()
        expect(page.locator('#result-title')).to_contain_text('答对 1 / 65')
        page.locator('#toggle-review').click()
        page.locator('#review summary').first.click()
        expect(page.locator('#review summary').first).to_contain_text('把必要的数据先放在哪儿？')
        expect(page.locator('.mock-review-explanation').first).to_contain_text('把数据先放在近处。')
        expect(page.locator('.qa-plain')).to_be_visible()
        expect(page.locator('.qa-plain')).not_to_have_attribute('open','')
    assert not errors, errors
    assert not blocked, blocked
    print(f'SAA daily, history and timed mock preserve canonical keys and show clear copy ({width}px {mode})')

def other_course(browser, slug, width, mode):
    task_id=coverage.cases[slug][0]
    guide='guide-'+task_id.replace('.','-')
    rows, original_prompt, correct=coverage.rows(slug,task_id,None,None)
    canonical=rows[-1]
    authored=copy_for(canonical)
    blocked, errors, loaded = [], [], []
    with browser.new_context(viewport={'width':width,'height':850},color_scheme=mode) as ctx:
        def handle(route):
            u=urlsplit(route.request.url)
            if u.path.endswith('-plain-explanations.json') and u.netloc=='127.0.0.1:8089':
                loaded.append(u.path)
                if u.path=='/'+slug+'-plain-explanations.json':
                    return route.fulfill(json={'version':1,'track':slug,'entries':{canonical['id']:authored}})
            if u.hostname and u.hostname.endswith('.supabase.co') and u.path=='/rest/v1/study_cert_questions':
                cors={**mock.CORS,'Access-Control-Allow-Headers':'apikey,content-type,authorization'}
                if route.request.method=='OPTIONS':
                    return route.fulfill(status=204,headers=cors)
                if route.request.method=='GET':
                    return route.fulfill(status=200,headers=cors,json=rows)
            return base.intercept(route,blocked)

        ctx.route('**/*',handle)
        ctx.add_init_script(base.GUEST_SDK)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base.ORIGIN+'/track-practice.html?course='+slug+'&set='+guide+'&from='+guide)
        page.locator('#round-start').click()
        expect(page.locator('#question-title')).to_have_text(authored['prompt'])
        expect(page.locator('#choices label').first).to_contain_text(authored['choices'][0])
        expect(page.locator('.qa-plain')).to_have_count(0)
        for i in correct:
            page.locator('input[name="choice"]').nth(i).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        expect(page.locator('.qa-overview')).to_contain_text(canonical['explanation'])
        expect(page.locator('.qa-plain')).to_be_visible()
        expect(page.locator('.qa-plain')).not_to_have_attribute('open','')
        page.get_by_role('button',name='直接看大白话').click()
        expect(page.locator('.qa-plain')).to_contain_text(authored['why'])
        page.locator('#next').click()
        expect(page.locator('#round-score-value')).to_contain_text('100%')
        page.reload()
        expect(page.locator('#round-score-value')).to_contain_text('100%')
        page.locator('#round-result-history').click()
        expect(page.locator('.qa-history-item summary').first).to_contain_text(authored['prompt'])
        assert set(loaded)=={'/'+slug+'-plain-explanations.json'},loaded
    assert not errors, errors
    assert not blocked, blocked
    print(f'{slug.upper()}: reviewed copy in practice, collapsed plain explanation and stable result ({width}px {mode})')


if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for w, mode in ((390,'dark'),(1280,'light')):
                run(browser,w,mode)
                for slug in ('dva','sap','dop'):
                    other_course(browser,slug,w,mode)
