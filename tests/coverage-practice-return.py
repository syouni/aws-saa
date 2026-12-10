"""Practice representative questions, then return to the exact coverage task."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("chapter", Path(__file__).with_name("study-chapter-loop.py"))
chapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chapter)
base = chapter.base
site = base.ORIGIN
cases = {'saa': ('3.3', 'saa-v1-545', 3), 'dva': ('3.2', None, None),
         'sap': ('4.3', None, None), 'dop': ('6.2', None, None)}


def rows(slug, task_id, sample_id, domain):
    if slug == 'saa':
        remote = chapter.fixture(True)
        target = next(q for q in remote if q['id'] == 'saa-v1-556')
        target.update(id=sample_id, domain=domain)
        remote.sort(key=lambda q: q['id'])
        return remote, target['prompt'], [
            o['position'] for o in target['saa_catalog_options'] if o['is_correct']
        ]
    crosswalk = json.loads((base.ROOT / f'qa-coverage-{slug}.json').read_text(encoding='utf-8'))
    group, task = next((d, t) for d in crosswalk['domains'] for t in d['tasks'] if t['id'] == task_id)
    prompt = f'{slug.upper()} {task_id} 模拟考纲题'
    bundled = json.loads((base.ROOT / f'track-{slug}.json').read_text(encoding='utf-8'))['questions']
    representative = dict(id=task['ids'][0], domain=group['id'], prompt=prompt,
                          explanation='合成解析', choices=['A', 'B', 'C', 'D'], correct=[0])
    return bundled + [representative], prompt, [0]


def run(browser, width, height, mode):
    for slug, (task_id, sample_id, domain) in cases.items():
        guide = 'guide-' + task_id.replace('.', '-')
        url = site + ('/saa-coverage.html' if slug == 'saa' else f'/track-coverage.html?course={slug}')
        target = f'#{guide}'
        blocked, errors = [], []
        remote, prompt, answers = rows(slug, task_id, sample_id, domain)
        with browser.new_context(viewport={'width': width, 'height': height}, color_scheme=mode) as ctx:
            def handler(route):
                u = urlsplit(route.request.url)
                name = 'saa_catalog_questions' if slug == 'saa' else 'study_cert_questions'
                if u.hostname and u.hostname.endswith('.supabase.co') and u.path == '/rest/v1/' + name:
                    cors = {'Access-Control-Allow-Origin': site,
                            'Access-Control-Allow-Headers': 'apikey,content-type,authorization',
                            'Access-Control-Allow-Methods': 'GET, OPTIONS'}
                    if route.request.method == 'OPTIONS':
                        return route.fulfill(status=204, headers=cors)
                    if route.request.method == 'GET':
                        return route.fulfill(status=200, headers=cors, json=remote)
                return base.intercept(route, blocked)

            ctx.route('**/*', handler)
            ctx.add_init_script(base.GUEST_SDK)
            page = ctx.new_page()
            page.set_default_timeout(6000)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(url)
            use = page.locator('.task').filter(has=page.get_by_role('heading', name=f'{task_id} ', exact=False))
            use.locator('.practice-link').click()
            expect(page.locator('#round-start')).to_have_text('开始 1 题')
            expect(page.locator('#catalog-type')).to_have_value(guide)
            page.locator('#round-start').click()
            expect(page.locator('#question-title')).to_have_text(prompt)
            for i in answers:
                page.locator('input[name="choice"]').nth(i).check()
            page.locator('#next').click()
            expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
            back = page.locator('#answer-chapter-back')
            expect(back).to_be_visible()
            back.press('Enter')
            expect(page).to_have_url(url + target)
            body = page.locator(target)
            expect(body).to_be_focused()
            assert body.evaluate('(el) => {const top=el.getBoundingClientRect().top;return top>=0&&top<innerHeight;}')
            body.locator('.practice-link').click()
            expect(page.locator('#round-start')).to_have_text('继续第 1 题')
            expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
            page.locator('#next').click()
            expect(page.locator('#round-result')).to_be_visible()
            page.locator('#round-chapter-back').click()
            expect(page).to_have_url(url + target)
            expect(page.locator(target)).to_be_focused()
            page.locator(target).locator('.practice-link').click()
            q = parse_qs(urlsplit(page.url).query)
            assert q['from'] == [guide] and q['set'] == [guide], page.url
            page.locator('#filter').select_option('wrong')
            page.reload()
            expect(page.locator('#filter')).to_have_value('wrong')
            assert parse_qs(urlsplit(page.url).query)['from'] == [guide]
            expect(page.locator('#chapter-back')).to_contain_text('返回考纲')
            study_path = '/practice.html?' if slug == 'saa' else f'/track-practice.html?course={slug}&'
            page.goto(site + study_path + 'from=guide-99-99')
            expect(page.locator('#chapter-back')).not_to_contain_text('返回考纲')
            expect(page.locator('#answer-chapter-back')).to_be_hidden()
        assert not errors, errors
        assert not [r for r in blocked if r[0] != 'GET'], blocked
    print(f'Four courses: exact coverage task, answer/result, retained attempt & filter ({width}x{height} {mode})')


def empty_task_stays_in_scope(browser):
    # No published remote catalog: the two selected guide tasks have no bundled example.
    with browser.new_context(viewport={'width': 390, 'height': 840}) as ctx:
        chapter.hook(ctx, [])
        for coverage, guide in (('/saa-coverage.html', 'guide-3-3'), ('/track-coverage.html?course=dva', 'guide-3-2')):
            page = ctx.new_page()
            page.goto(site + coverage + '#' + guide)
            page.locator('#' + guide + ' .practice-link').click()
            expect(page.locator('#round-range')).to_contain_text('未加载此考点的代表题')
            expect(page.locator('#catalog-type')).to_have_value(guide)
            expect(page.locator('#round-start')).to_be_disabled()
            page.locator('#chapter-back').click()
            expect(page).to_have_url(site + coverage + '#' + guide)
            expect(page.locator('#' + guide)).to_be_focused()
            page.close()
    print('No catalog: clearly explains the missing examples and keeps the guide task, without unrelated questions')


if __name__ == '__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for w, h, mode in ((390, 840, 'dark'), (1280, 850, 'light')):
                run(browser, w, h, mode)
            empty_task_stays_in_scope(browser)
