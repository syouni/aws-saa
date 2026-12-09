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
             "global.window={};require('./practice-bank.js');console.log(JSON.stringify(window.BANK))"],
            cwd=ROOT, encoding="utf-8",
        )
        return {question[2]: question[4] for question in json.loads(raw)}
    questions = json.loads((ROOT / f"track-{track}.json").read_text(encoding="utf-8"))["questions"]
    return {question["prompt"]: question["correct"] for question in questions}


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


def main():
    executable = os.environ.get("BROWSER_EXECUTABLE")
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=executable) as browser:
            for track, width in (("saa", 320), ("dva", 390), ("sap", 912), ("dop", 1280)):
                run_track(browser, track, width)


if __name__ == "__main__":
    main()
