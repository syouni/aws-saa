"""Observe the decision-first layout through real practice and mock entry points."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('mock',Path(__file__).with_name('mock-result-reload.py'))
mock=importlib.util.module_from_spec(spec);spec.loader.exec_module(mock)
base=mock.base
catalog=Path(os.environ['STUDY_TRACK_CATALOGS'])
saa_book=json.loads((base.ROOT/'saa-beginner.json').read_text(encoding='utf-8'))
NEW_SAA_WALKS=(
    602,667,669,677,678,704,705,707,708,710,714,729,733,
    736,739,742,745,747,750,753,793,794,796,797,837,842,
    844,846,858,865,896,901,910,921,923,926,928,942,962,
)

def data(track):
    return json.loads((catalog / ('public-saa.json' if track=='saa' else track+'-catalog.json')).read_text())

def route_catalog(ctx,rows,track,blocked,without_walk=None):
    packed=[{**q,'is_published':True,'saa_catalog_options':[
        {'position':i,'label':text,'is_correct':i in q['correct']}
        for i,text in enumerate(q['choices'])]} if track=='saa' else q for q in rows]
    by_id={q['id']:q for q in packed}
    def handle(route):
        u=urlsplit(route.request.url)
        if without_walk and u.netloc==urlsplit(base.ORIGIN).netloc and u.path=='/saa-beginner.json':
            replacement={**saa_book['entries'][without_walk]}
            assert replacement.pop('walk')
            return route.fulfill(json={**saa_book,'entries':{**saa_book['entries'],without_walk:replacement}})
        if without_walk and track!='saa' and u.netloc==urlsplit(base.ORIGIN).netloc and u.path==f'/{track}-plain-explanations.json':
            book=json.loads((base.ROOT/f'{track}-plain-explanations.json').read_text(encoding='utf-8'))
            replacement={**book['entries'][without_walk]}
            assert replacement.pop('example')
            return route.fulfill(json={**book,'entries':{**book['entries'],without_walk:replacement}})
        if u.hostname and u.hostname.endswith('.supabase.co') and u.path in base.CATALOG_PATHS:
            headers={**mock.CORS,'Access-Control-Allow-Headers':'apikey,content-type,authorization'}
            if route.request.method=='OPTIONS':
                return route.fulfill(status=204,headers=headers)
            if route.request.method=='GET':
                arg=parse_qs(u.query).get('id',[''])[0]
                payload=[by_id[i] for i in arg[4:-1].split(',') if i in by_id] if arg.startswith('in.(') else packed
                return route.fulfill(json=payload,headers=headers)
        return base.intercept(route,blocked)
    ctx.route('**/*',handle)
    ctx.add_init_script(base.GUEST_SDK)

def wrong_key(q):
    replaced=next(j for j in range(len(q['choices'])) if j not in q['correct'])
    return [replaced,*q['correct'][1:]]

def show_example(panel,phrase,letters,saa):
    article=panel.locator('.qa-learning')
    expect(article).to_be_visible()
    decision=article.locator('.qa-decision')
    expect(decision).to_contain_text('正确答案：'+letters)
    expect(decision).not_to_have_text('正确答案：'+letters)
    example=article.locator(':scope > .qa-worked-example')
    expect(example).to_have_count(1)
    expect(example).to_be_visible()
    expect(example).to_contain_text(phrase)
    assert decision.evaluate('(e)=>!!(e.compareDocumentPosition(e.parentElement.querySelector(".qa-worked-example")) & Node.DOCUMENT_POSITION_FOLLOWING)')
    detail=panel.locator('.qa-beginner-professional')
    expect(detail).not_to_have_attribute('open','')
    expect(detail.locator('a.qa-source')).not_to_be_visible()
    if saa:
        reference=article.locator('.qa-service-reference')
        expect(reference).not_to_have_attribute('open','')
        expect(reference.locator('.qa-beginner-concept').first).not_to_be_visible()
        expect(example.locator('ol li')).to_have_count(3)
    return detail

def jump_to_reasons(shortcut,detail):
    expect(shortcut).to_have_attribute('aria-controls',detail.get_attribute('id'))
    expect(shortcut).to_have_attribute('aria-expanded','false')
    shortcut.press('Enter')
    expect(shortcut).to_have_attribute('aria-expanded','true')
    expect(detail.locator('summary')).to_be_focused()
    expect(detail.locator('.qa-choices').first).to_be_visible()
    expect(detail.locator('.qa-source')).to_be_visible()
    detail.locator('summary').press('Space')
    expect(shortcut).to_have_attribute('aria-expanded','false')
    expect(detail.locator('.qa-choices').first).not_to_be_visible()

def practice(browser,track,suffix,phrase,width,mode,swap=False,stale=False,without_walk=False):
    rows=data(track)
    i=next(i for i,q in enumerate(rows) if q['id']==f'{track}-v1-{suffix}')
    q=rows[i]
    if stale:q['explanation']+='（历史原解）'
    blocked,errors=[],[]
    with browser.new_context(viewport={'width':width,'height':840},color_scheme=mode) as ctx:
        route_catalog(ctx,rows,track,blocked,without_walk=q['id'] if without_walk else None)
        page=ctx.new_page()
        page.on('pageerror', lambda error:errors.append(str(error)))
        path='/practice.html' if track=='saa' else '/track-practice.html?course='+track
        page.goto(base.ORIGIN+path)
        expect(page.locator('#catalog-status')).to_contain_text(f'{len(rows)} 道原创题')
        page.evaluate('i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}',i)
        page.locator('#round-start').click()
        expect(page.locator('.qa-decision')).to_have_count(0)
        for j in wrong_key(q):
            page.locator('#choices input').nth(j).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答错了。')
        expect(page.locator('#saa-feedback-title')).to_be_focused()
        panel=page.locator('#qa-answer-content')
        jump=page.locator('#jump-to-reasons')
        letters='、'.join(chr(65+j) for j in q['correct'])
        if phrase:
            detail=show_example(panel,phrase,letters,track=='saa')
            if track=='dva' and suffix==518:
                worked=panel.locator('.qa-worked-example')
                expect(worked).to_contain_text('整数最多 99 笔慢单')
                expect(worked).to_contain_text('99 减 80，等于 19')
            expect(page.locator('#answer-comparison strong')).to_contain_text(letters)
            jump_to_reasons(jump,detail)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if swap:
                shot=os.environ.get('STUDY_REVIEW_SCREENSHOT')
                if shot: page.locator('#feedback').screenshot(path=shot,animations='disabled')
                other=next(item for item in rows if item['id']=='saa-v1-982')
                page.evaluate('''rows=>{
                  const preview=document.createElement('div');
                  preview.id='qa-swap-fixture';
                  document.querySelector('main').append(preview);
                  for(const question of rows)window.StudyQaExplanation.render(preview,question,[]);
                }''',[q,other])
                preview=page.locator('#qa-swap-fixture')
                expect(preview.locator('.qa-worked-example')).to_contain_text('覆盖率却是 100%')
                expect(preview.locator('.qa-worked-example')).not_to_contain_text('100 份店铺日志')
                expect(preview.locator('.qa-beginner-professional')).to_have_count(1)
                preview.evaluate('e=>e.remove()')
                old=detail.get_attribute('id')
                page.locator('#next').click()
                expect(page.locator('#feedback')).to_be_hidden()
                expect(detail).to_have_count(0)
                expect(jump).to_be_hidden()
                assert jump.get_attribute('aria-controls') is None
                assert jump.get_attribute('aria-expanded') is None
                page.locator('#previous').click()
                expect(page.locator('#back-to-answer')).to_be_visible()
                page.locator('#back-to-answer').press('Enter')
                fresh=show_example(panel,phrase,letters,True)
                assert fresh.get_attribute('id')!=old
                jump_to_reasons(jump,fresh)
        else:
            expect(panel.locator('.qa-learning')).to_have_count(0)
            if track=='saa' and not stale:
                expect(panel.locator('.qa-beginner .qa-beginner-concept').first).to_be_visible()
            else:
                expect(panel.locator('.qa-overview')).to_be_visible()
                options=panel.locator('#active-choice-review')
                destination=panel.locator('#active-choice-review-title')
                expect(jump).to_be_visible()
                label='逐项解析' if options.locator('li > p').count() else '选项对错'
                expect(jump).to_have_text(label+' ↓')
                expect(jump).to_have_attribute('aria-controls','active-choice-review')
                assert jump.get_attribute('aria-expanded') is None
                jump.press('Enter')
                expect(destination).to_be_focused()
                expect(destination).to_be_in_viewport()
                expect(options.locator('li')).to_have_count(len(q['choices']))
                if stale: expect(panel.locator('.qa-overview')).to_contain_text('（历史原解）')
                else: expect(panel.get_by_role('button',name='直接看大白话')).to_be_visible()
    assert not blocked and not errors,(blocked,errors)
    print(track,suffix,width, 'default, key and shortcut' if phrase else 'original fallback',flush=True)

def all_new_saa_walks(browser):
    rows=data('saa')
    ids=[f'saa-v1-{n}' for n in NEW_SAA_WALKS]
    questions={q['id']:q for q in rows}
    assert len(ids)==len(set(ids))==39
    assert len(saa_book['entries'])==513 and all(row.get('walk') for row in saa_book['entries'].values())
    blocked,errors=[],[]
    with browser.new_context(viewport={'width':390,'height':840},color_scheme='dark') as ctx:
        route_catalog(ctx,rows,'saa',blocked)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base.ORIGIN+'/practice.html')
        expect(page.locator('#catalog-status')).to_contain_text('513 道原创题')
        old=questions['saa-v1-921']
        stale_prompt={**old,'id':old['id'],'prompt':old['prompt']+'（历史题干）'}
        stale_review={**old,'id':old['id'],'explanation':old['explanation']+'（历史原解）'}
        page.evaluate("""data=>{
          const container=document.createElement('div');
          container.id='all-walk-fixture';
          document.querySelector('main').append(container);
          for(const [tag,q] of data){
            const row=document.createElement('div');
            row.id='fixture-' + tag;
            container.append(row);
            window.StudyQaExplanation.render(row,q,q.correct);
          }
        }""",[[i,questions[i]] for i in ids]+[['old-prompt',stale_prompt],['old-review',stale_review]])
        rendered=page.locator('#all-walk-fixture .qa-learning')
        expect(rendered).to_have_count(39)
        for i in ids:
            panel=page.locator('#fixture-'+i)
            lesson=panel.locator('.qa-learning')
            example=lesson.locator(':scope > .qa-worked-example')
            expect(example).to_be_visible()
            expect(example.locator('ol li')).to_have_text(saa_book['entries'][i]['walk'])
            expect(lesson.locator('.qa-decision')).to_contain_text(
                '正确答案：'+'、'.join(chr(65+j) for j in questions[i]['correct']))
            expect(lesson.locator('.qa-service-reference')).not_to_have_attribute('open','')
            expect(panel.locator('.qa-beginner-professional')).not_to_have_attribute('open','')
        for suffix in ('old-prompt','old-review'):
            panel=page.locator('#fixture-'+suffix)
            expect(panel.locator('.qa-overview')).to_be_visible()
            expect(panel.locator('.qa-learning')).to_have_count(0)
        expect(page.locator('#fixture-old-review .qa-overview')).to_contain_text('（历史原解）')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not blocked and not errors,(blocked,errors)
    print('SAA 390: all 39 new walks render three exact visible steps, 513/513 authored; old snapshots preserved',flush=True)

def mock_review(browser,width,mode,suffix=953,phrase='100 份店铺日志'):
    rows=data('saa')
    lookup={q['id']:q for q in rows}
    q=lookup[f'saa-v1-{suffix}']
    paper=next(p for p in mock.PLAN['papers'] if q['id'] in p['ids'])
    index=paper['ids'].index(q['id'])
    letters='、'.join(chr(65+j) for j in q['correct'])
    blocked,errors=[],[]
    with browser.new_context(viewport={'width':width,'height':840},color_scheme=mode) as ctx:
        route_catalog(ctx,rows,'saa',blocked)
        page=ctx.new_page()
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(mock.URL)
        page.locator('#paper-start-'+str(paper['id'])).click()
        expect(page.locator('.qa-decision')).to_have_count(0)
        for j in lookup[paper['ids'][0]]['correct']:
            page.locator('#option-list input').nth(j).check()
        page.locator('#open-navigator').click()
        page.locator('#navigator button').nth(index).click()
        for j in wrong_key(q):
            page.locator('#option-list input').nth(j).check()
        page.locator('#open-submit').click()
        page.get_by_role('button',name='确认交卷').click()
        expect(page.locator('#result-title')).to_contain_text('答对 1 / 65')
        rows_el=page.locator('#review > li')
        expect(rows_el).to_have_count(64)
        target=rows_el.filter(has_text=f'{index+1}. 答错')
        # Two distinct materializations: a new wrong-first view after toggling,
        # and the same completed score after a complete reload.
        def verify():
            target.locator(':scope > details > summary').press('Enter')
            panel=target.locator('.mock-review-explanation')
            detail=show_example(panel,phrase,letters,True)
            jump_to_reasons(panel.locator('.qa-learning-jump'),detail)
            return detail.get_attribute('id')
        initial=verify()
        page.locator('#toggle-review').click()
        expect(rows_el).to_have_count(65)
        assert verify()!=initial
        page.reload()
        expect(page.locator('#result-title')).to_contain_text('答对 1 / 65')
        expect(rows_el).to_have_count(64)
        verify()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not blocked and not errors,(blocked,errors)
    print('mock',suffix,width,'wrong-only, full view, native jump and saved score',flush=True)

if __name__=='__main__':
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ['BROWSER_EXECUTABLE']) as browser:
        for case in [
            ('saa',953,'100 份店铺日志',320,'dark',True),
            ('saa',982,'覆盖率却是 100%',1280,'light'),
            ('dva',518,'99.5 笔预算不能真的容许 100 笔慢单',390,'dark'),
            ('dop',509,'一本镜像目录拿到了，三包文件还没拿到',1280,'light'),
            ('sap',541,'快递没送到与拆包后办失败，是两类故障',390,'light'),
            ('saa',602,'查账服务',390,'dark'),
            ('saa',602,None,390,'dark',False,False,True),('dva',548,None,390,'light',False,False,True),
            ('dop',509,None,390,'light',False,True),
        ]: practice(browser,*case)
        mock_review(browser,390,'dark')
        mock_review(browser,1280,'light')
        mock_review(browser,390,'dark',602,'查账服务')
        all_new_saa_walks(browser)
