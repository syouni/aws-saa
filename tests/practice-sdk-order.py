"""Only the SDK download may move ahead of the practice readiness barrier."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)
SDK_URL = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js"
SDK_FIXTURE = r"""(() => {
  const baseline = Element.prototype.append;
  const boot = window.fixtureBoot = {downloads: 0, clients: 0, listeners: 0, reads: [], writes: 0, errors: 0, unhandled: 0};
  window.addEventListener('unhandledrejection', () => boot.unhandled++);
  Element.prototype.append = function (...nodes) {
    const [script] = nodes;
    if (this !== document.head || nodes.length !== 1 || script?.src !== SDK_ADDRESS)
      return baseline.apply(this, nodes);
    boot.downloads++;
    if (!INTERCEPT_OK) {
      script.addEventListener('error', () => boot.errors++, {once: true});
      return baseline.apply(this, nodes);
    }
    window.releaseFixtureSdk = () => {
      window.supabase = {createClient: () => {
        boot.clients++;
        return {
          auth: {onAuthStateChange(callback) {
            boot.listeners++;
            window.releaseFixtureSession = user => callback('INITIAL_SESSION', user ? {user:{id:'fixture-only'}} : null);
          }},
          from(table) {
            const query = {
              select: () => query, eq: () => query, order: () => query,
              range: () => { boot.reads.push(table); return Promise.resolve({data: []}); },
              upsert: () => { boot.writes++; return Promise.reject(Error('Unexpected synthetic write')); }
            };
            return query;
          }
        };
      }};
      script.onload();
    };
  };
})();"""


def gate(browser, track, width, theme, outcome):
    held, blocked, js_errors = {}, [], []
    sdk_ok = outcome in {"guest", "signed-in"}
    with browser.new_context(viewport={"width": width, "height": 805}, color_scheme=theme,
                             service_workers="block") as ctx:
        def route_handler(route):
            url = urlsplit(route.request.url)
            if route.request.url == SDK_URL:
                held["sdk"] = route
                return
            kind = None
            if url.netloc == urlsplit(smoke.ORIGIN).netloc:
                if url.path == f"/{track}-plain-explanations.json":
                    kind = "editorial"
                elif url.path == f"/qa-archive-{track}.json":
                    kind = "archive"
            if url.hostname and url.hostname.endswith(".supabase.co") and url.path in smoke.CATALOG_PATHS:
                if route.request.method == "GET":
                    kind = "catalog"
            if kind:
                assert kind not in held, kind
                held[kind] = route
                return
            return smoke.intercept(route, blocked)

        ctx.route("**/*", route_handler)
        # Success uses the standard client shape without invoking a production
        # SDK or auth service. Failure really exercises the script's error event.
        ctx.add_init_script(SDK_FIXTURE.replace("SDK_ADDRESS", repr(SDK_URL))
                            .replace("INTERCEPT_OK", "true" if sdk_ok else "false"))
        page = ctx.new_page()
        page.on("pageerror", lambda error: js_errors.append(str(error)))
        path = "/practice.html" if track == "saa" else "/track-practice.html?course=dva"
        page.goto(smoke.ORIGIN + path, wait_until="domcontentloaded")
        start, status = page.locator("#round-start"), page.locator("#round-range")
        filter_ = page.locator("#filter")

        def wait_held(*names):
            # Pump protocol messages without relying on wall-clock ordering.
            for _ in range(200):
                if all(name in held for name in names):
                    return
                page.wait_for_timeout(10)
            assert set(names) <= held.keys(), held.keys()

        def preparing():
            expect(start).to_have_text("准备中…")
            expect(start).to_be_disabled()
            expect(filter_).to_be_disabled()
            expect(status).to_have_text("正在读取题库和练习进度…")

        def inactive():
            preparing()
            assert page.evaluate("[fixtureBoot.clients,fixtureBoot.listeners,fixtureBoot.reads.length,fixtureBoot.unhandled]") == [0, 0, 0, 0]

        wait_held("catalog", "archive", "editorial", *([] if sdk_ok else ["sdk"]))
        page.wait_for_function("fixtureBoot.downloads === 1", timeout=2000)
        inactive()
        if outcome == "guest":
            page.evaluate("releaseFixtureSdk()")
            inactive()
        elif not sdk_ok:
            held.pop("sdk").abort("timedout" if outcome == "timeout" else "failed")
            page.wait_for_function("fixtureBoot.errors === 1")
            inactive()

        for remaining in ("catalog", "archive", "editorial"):
            smoke.intercept(held.pop(remaining), blocked)
            if remaining != "editorial":
                inactive()
        if outcome == "signed-in":
            inactive()
            page.evaluate("releaseFixtureSdk()")
        if sdk_ok:
            page.wait_for_function("fixtureBoot.listeners === 1")
            preparing()
            assert page.evaluate("fixtureBoot.clients === 1 && !fixtureBoot.reads.length")
            page.evaluate("(signed)=>releaseFixtureSession(signed)", outcome == "signed-in")
        expect(start).to_be_enabled()
        expect(filter_).to_be_enabled()
        if outcome == "signed-in":
            expect(page.locator("#account-page-link")).to_have_text("管理账号")
            expect(page.locator("#round-history-status")).to_have_text("成绩随账号同步。")
            assert page.evaluate("fixtureBoot.reads") == ["study_cert_attempts", "study_practice_rounds"]
        else:
            expect(page.locator("#sync-status")).to_have_text("游客模式 · 仅本机保存")
            assert page.evaluate("fixtureBoot.reads") == []
        if not sdk_ok:
            expect(page.locator("#auth-message")).to_have_text("账号服务暂时无法加载。仍可在本机练习。")
            assert page.evaluate("[fixtureBoot.clients,fixtureBoot.listeners]") == [0, 0]
        assert page.evaluate("[fixtureBoot.downloads,fixtureBoot.writes,fixtureBoot.unhandled]") == [1, 0, 0]
        assert not held
        assert not blocked and not js_errors, (blocked, js_errors)
    print(f"{track} {width}px {theme} {outcome}: SDK overlaps held assets, auth/filters wait, zero writes and unhandled errors", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        gate(browser, "saa", 390, "dark", "guest")
        gate(browser, "dva", 1280, "light", "signed-in")
        gate(browser, "saa", 1280, "light", "failed")
        gate(browser, "dva", 390, "dark", "timeout")
