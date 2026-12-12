"""Read-only cross-scope SAA cue; never changes the generic Start or a saved round."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
GATE = base.GUEST_SDK.replace(
    'setTimeout(() => callback("INITIAL_SESSION", null), 0);',
    'window.r60SettleGuest=()=>callback("INITIAL_SESSION", null);',
)
SAA_ALL = "/practice.html"
SOURCE = "/practice.html?set=chapter-storage&from=storage"
PARTIAL = dict(round_id="r60-safe-cue", category="chapter-storage", filter_mode="all",
               ids=["saa-v1-527", "saa-v1-528", "saa-v1-540", "saa-v1-541"], index=2,
               answers=[dict(question_id="saa-v1-527", selected=[0], correct=True),
                        dict(question_id="saa-v1-528", selected=[0], correct=True)],
               draft=dict(id="saa-v1-540", selected=[0]))
DAY = "saa-practice-v1:"


def values(uid, mode, status):
    prefix = DAY + uid + ":round-v1:"
    prefs = {"category": "chapter-storage", "filter": status}
    round_ = json.loads(json.dumps(PARTIAL))
    round_["filter_mode"] = status
    if mode == "old":
        round_["ids"][3] = "saa-v1-053"  # specifically an archived SAA identifier
    if mode == "unavailable":
        round_["ids"][3] = "saa-v1-999"
    if mode == "invalid":
        round_["answers"][1]["question_id"] = "saa-v1-527"
    if mode == "unstarted":
        round_["index"] = 0
        round_["answers"] = []
        round_["draft"] = {"id": round_["ids"][0], "selected": [0]}
    return (prefix + "range", json.dumps(prefs)),         (prefix + "active:chapter-storage:" + status, json.dumps(round_))


def run(browser, mode, width=390, theme="light"):
    blocked, errors = [], []
    storage_for = "fixture-b" if mode == "other-user" else "fixture-a" if mode == "same-user" else "guest"
    status = "unanswered" if mode == "filtered" else "all"
    prefs, draft = values(storage_for, mode, status)
    direct = SOURCE if mode == "same-source" else "/track-practice.html?course=dva" if mode == "cross-course" else SAA_ALL
    with browser.new_context(viewport={"width": width, "height": 780}, color_scheme=theme,
                             is_mobile=True, has_touch=True, service_workers="block") as context:
        def route(rt):
            u = urlsplit(rt.request.url)
            if u.netloc == "127.0.0.1:8089" and u.path == "/fixture-peer":
                return rt.fulfill(body="<title>Disposable storage fixture</title>", content_type="text/html")
            return base.intercept(rt, blocked)
        context.route("**/*", route)
        if mode in {"other-user", "same-user"}:
            context.add_init_script(base.SIGNED_IN_SDK)
        elif mode == "pending":
            context.add_init_script(GATE)
        elif mode != "sdk-failed":
            context.add_init_script(base.GUEST_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Prepare only this disposable browser origin, and don't reseed after navigation.
        page.goto(base.ORIGIN + "/fixture-peer")
        if mode != "no-recent":
            page.evaluate("pair=>localStorage.setItem(...pair)", prefs)
        if mode != "missing":
            page.evaluate("pair=>localStorage.setItem(...pair)", draft)
        page.goto(base.ORIGIN + direct)
        cue = page.locator("#saa-chapter-resume")
        start = page.locator("#round-start")
        if mode == "pending":
            expect(start).to_be_disabled()
            expect(cue).to_be_hidden()
            page.wait_for_function("typeof window.r60SettleGuest==='function'")
            page.evaluate("window.r60SettleGuest()")
        expect(start).to_be_enabled()
        if mode == "sdk-failed":
            expect(page.locator("#practice-account-notice")).to_be_visible()
        if mode == "same-source":
            expect(start).to_have_text("继续第 3 题")
        elif mode == "cross-course":
            expect(cue).to_have_count(0)
        else:
            expect(start).to_have_text("开始 20 题")
        if mode in {"same-user", "pending", "filtered", "remove", "take-general"}:
            href = SOURCE + ("&range=unanswered" if status == "unanswered" else "")
            expect(cue).to_have_attribute("href", "." + href)
            expect(cue).to_have_text("「存储」还有未完成的章节练习，继续第 3 题")
            expect(cue).to_be_in_viewport()
            assert cue.bounding_box()["height"] >= 44
            assert page.evaluate("key=>localStorage.getItem(key)", draft[0]) == draft[1]
            if mode == "remove":
                with context.expect_page() as peer_info:
                    page.evaluate("() => window.open('/fixture-peer')")
                peer = peer_info.value
                peer.evaluate("key=>localStorage.removeItem(key)", draft[0])
                expect(cue).to_be_hidden()
                expect(start).to_have_text("开始 20 题")
            elif mode == "take-general":
                start.press("Enter")
                expect(page.locator("#catalog-type")).to_have_value("all")
                expect(page.locator("#counter")).to_contain_text("第 1 / 20 题")
                expect(cue).to_be_hidden()
                assert page.evaluate("key=>localStorage.getItem(key)", draft[0]) == draft[1]
            else:
                cue.press("Enter")
                expect(page).to_have_url(base.ORIGIN + href)
                if mode == "pending":
                    page.wait_for_function("typeof window.r60SettleGuest==='function'")
                    page.evaluate("window.r60SettleGuest()")
                expect(start).to_have_text("继续第 3 题")
                expect(page.locator("#filter")).to_have_value(status)
                expect(page.locator("#choices input").first).to_be_checked()
                expect(cue).to_be_hidden()
                assert page.evaluate("key=>localStorage.getItem(key)", draft[0]) == draft[1]
        else:
            expect(cue).to_be_hidden()
        if mode in {"same-user", "other-user"}:
            assert page.evaluate("window.fixtureWrites") == 0
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors and not [r for r in blocked if r[0]!="GET"], (errors,blocked)
    print(f"{mode}, {width}px {theme}: bounded cue, original scope and account isolation", flush=True)


if __name__ == "__main__":
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for mode in ("same-user", "other-user", "pending", "sdk-failed", "filtered", "missing", "no-recent",
                         "old", "unavailable", "invalid", "unstarted", "same-source", "cross-course", "remove", "take-general"):
                run(browser, mode, 320 if mode in {"pending", "take-general", "same-user"} else 390,
                    "dark" if mode in {"pending", "take-general", "same-user"} else "light")
