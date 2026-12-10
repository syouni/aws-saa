"""Offline homepage and account-link regression with the existing pinned Supabase browser SDK.

Set STUDY_SUPABASE_SDK to the pinned UMD file, and BROWSER_EXECUTABLE if needed.
All backend responses below are synthetic and all other network requests are blocked.
"""
import base64
import importlib.util
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
key = "aws-saa-site-auth-v1"
sdk = Path(os.environ["STUDY_SUPABASE_SDK"])
origin = base.ORIGIN
watch_initial = """
window.__guestVisible = false;
new MutationObserver(() => {
  if (document.querySelector('[data-account-view="guest"]:not([hidden])')) window.__guestVisible = true;
}).observe(document, {attributes:true, childList:true, subtree:true, attributeFilter:['hidden']});
"""


def session(expires_at):
    user = {
        "id": "4f5bf4c9-bd80-448a-823c-18f3f6590001", "aud": "authenticated",
        "role": "authenticated", "app_metadata": {}, "user_metadata": {},
        "email": "fixture@example.invalid", "created_at": "2026-01-01T00:00:00Z",
    }
    def b64(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
    return {
        "access_token": b64({"alg": "HS256", "typ": "JWT"}) + "." +
                        b64({"sub": user["id"], "exp": expires_at, "role": user["role"]}) + ".fixture",
        "refresh_token": "synthetic-fixture-only", "expires_at": expires_at,
        "expires_in": 3600, "token_type": "bearer", "user": user,
    }


def route_context(ctx, *, fail_sdk=False):
    stats = {"sdk": 0, "blocked": [], "auth": [], "catalog": []}
    def route(rt):
        req = rt.request
        u = urlsplit(req.url)
        if req.url.startswith(origin + "/") and u.path == "/":
            return rt.fulfill(path=base.ROOT / "index.html", content_type="text/html")
        if req.url.startswith(origin + "/") and u.path == "/fixture-state":
            return rt.fulfill(body="<title>Isolated storage producer</title>", content_type="text/html")
        if u.hostname == "cdn.jsdelivr.net" and u.path == "/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js":
            stats["sdk"] += 1
            if fail_sdk:
                return rt.abort()
            return rt.fulfill(path=sdk, content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"})
        if u.hostname and u.hostname.endswith(".supabase.co"):
            cors = {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Headers": "*",
                    "Access-Control-Allow-Methods": "GET,OPTIONS,POST"}
            if req.method == "OPTIONS":
                return rt.fulfill(status=204, headers=cors)
            if u.path == "/auth/v1/token" and req.method == "POST":
                stats["auth"].append("fixture-expired")
                return rt.fulfill(status=400, headers=cors, json={"error_code": "refresh_token_not_found", "msg": "Expired fixture"})
            if u.path in base.CATALOG_PATHS:
                stats["catalog"].append(u.path)
                return rt.fulfill(status=503, headers=cors, json={"error": "intentional offline fixture"})
            if u.path.startswith("/rest/v1/") and req.method == "GET":
                return rt.fulfill(status=200, headers=cors, json=[])
        return base.intercept(rt, stats["blocked"])
    ctx.route("**/*", route)
    return stats


def assert_guest(page):
    expect(page.get_by_role("link", name="登录", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="注册账号", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="我的账号", exact=True)).to_have_count(0)


def assert_member(page):
    expect(page.get_by_role("link", name="我的账号", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="登录", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="注册账号", exact=True)).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def run(browser, width):
    size = {"width": width, "height": 850}
    value = session(int(time.time())+3600)
    with browser.new_context(viewport=size) as ctx:
        stats = route_context(ctx)
        home = ctx.new_page()
        home.goto(origin + "/")
        assert_guest(home)
        assert stats["sdk"] == 0, "Don't fetch the SDK for a new guest"
        other = ctx.new_page()
        other.goto(origin + "/fixture-state")
        other.evaluate("([key,value])=>localStorage.setItem(key,JSON.stringify(value))", [key, value])
        assert_member(home)
        assert stats["sdk"] == 1
        ctx.add_init_script(watch_initial)
        home.reload()
        assert_member(home)
        assert not home.evaluate("window.__guestVisible"), "Known session flashed guest links"
        expect(home.get_by_role("link", name="我的账号")).to_have_attribute("href", "./account.html")
        home.get_by_role("link", name="我的账号").click()
        expect(home.locator("#account-member")).to_be_visible()
        expect(home.get_by_role("heading", name="我的账号")).to_be_visible()
        expect(home.locator("#account-email")).to_have_text("fixture@example.invalid")
        expect(home.locator("#round-start")).to_have_count(0)
        expect(home.get_by_role("button", name="退出登录")).to_be_visible()
        home.goto(origin + "/")
        assert_member(home)
        other.evaluate("key=>localStorage.removeItem(key)", key)
        assert_guest(home)
        assert not stats["blocked"], stats
        assert not stats["auth"], stats
    with browser.new_context(viewport=size) as ctx:
        stats = route_context(ctx, fail_sdk=True)
        ctx.add_init_script(f"localStorage.setItem({json.dumps(key)},JSON.stringify({json.dumps(value)}));\n" + watch_initial)
        page = ctx.new_page()
        page.goto(origin + "/")
        expect(page.get_by_role("link", name="账号入口", exact=True)).to_be_visible()
        expect(page.get_by_role("link", name="登录", exact=True)).to_have_count(0)
        assert not page.evaluate("window.__guestVisible")
        assert stats["sdk"] == 1 and not stats["blocked"]
    with browser.new_context(viewport=size) as ctx:
        stats = route_context(ctx)
        expired = session(int(time.time())-3600)
        ctx.add_init_script(f"localStorage.setItem({json.dumps(key)},JSON.stringify({json.dumps(expired)}));")
        page = ctx.new_page()
        page.goto(origin + "/")
        assert_guest(page)
        assert stats["auth"] == ["fixture-expired"], stats
        assert not stats["blocked"], stats
    print(f"{width}px: guest, cross-tab sign-in/sign-out, reload without flash, account link, offline and expired session", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for width in (390, 1280):
                run(browser, width)
