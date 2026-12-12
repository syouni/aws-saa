"""Home learns/returns while the optional appearance-controls script is pending.

Run with BROWSER_EXECUTABLE as for home-catalog-entry.py. All resources local.
"""
import asyncio
import mimetypes
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8089"


async def run(browser, width, mode):
    released, requested = asyncio.Event(), asyncio.Event()
    writes, errors = [], []
    async with await browser.new_context(viewport={"width": width, "height": 780}, is_mobile=True,
                                         has_touch=True, color_scheme="light") as context:
        async def intercept(route):
            url = urlsplit(route.request.url)
            if route.request.method != "GET":
                writes.append(route.request.url)
            elif url.netloc == "127.0.0.1:8089":
                path = ROOT / (url.path.lstrip("/") or "index.html")
                if path.is_file():
                    if url.path == "/home.js":
                        requested.set()
                        await released.wait()
                        try:
                            return await route.abort()
                        except Exception:
                            return  # A real navigation may have canceled the held request.
                    return await route.fulfill(path=path, content_type=mimetypes.guess_type(path)[0])
            return await route.abort()

        await context.route("**/*", intercept)
        if mode in ("existing", "pending-account"):
            await context.add_init_script("""(() => {
                localStorage.setItem('study-lab-theme','dark');
                localStorage.setItem('study-lab-last-chapter-v1',JSON.stringify(
                    {course:'saa',id:'network',title:'网络：先理解请求走哪'}));
            })();""")
        if mode == "pending-account":
            await context.add_init_script("""(() => {
                localStorage.setItem('aws-saa-site-auth-v1','synthetic-only');
                window.supabase={createClient:()=>({auth:{
                    onAuthStateChange(){return {data:{subscription:{unsubscribe(){}}}};},
                    getSession(){return new Promise(()=>{});}
                }})};
            })();""")
        if mode == "blocked-storage":
            await context.add_init_script("""Object.defineProperty(window,'localStorage',{
                get(){throw new DOMException('Blocked by fixture','SecurityError');}
            });""")
        page = await context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            url = "/?from=legacy-bookmark#network" if mode == "legacy" else "/"
            await page.goto(ORIGIN + url, wait_until="commit")
            if mode == "legacy":
                # The initial redirect must not wait for the optional script at all.
                await expect(page).to_have_url(ORIGIN + "/saa.html#network")
                await expect(page.locator("#network > h2")).to_be_in_viewport()
            else:
                await asyncio.wait_for(requested.wait(), 5)
                await expect(page.get_by_role("heading", name="AWS 认证学习")).to_be_in_viewport()
                await page.wait_for_function("performance.getEntriesByName('first-contentful-paint').length===1")
                if mode == "pending-account":
                    await expect(page.locator("[data-account-nav]")).to_have_attribute("aria-busy", "true")
                    await expect(page.locator("[data-account-view=guest]").first).to_be_hidden()
                else:
                    await expect(page.locator("[data-account-view=guest]").first).to_be_visible()
                await expect(page.locator(".theme-wrap")).to_be_hidden()
                primary = page.locator("[data-place-link]")
                await expect(primary).to_be_in_viewport()
                if mode in ("existing", "pending-account"):
                    await expect(primary).to_have_text(re.compile("继续学习"))
                    await expect(primary).to_have_attribute("href", ORIGIN + "/saa.html#network")
                    await expect(page.locator("html")).to_have_attribute("data-theme", "dark")
                    await primary.focus()
                    await page.keyboard.press("Enter")
                    await expect(page).to_have_url(ORIGIN + "/saa.html#network")
                    await expect(page.locator("#network > h2")).to_be_in_viewport()
                elif mode == "failed":
                    released.set()
                    await page.wait_for_load_state()
                    await expect(primary).to_be_in_viewport()
                    await primary.tap()
                    await expect(page).to_have_url(ORIGIN + "/saa.html")
                else:
                    await primary.tap()
                    await expect(page).to_have_url(ORIGIN + "/saa.html")
                await expect(page.locator("h1")).to_have_text("一笔订单怎样在云上跑起来？")
        finally:
            released.set()
    assert not writes and not errors, (writes, errors)
    print(f"Cold home {width}px {mode}: original destination remains usable", flush=True)


async def main():
    async with async_playwright() as playwright:
        async with await playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for state in ((320, "first"), (390, "existing"), (320, "failed"), (390, "legacy"),
                          (390, "pending-account"), (320, "blocked-storage")):
                await run(browser, *state)


if __name__ == "__main__":
    asyncio.run(main())
