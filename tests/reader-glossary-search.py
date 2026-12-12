"""Glossary search and URL behavior on the real static and dynamic tutorials."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base
GLOSSARY = json.loads((base.ROOT / "study-glossary.json").read_text())


def hook(context, blocked, hold=None, glossary=None):
    def intercept(route):
        url = urlsplit(route.request.url)
        if url.hostname == "cdn.jsdelivr.net" and url.path in reader.cdn_assets:
            name, content_type = reader.cdn_assets[url.path]
            return route.fulfill(path=reader.assets / name, content_type=content_type)
        if hold is not None and url.path in ("/study-resources.json", "/study-glossary.json"):
            hold[url.path] = route
            return
        if glossary is not None and url.path == "/study-glossary.json":
            return route.fulfill(json=glossary)
        return base.intercept(route, blocked)
    context.route("**/*", intercept)
    context.add_init_script(base.GUEST_SDK)


def path(course):
    return "/saa.html" if course == "saa" else "/track.html?course=" + course


def settle(page):
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")


def search_to_anchor(browser, course, width, theme, pasted, anchor, target_text, total):
    with browser.new_context(viewport={"width": width, "height": 840}, color_scheme=theme) as ctx:
        blocked, errors = [], []
        hook(ctx, blocked)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + path(course) + "#glossary")
        field = page.get_by_role("searchbox", name="搜索术语")
        clear = page.get_by_role("button", name="清除", exact=True)
        count = page.locator("#" + field.get_attribute("aria-describedby"))
        expect(field).to_be_in_viewport()
        expect(clear).to_be_disabled()
        expect(count).to_have_text(f"显示 {total} / {total} 项")
        size = field.bounding_box()
        assert clear.bounding_box()["height"] >= 44
        assert size["height"] >= 44
        glossary = page.locator("#glossary")
        ids = glossary.locator("[id^='term-']").evaluate_all("rows => rows.map(row=>row.id)")
        assert len(ids) == len(set(ids)) == total, (course, ids)

        term = page.locator("#" + anchor)
        field.fill(pasted)
        expect(term).to_be_visible()
        expect(term).to_contain_text(target_text)
        expect(clear).to_be_enabled()
        field.fill("不存在的术语123")
        expect(count).to_have_text("没有匹配的术语，试试更短的关键词。")
        expect(term).not_to_be_visible()
        for dim in ("x", "y", "width"):
            assert abs(field.bounding_box()[dim] - size[dim]) < 2, (course, dim)

        field.press("Tab")
        expect(clear).to_be_focused()
        clear.press("Enter")
        expect(field).to_be_focused()
        expect(field).to_have_value("")
        expect(count).to_have_text(f"显示 {total} / {total} 项")
        field.fill(pasted)
        field.press("Escape")
        expect(field).to_be_focused()
        expect(field).to_have_value("")
        assert page.url.endswith("#glossary")

        field.fill("不存在的术语123")
        # Equivalent to clicking an existing in-page term link or using history.
        page.evaluate("value => {location.hash=value;}", anchor)
        expect(field).to_have_value("")
        expect(term).to_be_in_viewport()
        expect(page.locator('[data-view="glossary"]')).to_have_attribute("aria-current", "page")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        if course in ("saa", "dva"):
            login = page.locator("#reading-sync a")
            expect(login).to_be_visible()
            assert parse_qs(urlsplit(login.get_attribute("href")).query)["return"] == [path(course) + "#" + anchor]
            login.click()
            back = page.get_by_role("link", name="返回刚才的教程")
            expect(back).to_have_attribute("href", base.ORIGIN + path(course) + "#" + anchor)
            back.click()
            expect(term).to_be_in_viewport()

            other = "dva" if course == "saa" else "saa"
            open_other = page.locator(f'[data-exam="{other}"]')
            expect(open_other).to_have_attribute("href", "." + path(other) + "#glossary")
            open_other.click()
            expect(field).to_be_in_viewport()
            assert page.url == base.ORIGIN + path(other) + "#glossary"
        assert not blocked and not errors, (blocked, errors)
    print(f"{course} {width}px {theme}: pasted term, zero results, stable clear/focus, direct anchor and cross-course return", flush=True)


def late_assets(browser, target):
    blocked, errors, held = [], [], {}
    with browser.new_context(viewport={"width": 390, "height": 840}, color_scheme="dark") as ctx:
        hook(ctx, blocked, held)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + path("dva") + target, wait_until="domcontentloaded")
        for _ in range(120):
            if len(held) == 2:
                break
            page.wait_for_timeout(20)
        assert len(held) == 2, held
        input_ = page.locator("#glossary-search")
        anchor = page.locator("#term-ci-cd")
        if target == "#term-ci-cd":
            # A direct link scrolls once the index exists, even while the
            # earlier resources section is still loading.
            expect(anchor).to_have_count(0)
        elif target == "#glossary":
            expect(input_).to_have_count(0)
        else:
            raise AssertionError(target)
        base.intercept(held.pop("/study-glossary.json"), blocked)
        if target == "#term-ci-cd":
            focus_or_anchor = anchor
        else:
            focus_or_anchor = input_
            expect(input_).to_be_in_viewport()
            input_.fill("ＣＩ／ＣＤ。")
            expect(input_).to_be_focused()
        expect(focus_or_anchor).to_be_in_viewport()
        settle(page)
        y = focus_or_anchor.bounding_box()["y"]
        base.intercept(held.pop("/study-resources.json"), blocked)
        expect(page.locator("#resources ol li")).to_have_count(5)
        settle(page)
        assert abs(focus_or_anchor.bounding_box()["y"] - y) < 2, target
        if target == "#glossary":
            expect(input_).to_be_focused()
        else:
            expect(anchor).to_contain_text("CI/CD")
    assert not blocked and not errors, (blocked, errors)
    print(f"DVA late resource layout preserves active {target} position", flush=True)


def deferred_direct_link_respects_navigation(browser):
    blocked, held = [], {}
    with browser.new_context(viewport={"width": 390, "height": 840}) as ctx:
        hook(ctx, blocked, held)
        page = ctx.new_page()
        page.goto(base.ORIGIN + path("dva") + "#term-ci-cd", wait_until="domcontentloaded")
        for _ in range(120):
            if len(held) == 2:
                break
            page.wait_for_timeout(20)
        assert len(held) == 2
        page.keyboard.press("PageDown")
        page.wait_for_function("scrollY > 100")
        base.intercept(held.pop("/study-glossary.json"), blocked)
        base.intercept(held.pop("/study-resources.json"), blocked)
        alias = page.locator("#term-ci-cd")
        expect(alias).to_have_count(1)
        expect(page.locator("#resources ol li")).to_have_count(5)
        settle(page)
        expect(alias).not_to_be_in_viewport()
        assert page.url.endswith("#term-ci-cd")
    assert not blocked, blocked
    print("A user's scrolling before the glossary initializes beats the delayed cold-link correction", flush=True)


def alias_collision(browser):
    blocked = []
    with browser.new_context(viewport={"width": 390, "height": 840}) as ctx:
        copy = {**GLOSSARY, "dva": [*GLOSSARY["dva"], {**GLOSSARY["dva"][0], "term": "CI-CD", "anchor": "glossary-search"}]}
        hook(ctx, blocked, glossary=copy)
        page = ctx.new_page()
        page.goto(base.ORIGIN + path("dva") + "#glossary")
        terms = page.locator(".lab-glossary-card")
        expect(terms).to_have_count(29)
        expect(page.locator(".lab-glossary-card[id]")).to_have_count(0)
        expect(page.locator("#glossary-search")).to_have_count(1)
        assert not blocked, blocked
    print("Alias collision cannot insert duplicate IDs or discard readable glossary definitions", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        search_to_anchor(browser, "saa", 320, "dark", "SSE‑KMS", "term-sse-kms", "SSE-KMS", 61)
        search_to_anchor(browser, "dva", 390, "light", "ＣＩ／ＣＤ。", "term-ci-cd", "CI/CD", 28)
        search_to_anchor(browser, "sap", 1280, "light", "恢复点目标。", "term-rpo", "RPO", 43)
        search_to_anchor(browser, "dop", 390, "dark", "ＲＰＯ；", "term-rpo", "RPO", 31)
        late_assets(browser, "#term-ci-cd")
        late_assets(browser, "#glossary")
        deferred_direct_link_respects_navigation(browser)
        alias_collision(browser)
