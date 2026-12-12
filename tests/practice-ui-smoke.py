"""Offline cross-page smoke test for the shared practice engine."""
import json
import mimetypes
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8089"
CATALOG_PATHS = {"/rest/v1/saa_catalog_questions", "/rest/v1/study_cert_questions"}
GUEST_SDK = """
(() => {
  const append = Element.prototype.append;
  Element.prototype.append = function (...nodes) {
    const [node] = nodes;
    if (nodes.length === 1 && node?.tagName === "SCRIPT" && node.src.includes("supabase-js")) {
      window.supabase = {createClient: () => ({auth: {
        onAuthStateChange(callback) {
          setTimeout(() => callback("INITIAL_SESSION", null), 0);
          return {data: {subscription: {unsubscribe() {}}}};
        }
      }})};
      setTimeout(() => node.onload?.(), 0);
      return node;
    }
    return append.apply(this, nodes);
  };
})();
"""


def fallback_answers(track):
    if track == "saa":
        raw = subprocess.check_output(
            ["node", "-e",
             """global.window={};require('./practice-bank.js');
             const {displayFor}=require('./saa-plain.js');
             const rows=require('./saa-plain-explanations.json').entries;
             console.log(JSON.stringify(window.BANK.map((entry,i)=>{
               // Mirror the bundled question snapshot in practice.js: displayFor
               // also checks the original technical explanation, reasons and source.
               const q={id:entry[6]?.id||'saa-v1-'+String(i+1).padStart(3,'0'),
                 topic:entry[1],category:'warmup',prompt:entry[2],choices:entry[3],correct:entry[4],
                 explanation:entry[5],domain:entry[0],option_reasons:entry[6]?.option_reasons,
                 review_source:entry[6]?.review_source,exam_style_reviewed:entry[6]?.exam_style_reviewed===true};
               return [q.prompt,displayFor(q,rows[q.id]).prompt,q.correct];
             })))"""],
            cwd=ROOT, encoding="utf-8",
        )
        return {wording: answer for original, revised, answer in json.loads(raw)
                for wording in (original, revised)}
    raw = subprocess.check_output(
        ["node", "-e", """
           const track=process.argv[1], {displayFor}=require('./saa-plain.js');
           const rows=require('./'+track+'-plain-explanations.json').entries;
           const {questions}=require('./track-'+track+'.json');
           console.log(JSON.stringify(questions.map(q=>[q.prompt,displayFor(q,rows[q.id],track).prompt,q.correct])));
        """.strip(), track],
        cwd=ROOT, encoding="utf-8",
    )
    return {wording: answer for original, revised, answer in json.loads(raw)
            for wording in (original, revised)}


def intercept(route, blocked):
    request = route.request
    url = urlsplit(request.url)
    if (url.scheme, url.netloc) == ("http", "127.0.0.1:8089") and request.method == "GET":
        path = (ROOT / url.path.lstrip("/")).resolve()
        if path.is_relative_to(ROOT) and path.is_file():
            content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
            return route.fulfill(path=path, content_type=content_type)
    if url.hostname and url.hostname.endswith(".supabase.co") and url.path in CATALOG_PATHS:
        cors = {
            "Access-Control-Allow-Origin": ORIGIN,
            "Access-Control-Allow-Headers": "apikey,content-type,authorization",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
        }
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers=cors)
        if request.method == "GET":
            return route.fulfill(status=503, headers=cors, json={"error": "intentional offline fixture"})
    blocked.append((request.method, url.hostname, url.path))
    return route.abort()


def run_track(browser, track, width):
    blocked, errors = [], []
    answers = fallback_answers(track)
    page_url = "/practice.html" if track == "saa" else f"/track-practice.html?course={track}"
    with browser.new_context(viewport={"width": width, "height": 840}) as context:
        context.route("**/*", lambda route: intercept(route, blocked))
        context.add_init_script(GUEST_SDK)
        page = context.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(ORIGIN + page_url, wait_until="domcontentloaded")
        start = page.locator("#round-start")
        expect(start).to_be_enabled(timeout=8000)
        expect(page.locator("#catalog-status")).to_contain_text("本地基础题" if track == "saa" else "本站题库")
        start.click()
        for index in range(1, 21):
            expect(page.locator("#counter")).to_contain_text(f"第 {index} / 20 题")
            if track == "saa" and index <= 2:
                expect(page.locator("#question-title")).to_be_focused()
                assert page.evaluate("""() => ['counter','round-progress'].every(id => {
                    const rect = document.getElementById(id).getBoundingClientRect()
                    return rect.top >= 0 && rect.bottom <= innerHeight
                })"""), "Question number and progress should stay visible when opening a question"
            prompt = page.locator("#question-title").text_content()
            for choice in answers[prompt]:
                page.locator('input[name="choice"]').nth(choice).check()
            page.locator("#next").click()
            expect(page.locator("#qa-answer-status")).to_have_text("答对了。")
            page.locator("#next").click()
        expect(page.locator("#round-result-score")).to_contain_text("100%")
        page.locator("#round-result-history").click()
        review = page.locator("#round-history-list > li > details").first
        expect(review).to_have_attribute("open", "")
        expect(review.locator("summary").first).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "horizontal overflow"
    assert not errors, f"{track}: page errors {errors}"
    assert not blocked, f"{track}: unexpected or write requests blocked {blocked}"
    print(f"{track.upper()}: 20 answers, result and history passed ({width}px, offline)")


SIGNED_IN_SDK = GUEST_SDK.replace(
    'callback("INITIAL_SESSION", null)',
    'callback("INITIAL_SESSION", {user: {id: "fixture-a"}})',
).replace(
    '({auth: {',
    '''({
      from(table) {
        const query = {
          select: () => query, eq: () => query, order: () => query,
          range() {
            if (table !== 'study_practice_rounds') return Promise.resolve({data: []});
            return new Promise(resolve => window.fixtureHistoryReads.push(resolve));
          },
          upsert() { window.fixtureWrites += 1; return Promise.reject(Error('Unexpected fixture write')); },
        };
        return query;
      },
      auth: {''',
).replace(
    '  const append =',
    '  window.fixtureHistoryReads = []; window.fixtureWrites = 0;\n  const append =',
)


def run_signed_in_history(browser, width=390):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": width, "height": 840}) as context:
        context.route("**/*", lambda route: intercept(route, blocked))
        context.add_init_script(SIGNED_IN_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(ORIGIN + "/practice.html", wait_until="domcontentloaded")
        status = page.locator("#round-history-status")
        empty = page.locator("#round-history-empty")
        retry = page.locator("#round-history-retry")
        history = page.locator("#round-history-list > li")
        expect(status).to_have_text("正在同步成绩…")
        expect(empty).to_be_hidden(timeout=1000)
        page.evaluate("fixtureHistoryReads.shift()({error: new Error('offline')})")
        expect(status).to_contain_text("暂时未能同步")
        expect(empty).to_be_hidden()

        retry.press("Enter")
        expect(page.locator("#round-history-title")).to_be_focused()
        expect(status).to_have_text("正在同步成绩…")
        expect(empty).to_be_hidden()
        page.evaluate("fixtureHistoryReads.shift()({data: []})")
        expect(status).to_have_text("成绩随账号同步。")
        expect(empty).to_be_visible()
        expect(history).to_have_count(0)

        page.locator("#sync-now").click()
        expect(status).to_have_text("正在同步成绩…")
        expect(empty).to_be_hidden()
        page.evaluate('''fixtureHistoryReads.shift()({data: [{
          round_id: 'fixture-round-1', completed_at: '2026-12-09T02:15:00Z',
          filter_mode: 'all', category: 'all', total_count: 1, correct_count: 1,
          answers: [{question_id: 'saa-v1-001', correct: true, selected: [0]}]
        }]})''')
        expect(history).to_have_count(1)
        expect(empty).to_be_hidden()
        expect(history.locator("strong")).to_have_text("100%")
        assert page.evaluate("fixtureWrites") == 0, "Unexpected write on read-only history checks"
    assert not errors, f"SAA signed-in: page errors {errors}"
    assert not blocked, f"SAA signed-in: unexpected requests blocked {blocked}"
    print(f"SAA signed-in: loading, failure, confirmed empty, recovery passed ({width}px, offline)")


def run_keyboard_feedback(browser, width):
    blocked = []
    with browser.new_context(viewport={"width": width, "height": 840}) as context:
        context.route("**/*", lambda route: intercept(route, blocked))
        # The fallback question also has reviewed beginner material.
        context.add_init_script(GUEST_SDK + '\nMath.random=()=>0.824;')
        page = context.new_page()
        page.goto(ORIGIN + "/practice.html")
        next_button = page.locator("#next")
        page.locator("#round-start").press("Enter")
        page.locator('input[name="choice"]').first.focus()
        page.keyboard.press("Space")
        page.keyboard.press("Tab")
        expect(next_button).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#saa-feedback-title")).to_be_focused()
        expect(page.locator("#feedback .qa-beginner")).to_be_visible()
        expect(page.locator("#feedback .qa-beginner-professional > summary")).to_be_visible()
        expect(page.locator("#feedback .qa-source")).not_to_be_visible()
        controls = page.locator("#feedback").locator("a[href]:visible, summary:visible, button:visible")
        for i in range(controls.count()):
            page.keyboard.press("Tab")
            expect(controls.nth(i)).to_be_focused()
            assert page.evaluate("""() => {
                const pager = document.querySelector('.daily-pager')
                if (getComputedStyle(pager).position !== 'sticky') return true
                const focused = document.activeElement.getBoundingClientRect()
                return focused.top >= 0 && focused.bottom + 2 <= pager.getBoundingClientRect().top
            }"""), "The mobile pager should not cover the focused explanation link"
        page.keyboard.press("Tab")
        expect(next_button).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#question-title")).to_be_focused()
        expect(page.locator("#counter")).to_contain_text("第 2 / 20 题")
    assert not blocked, f"SAA keyboard: unexpected requests blocked {blocked}"
    print(f"SAA keyboard: answer → explanation controls → next question passed ({width}px, offline)")


def run_resume_round(browser, width):
    blocked = []
    answers = fallback_answers("saa")
    with browser.new_context(viewport={"width": width, "height": 840}) as context:
        context.route("**/*", lambda route: intercept(route, blocked))
        context.add_init_script(GUEST_SDK)
        page = context.new_page()
        page.goto(ORIGIN + "/practice.html")
        start, next_button = page.locator("#round-start"), page.locator("#next")
        title = page.locator("#question-title")
        first_choice = page.locator('input[name="choice"]').first
        start.press("Enter")
        for choice in answers[title.text_content()]:
            page.locator('input[name="choice"]').nth(choice).check()
        next_button.press("Enter")
        next_button.press("Enter")
        expect(page.locator("#counter")).to_contain_text("第 2 / 20 题")
        question = title.text_content()
        first_choice.check()
        page.reload(wait_until="domcontentloaded")
        expect(start).to_have_text("继续第 2 题")
        start.press("Enter")
        expect(title).to_be_focused()
        expect(title).to_have_text(question)
        expect(first_choice).to_be_checked()
        assert page.locator("#round-progress").evaluate("el=>el.value") == 1
        assert page.evaluate("""() => ['counter','round-progress'].every(id => {
            const rect = document.getElementById(id).getBoundingClientRect()
            return rect.top >= 0 && rect.bottom <= innerHeight
        })"""), "Question number and progress should stay visible on resume"
    assert not blocked, f"SAA resume: unexpected requests blocked {blocked}"
    print(f"SAA resume: stored draft, progress and visible question number passed ({width}px, offline)")


def main():
    executable = os.environ.get("BROWSER_EXECUTABLE")
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=executable) as browser:
            for track, width in (("saa", 320), ("dva", 390), ("sap", 912), ("dop", 1280)):
                run_track(browser, track, width)
            for width in (390, 1280):
                run_signed_in_history(browser, width)
                run_keyboard_feedback(browser, width)
                run_resume_round(browser, width)


if __name__ == "__main__":
    main()
