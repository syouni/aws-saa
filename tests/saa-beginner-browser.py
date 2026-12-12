"""Replay the current public SAA catalog. No real logins or live writes."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect, sync_playwright

def load(filename):
    spec = importlib.util.spec_from_file_location(filename, Path(__file__).with_name(filename+'.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

mock = load('mock-result-reload')
base = mock.base
records = json.loads(Path(os.environ['STUDY_SAA_CATALOG']).read_text(encoding='utf-8'))
rows = {r['id']:dict(r, exam_style_reviewed=True, is_published=True,
                    saa_catalog_options=[dict(position=i,label=c,is_correct=i in r['correct'])
                    for i,c in enumerate(r['choices'])]) for r in records}
plain = json.loads((base.ROOT/'saa-plain-explanations.json').read_text(encoding='utf-8'))['entries']
book = json.loads((base.ROOT/'saa-beginner.json').read_text(encoding='utf-8'))

def check_lesson(panel, row):
    authored = book['entries'][row['id']]
    module = panel.locator('.qa-beginner')
    expect(module.get_by_role('heading',name='零基础解析')).to_be_visible()
    expect(module.locator('.qa-beginner-answer')).to_contain_text('正确答案：'+'、'.join(chr(65+i) for i in row['correct']))
    if 'walk' in authored:
        expect(module.locator('.qa-worked-example')).to_be_visible()
        expect(module.locator('.qa-worked-example > ol > li')).to_have_count(len(authored['walk']))
        reference=module.locator('.qa-service-reference')
        expect(reference).not_to_have_attribute('open','')
        expect(reference.locator('.qa-beginner-concept').first).not_to_be_visible()
        reference.locator('summary').press('Enter')
        expect(reference.locator('.qa-beginner-concept h4').first).to_have_text(book['cards'][authored['concepts'][0]]['title'])
        expect(reference.locator('.qa-beginner-concept').first).to_contain_text('实际怎么做')
        reference.locator('summary').press('Enter')
        expect(reference).not_to_have_attribute('open','')
    else:
        expect(module.locator('h5')).to_have_text(book['cards'][authored['concepts'][0]]['title'])
        expect(module.locator('.qa-beginner-concept')).to_contain_text('实际怎么做')
        expect(module.get_by_role('heading',name='4. 为什么另一个办法不行')).to_be_visible()
    expert = panel.locator('.qa-beginner-professional')
    expect(expert).not_to_have_attribute('open','')
    expect(expert.locator('.qa-overview')).not_to_be_visible()
    expert.locator('summary').press('Enter')
    expect(expert.locator('.qa-choices > li')).to_have_count(len(row['choices']))
    if row.get('review_source'):
        expect(expert.locator('a.qa-source')).to_have_attribute('href',row['review_source'])
    expert.locator('summary').click()
    expect(expert.locator('.qa-overview')).not_to_be_visible()

def run(browser,width,mode,failure=False):
    blocked,errors=[],[]
    with browser.new_context(viewport={'width':width,'height':850}, color_scheme=mode) as ctx:
        def hook(route):
            u=urlsplit(route.request.url)
            if failure and u.path=='/saa-beginner.json':
                return route.fulfill(status=503)
            if u.hostname and u.hostname.endswith('.supabase.co') and u.path=='/rest/v1/saa_catalog_questions':
                cors={**mock.CORS,'Access-Control-Allow-Headers':'apikey,content-type,authorization'}
                if route.request.method=='OPTIONS':
                    return route.fulfill(status=204,headers=cors)
                if route.request.method=='GET':
                    q=parse_qs(u.query)
                    ids=q['id'][0][4:-1].split(',') if 'id' in q else [i for i in sorted(rows) if 525<=int(i[-3:])<=544]+['saa-v1-545']
                    return route.fulfill(json=[rows[i] for i in ids],headers=cors)
            return base.intercept(route,blocked)
        ctx.route('**/*',hook)
        ctx.add_init_script(base.GUEST_SDK)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base.ORIGIN+'/practice.html?set=guide-3-3&from=guide-3-3')
        page.locator('#round-start').click()
        target=rows['saa-v1-545']
        expect(page.locator('#question-title')).to_have_text(plain[target['id']].get('prompt',target['prompt']))
        expect(page.locator('.qa-beginner')).to_have_count(0)
        for i in target['correct']:
            page.locator('input[name="choice"]').nth(i).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        if failure:
            expect(page.locator('.qa-overview')).to_be_visible()
            expect(page.locator('.qa-plain')).to_be_visible()
            expect(page.locator('.qa-beginner')).to_have_count(0)
        else:
            check_lesson(page.locator('#qa-answer-content'),target)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#next').click()
            expect(page.locator('#round-score-value')).to_contain_text('100%')
            page.reload()
            expect(page.locator('#round-score-value')).to_contain_text('100%')
            page.locator('#round-result-history').click()
            item=page.locator('.qa-history-item').first
            item.locator(':scope > summary').click()
            check_lesson(item,target)
            for n, heading, example in (
                (638, 'Spot、按需实例和 S3 进度', '25 分钟内'),
                (930, 'Spark：把一份大活分给多台机器', '20＋20＋20＋10'),
                (953, 'EMR 负责准备环境，Spark 负责算', '100 份店铺日志'),
                (534, 'SQS 排队，Polly 把字读出来，S3 存声音', '确认保存后再结束任务'),
                (681, 'S3 发通知，Lambda 失败目的地留完整记录', '标准 SQS 队列'),
                (830, '坏文件被隔离时，队列里留下了什么', '再把任务单送回源队列'),
                (833, 'EventBridge 全局端点：一个入口，两地接收', '切换完成后新事件交给大阪总线'),
            ):
                sample=rows[f'saa-v1-{n}']
                page.evaluate("""q=>{
                  document.querySelector('#example-review')?.remove();
                  const div=document.createElement('div');
                  div.id='example-review';document.querySelector('main').append(div);
                  window.StudyQaExplanation.render(div,q,q.correct);
                }""",sample)
                example_panel=page.locator('#example-review')
                check_lesson(example_panel,sample)
                expect(example_panel.locator('.qa-beginner-concept').first.locator('h4,h5')).to_have_text(heading)
                expect(example_panel.locator('.qa-beginner')).to_contain_text(example)
                if n==638:
                    expect(example_panel.locator('.qa-beginner')).not_to_contain_text('Spark')
                    expect(example_panel.locator('.qa-beginner-concept')).to_have_count(1)
                elif n==830:
                    # Visibility controls when a consumer can receive the task again,
                    # not the receive-count limit or whether the underlying file is fixed.
                    expect(example_panel.locator('.qa-choices > li').nth(1)).to_contain_text('超时决定下一次多久后能领取，不能限制一共领几次')
                    expect(example_panel.locator('.qa-beginner')).to_contain_text('重新投递也不会自动改写消息或修复它指向的文件')
                elif n==833:
                    expect(example_panel.locator('.qa-choices > li').nth(2)).to_contain_text('只复制已经收到的事件，不能替发布程序换一个能用的入口')
            page.goto(mock.URL)
            page.locator('#paper-start-1').click()
            ids=mock.PLAN['papers'][0]['ids']
            first=rows[ids[0]]
            expect(page.locator('.qa-beginner')).to_have_count(0)
            for i in first['correct']:
                page.locator('#option-list input').nth(i).check()
            before=page.evaluate("""key=>{
              const q=JSON.parse(localStorage.getItem(key)).current.questions[0];
              return [q.prompt,q.choices,q.correct];
            }""",mock.STORAGE)
            assert before==[first['prompt'],first['choices'],first['correct']]
            page.locator('#open-submit').click()
            page.get_by_role('button',name='确认交卷').click()
            expect(page.locator('#result-title')).to_contain_text('答对 1 / 65')
            page.reload()
            expect(page.locator('#result-title')).to_contain_text('答对 1 / 65')
            page.locator('#toggle-review').click()
            page.locator('#review summary').first.click()
            check_lesson(page.locator('.mock-review-explanation').first,first)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not blocked,blocked
    assert not errors,errors
    print(f'SAA {width}px {mode}: '+('fallback preserved' if failure else 'beginner visible after answering, moved professional copy, drills/history/mock stable'))

if __name__=='__main__':
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
        run(browser,390,'dark')
        run(browser,1280,'light')
        run(browser,390,'light',True)
