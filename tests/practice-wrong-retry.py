"""Result-to-wrong-questions shortcut using real browser controls and offline fixture banks."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location("base", Path(__file__).with_name("practice-ui-smoke.py"))
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

def run(browser, slug, width):
    blocked=[]
    with browser.new_context(viewport={'width':width,'height':835}) as ctx:
        ctx.route('**/*',lambda route:base.intercept(route,blocked))
        ctx.add_init_script(base.GUEST_SDK)
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        path=('/practice.html?from=network&set=chapter-network&range=unanswered' if slug=='saa'
              else f'/track-practice.html?course={slug}&range=unanswered')
        page.goto(base.ORIGIN+path)
        correct=base.fallback_answers(slug)
        start=page.locator('#round-start')
        expect(start).to_be_enabled()
        start.click()
        n=3 if slug=='saa' else 20
        first_prompt=None
        for i in range(n):
            expect(page.locator('#counter')).to_contain_text(f'第 {i+1} / {n} 题')
            question=page.locator('#question-title').text_content()
            opts=page.locator('input[name=choice]')
            want=correct[question]
            if not i:
                first_prompt=question
                wrong=next(index for index in range(opts.count()) if index not in want)
                want=[*want[:-1],wrong]
            for index in want: opts.nth(index).check()
            page.locator('#next').click()
            expect(page.locator('#qa-answer-status')).to_have_text('答错了。' if not i else '答对了。')
            page.locator('#next').click()
        expect(page.locator('#round-result')).to_be_visible()
        expect(page.locator('#round-score-wrong')).to_have_text('1 题')
        if slug=='saa':
            expect(page.locator('#round-again')).to_be_disabled()
        retry=page.get_by_role('button',name='练本范围错题（1）')
        expect(retry).to_be_visible()
        retry.focus()
        retry.press('Enter')
        expect(page.locator('#filter')).to_have_value('wrong')
        expect(page.locator('#counter')).to_contain_text('第 1 / 1 题')
        expect(page.locator('#question-title')).to_be_focused()
        expect(page.locator('#question-title')).to_have_text(first_prompt)
        assert parse_qs(urlsplit(page.url).query)['range']==['wrong']
        if slug=='saa': expect(page.locator('#catalog-type')).to_have_value('chapter-network')
        opts=page.locator('input[name=choice]')
        wanted=correct[first_prompt]
        opts.nth(wanted[0]).check()
        page.reload()
        expect(page.locator('#question-title')).to_have_text(first_prompt)
        opts=page.locator('input[name=choice]')
        expect(opts.nth(wanted[0])).to_be_checked()
        for index in wanted: opts.nth(index).check()
        page.locator('#next').click()
        expect(page.locator('#qa-answer-status')).to_have_text('答对了。')
        page.locator('#next').click()
        expect(page.locator('#round-score-value')).to_have_text('100%')
        expect(retry).to_have_count(0)
        expect(page.locator('#round-history-list > li')).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    assert not blocked, blocked
    print(f'{slug} {width}px: a missed question → retry only it → reload draft → corrected, both rounds retained',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as b:
            for slug,width in (('saa',390),('dva',390),('sap',740),('dop',1280)):
                run(b,slug,width)
