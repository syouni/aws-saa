"""Exercise background history paging with a synthetic signed-in account."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def record(n):
    return {
        "round_id": f"fixture-{n}", "completed_at": f"2026-12-09T02:{n:02d}:00Z",
        "filter_mode": "all", "category": "all", "total_count": 1, "correct_count": 1,
        "answers": [{"question_id": "saa-v1-525", "selected": [0], "correct": True}],
    }


def run(browser, width):
    blocked, errors = [], []
    with browser.new_context(viewport={"width":width,"height":840}) as context:
        context.route("**/*", lambda route: fixture.intercept(route,blocked))
        context.add_init_script(fixture.SIGNED_IN_SDK)
        page=context.new_page()
        page.set_default_timeout(5500)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(fixture.ORIGIN+"/practice.html",wait_until="domcontentloaded")
        history=page.locator('#round-history-list > li')
        sync=page.locator('#round-history-status')
        more=page.locator('#round-history-more')
        oldest=page.locator('details[data-round-id="fixture-1"]')

        def complete(rows, online=False):
            if online: page.evaluate("window.dispatchEvent(new Event('online'))")
            page.wait_for_function("fixtureHistoryReads.length === 1")
            page.evaluate("(rows)=>fixtureHistoryReads.shift()({data:rows})", rows)
            expect(sync).to_have_text("成绩随账号同步。")

        complete([record(i) for i in range(1,11)])
        expect(history).to_have_count(10)
        oldest.locator(':scope > summary').press('Enter')
        inside=oldest.locator('.qa-history-item > summary')
        inside.focus()
        expect(inside).to_be_focused()
        complete([record(11)], online=True)
        expect(oldest).to_have_count(0)
        expect(more).to_be_visible()
        expect(more).to_be_focused()
        more.press('Enter')
        expect(history).to_have_count(11)
        expect(oldest.locator(':scope > summary')).to_be_focused()
        complete([record(12)], online=True)
        expect(oldest.locator(':scope > summary')).to_be_focused()
        amended=record(1)
        amended['correct_count']=0
        amended['answers'][0].update(correct=False,selected=[1])
        complete([amended], online=True)
        expect(oldest.locator(':scope > summary')).to_be_focused()
        expect(oldest.locator(':scope > summary strong')).to_have_text('0%')
        # An async refresh must leave a user outside history where they were.
        start=page.locator('#round-start')
        start.focus()
        complete([record(13)], online=True)
        expect(start).to_be_focused()
        assert page.evaluate('fixtureWrites')==0
    assert not blocked and not errors, (blocked, errors)
    print(f"{width}px: displaced history focus recovers; retained and outside focus unchanged")


if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as browser:
            for width in (390,1280):
                run(browser,width)
