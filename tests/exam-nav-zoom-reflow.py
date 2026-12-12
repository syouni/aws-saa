"""Enlarged phone course navigation stays usable without taking four rows."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-chapter-loop.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
PATHS = {
    "saa": ("/saa.html", "learn"), "dva": ("/track.html?course=dva", "learn"),
    "sap": ("/track-practice.html?course=sap", "practice"),
    "dop": ("/track-coverage.html?course=dop", "coverage"),
}
MEASURE = """nav => {
    const courses=[...nav.querySelectorAll('[data-exam]')], bounds=nav.getBoundingClientRect();
    const positions=courses.map(node=>node.getBoundingClientRect());
    return {
      rows:new Set(positions.map(r=>Math.round(r.y))).size,
      labelsFit:courses.every(node=>{
        const box=node.getBoundingClientRect(), label=node.querySelector('strong').getBoundingClientRect();
        return label.left>=box.left&&label.right<=box.right+.5&&label.top>=box.top&&label.bottom<=box.bottom;
      }),
      hitTargets:positions.every(r=>r.width>=44&&r.height>=44),
      inside:positions.every(r=>r.left>=bounds.left-.5&&r.right<=bounds.right+.5),
      drawsFocus:!!nav.querySelector('a:focus-visible')&&getComputedStyle(document.activeElement).outlineStyle==='solid',
      font:getComputedStyle(courses[0].querySelector('strong')).fontSize,
    };
}"""


def run(browser, width, height, scale, theme, expected_rows, check_reader=False):
    blockers, errors = [], []
    with browser.new_context(viewport={"width": width, "height": height}, is_mobile=width <= 390,
                             has_touch=width <= 390, color_scheme=theme) as ctx:
        reader.hook(ctx, blockers)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        nav = page.locator('[data-exam-nav]')
        for track, (path, view) in PATHS.items():
            page.goto(reader.site + path)
            expect(nav).to_be_visible()
            expect(nav.locator('[data-exam][aria-current]')).to_have_attribute("data-exam", track)
            expect(nav.locator('[data-view][aria-current]')).to_have_attribute("data-view", view)
            first = nav.locator('a[data-exam]').first
            second = nav.locator('a[data-exam]').nth(1)
            first.focus()
            page.keyboard.press("Tab")
            expect(second).to_be_focused()
            geometry = nav.evaluate(MEASURE)
            assert all(geometry[k] for k in ('labelsFit', 'hitTargets', 'inside', 'drawsFocus')), geometry
            assert geometry["rows"] == expected_rows, (width, scale, track, geometry)
            assert geometry["font"] == ("25.6px" if scale == 200 else "12.8px"), geometry
        if check_reader:
            path = "/track-practice.html?course=sap"
            page.goto(reader.site + path)
            expect(page.locator("#round-start")).to_be_enabled()
            next_step = page.locator("#chapter-back")
            expect(next_step).to_be_in_viewport(ratio=.99)
            next_step.press("Enter")
            learn_url = "/track.html?course=sap#chapters"
            expect(page).to_have_url(reader.site + learn_url)
            expect(page.locator("#chapters")).to_be_in_viewport()
            page.keyboard.press("Tab")
            assert page.evaluate("document.querySelector('#chapters').contains(document.activeElement)")
            page.go_back()
            expect(page).to_have_url(reader.site + path)
            expect(nav.locator('[data-view][aria-current]')).to_have_attribute("data-view", "practice")
            page.go_forward()
            expect(page).to_have_url(reader.site + learn_url)
            expect(nav.locator('[data-view][aria-current]')).to_have_attribute("data-view", "learn")
        if width >= 320:
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors and not [r for r in blockers if r[0] != "GET"], (errors, blockers)
    print(f"{width}×{height} at {scale}% {theme}: {expected_rows} complete course rows; keyboard and target sizes intact", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            run(browser, 320, 740, 200, "dark", 2, check_reader=True)
            run(browser, 320, 740, 200, "light", 2, check_reader=True)
            run(browser, 260, 740, 200, "dark", 4)
            run(browser, 320, 667, 100, "light", 1)
            run(browser, 390, 780, 200, "light", 2)
            run(browser, 390, 780, 100, "dark", 1)
            run(browser, 1280, 900, 100, "light", 1)
