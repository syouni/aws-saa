"""A same-entry refresh restores a result, but an account/range change must not."""
import importlib.util
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

SDK = base.SIGNED_IN_SDK.replace(
    'setTimeout(() => callback("INITIAL_SESSION", {user: {id: "fixture-a"}}), 0);',
    '''window.switchFixturePracticeAccount = (id) => callback(id ? "SIGNED_IN" : "SIGNED_OUT", id ? {user:{id}} : null);
       setTimeout(() => callback("INITIAL_SESSION", null), 0);''',
)


def run(browser, track, width, height, mode):
    path = '/practice.html?from=network&set=chapter-network&range=unanswered' if track == 'saa' \
           else f'/track-practice.html?course={track}&range=unanswered'
    url = base.ORIGIN + path
    errors, blocked = [], []
    with browser.new_context(viewport={'width': width, 'height': height}, color_scheme=mode) as ctx:
        ctx.route('**/*', lambda route: base.intercept(route, blocked))
        ctx.add_init_script(SDK)
        page = ctx.new_page()
        page.set_default_timeout(6500)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        start = page.locator('#round-start')
        expect(start).to_be_enabled()
        n = int(re.search(r'开始 (\d+) 题', start.text_content()).group(1))
        assert n == (3 if track == 'saa' else 20), n
        answers = base.fallback_answers(track)
        start.click()
        captured = None
        for i in range(n):
            question = page.locator('#question-title').text_content()
            options = page.locator('input[name="choice"]')
            right = answers[question]
            if not i:
                captured = question
                wrong = next(k for k in range(options.count()) if k not in right)
                right = [*right[:-1], wrong]
            for choice in right:
                options.nth(choice).check()
            page.locator('#next').click()
            expect(page.locator('#qa-answer-status')).to_have_text('答对了。' if i else '答错了。')
            page.locator('#next').click()
        expect(page.locator('#round-score-wrong')).to_have_text('1 题')
        before = page.locator('#round-score-value').text_content()
        history = page.locator('#round-history-list > li')
        expect(history).to_have_count(1)
        page.reload()
        expect(page.locator('#round-result')).to_be_visible()
        page.wait_for_function("() => {const y = document.querySelector('#round-result-title').getBoundingClientRect(); return y.top >= 0 && y.bottom <= innerHeight;}")
        expect(page.locator('#round-score-value')).to_have_text(before)
        expect(page.locator('#round-score-wrong')).to_have_text('1 题')
        expect(history).to_have_count(1)
        expect(page).to_have_url(url)
        page.locator('#round-result-history').press('Enter')
        expect(history.first.locator('details').first).to_have_attribute('open', '')
        expect(history.first.locator('.round-review').first).not_to_be_empty()
        # A separate entry at the same URL does not inherit the UI of this completed round.
        another = ctx.new_page()
        another.goto(url)
        expect(another.locator('#round-history-list > li')).to_have_count(1)
        expect(another.locator('#round-result')).to_be_hidden()
        another.close()
        # An account transition must not show or write the guest's completed round.
        page.evaluate("switchFixturePracticeAccount('fixture-b')")
        expect(page.locator('#sync-status')).to_have_text('已同步，可在另一台设备登录查看。')
        expect(page.locator('#round-result')).to_be_hidden()
        expect(history).to_have_count(0)
        assert page.evaluate('fixtureWrites') == 0
        page.evaluate('switchFixturePracticeAccount(null)')
        expect(history).to_have_count(1)
        expect(page.locator('#round-result')).to_be_visible()
        page.locator('#round-retry-wrong').click()
        expect(page.locator('#question-title')).to_have_text(captured)
        page.reload()
        expect(page.locator('#question-title')).to_have_text(captured)
        expect(page.locator('#round-result')).to_be_hidden()
        expect(history).to_have_count(1)
    assert not errors, errors
    assert not blocked, blocked
    print(f'{track}: reload, history, account separation and retry stay correct ({width}x{height} {mode})')


if __name__ == '__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for case in (('saa', 390, 840, 'dark'), ('dva', 390, 840, 'light'),
                         ('sap', 740, 350, 'dark'), ('dop', 1280, 850, 'light')):
                run(browser, *case)
