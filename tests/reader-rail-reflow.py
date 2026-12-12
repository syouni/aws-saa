"""Check real SAA/SAP reader rails and keyboard routes at enlarged text."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("chapter", Path(__file__).with_name("study-chapter-loop.py"))
chapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chapter)
base = chapter.base
routes = {
    "saa": ("/saa.html", "#network"),
    "sap": ("/track.html?course=sap", "#section-landingzone"),
}


def run(browser, slug, width, height, scale, theme):
    path, initial = routes[slug]
    errors, blocked = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme) as ctx:
        chapter.hook(ctx, blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        origin = base.ORIGIN + path
        page.goto(origin + initial)
        title = page.locator(initial + " > h2")
        expect(title).to_be_in_viewport()
        expect(page.locator(f'.reader-outline a[href="{initial}"]')).to_have_attribute("aria-current", "location")
        rail = page.locator(".reader-aside")
        outline = rail.locator(".reader-outline")
        summary = outline.locator(":scope > summary")
        links = outline.locator("nav a")
        if not outline.evaluate("e=>e.open"):
            summary.press("Enter")
        expect(outline).to_have_attribute("open", "")

        sizes = page.evaluate("""() => {
          const read = document.querySelector('.reader-layout');
          const side = document.querySelector('.reader-aside');
          const article = document.querySelector('.reader-article');
          const para = [...document.querySelector(location.hash).querySelectorAll('p')]
            .filter(p=>p.getBoundingClientRect().width && !p.closest('details:not([open])'))
            .sort((a,b)=>b.textContent.length-a.textContent.length)[0];
          const r = side.getBoundingClientRect(), a = article.getBoundingClientRect();
          const visible = x=> x.getBoundingClientRect().width > 0 && x.getBoundingClientRect().height > 0;
          // Individual line boxes must actually wrap within the chapter rail, not just their containers.
          const inside = [...side.querySelectorAll('a,summary')].filter(visible).every(el=>{
            const range = document.createRange();
            range.selectNodeContents(el);
            return [...range.getClientRects()].filter(line=>line.width>0)
              .every(line=>line.left>=r.left-1 && line.right<=r.right+1);
          });
          const heading = side.querySelector('.reader-outline > summary').getBoundingClientRect();
          const count = side.querySelector('.reader-outline > summary span').getBoundingClientRect();
          return {grid:read.getBoundingClientRect().width,rail:r.width,article:a.width,
            separate:r.right<=a.left || r.bottom<=a.top+1, position:getComputedStyle(side).position,
            prose:para.getBoundingClientRect().width / parseFloat(getComputedStyle(para).fontSize),
            lines:Math.round(para.getBoundingClientRect().height / parseFloat(getComputedStyle(para).lineHeight)),
            inside, countInside:count.bottom <= heading.bottom+1,
            over:document.documentElement.scrollWidth-innerWidth};
        }""")
        assert sizes["inside"] and sizes["countInside"] and sizes["separate"] and sizes["over"] <= 0, sizes
        if width <= 768:
            assert sizes["position"] == "static" and abs(sizes["article"] - sizes["rail"]) <= 1, sizes
        else:
            assert sizes["position"] == "sticky", sizes
            assert sizes["rail"] <= sizes["grid"] * .28 + 1 and sizes["article"] >= sizes["grid"] * .65, sizes
            if scale == 100:
                assert abs(sizes["rail"] - 248) <= 1, sizes
            else:
                assert sizes["prose"] >= (18 if width == 1024 else 22) and sizes["lines"] <= 5, sizes

        # Walk the actual chapter controls as a keyboard reader would. At large
        # text this traverses the internal scrollbar; the focused row never clips.
        summary.focus()
        expect(summary).to_be_focused()
        for link in links.all():
            page.keyboard.press("Tab")
            expect(link).to_be_focused()
            expect(link).to_be_in_viewport(ratio=.6)
            if width > 768:
                assert link.evaluate("""el=>{
                  const r=el.getBoundingClientRect(),b=el.closest('.reader-aside').getBoundingClientRect();
                  return r.top>=b.top-2 && r.bottom<=b.bottom+2;
                }"""), link.get_attribute("href")
        last = links.last
        target = last.get_attribute("href")
        page.keyboard.press("Enter")
        expect(page).to_have_url(origin + target)
        expect(page.locator(target + " > h2")).to_be_focused()
        expect(page.locator(target + " > h2")).to_be_in_viewport()
        expect(last).to_have_attribute("aria-current", "location")
        refs = rail.get_by_role("navigation", name="学习参考", exact=True)
        resource_link = refs.get_by_role("link", name="中文资料", exact=True)
        resource_link.focus()
        expect(resource_link).to_be_in_viewport()
        resource_link.press("Enter")
        expect(page).to_have_url(origin + "#resources")
        expect(page.locator("#resources > h2")).to_be_in_viewport()
        page.go_back()
        expect(page).to_have_url(origin + target)
        expect(last).to_have_attribute("aria-current", "location")

    assert not errors and not [req for req in blocked if req[0] != "GET"], (errors, blocked)
    print(f"{slug} {width}×{height}, {scale}% {theme}: rail {sizes['rail']:.0f}px, "
          f"prose {sizes['prose']:.1f}em; all chapter labels/number, Tab, resource and Back", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for course in routes:
                for viewport in ((768, 1024, 100, "dark"), (768, 1024, 200, "light"),
                                 (1024, 768, 100, "dark"), (1024, 768, 200, "light"),
                                 (1280, 850, 100, "light"), (1280, 850, 200, "dark"),
                                 (1600, 1000, 100, "light")):
                    run(browser, course, *viewport)
