"""Verify chapter actions win hit-testing against the fixed exam-navigation shortcut."""
import importlib.util
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location("loop",Path(__file__).with_name("study-chapter-loop.py"))
loop=importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)

def run(browser,width,height,mode):
    with browser.new_context(viewport={'width':width,'height':height},color_scheme=mode) as ctx:
        blocked=[]
        loop.hook(ctx,blocked)
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        for route,chapter,sel in (
            ('/saa.html','network','.saa-mark'),
            ('/track.html?course=dva','section-dva-lesson-1','.lab-chapter-actions button'),
            ('/track.html?course=sap','section-hybrid','.lab-chapter-actions button'),
            ('/track.html?course=dop','section-sdlc','.lab-chapter-actions button'),
        ):
            page.goto(loop.site+route+'#'+chapter)
            button=page.locator('#'+chapter+' '+sel)
            expect(button).to_be_enabled()
            expect(button).to_have_attribute('aria-pressed','false')
            shortcut=page.locator('.exam-nav-back')
            # It's still available when not covering the chapter action.
            button.evaluate("el => window.scrollBy(0, el.getBoundingClientRect().bottom - (innerHeight - 235))")
            expect(shortcut).to_be_visible()
            # Scroll naturally just enough to reveal the end-of-chapter button at the bottom edge.
            button.evaluate("el => window.scrollBy(0, el.getBoundingClientRect().bottom - (innerHeight - 15))")
            # The normal shortcut now sits in the edge gutter. Exercise the
            # retained safety fallback with a real overlap of the present box.
            if width < 700:
                right=button.evaluate("el=>innerWidth-(el.getBoundingClientRect().x+el.offsetWidth/2)-22")
                shortcut.evaluate("(el,right)=>{el.style.right=right+'px';window.dispatchEvent(new Event('resize'));}",right)
                expect(shortcut).to_have_attribute('data-yield-to-reader','')
                expect(shortcut).to_be_hidden()
            page.wait_for_function("""selector => {
               const el=document.querySelector(selector),rect=el?.getBoundingClientRect();
               return rect && document.elementFromPoint(rect.left+rect.width/2,
                 rect.top+rect.height/2)?.closest('button')===el;
            }""",arg='#'+chapter+' '+sel,timeout=4000)
            hit=button.evaluate("""el => {
               const rect=el.getBoundingClientRect(),x=rect.left+rect.width/2,y=rect.top+rect.height/2;
               return {x,y,hits:document.elementFromPoint(x,y)?.closest('button')===el};
            }""")
            assert hit['hits'], (route,hit)
            page.mouse.click(hit['x'],hit['y'])
            expect(button).to_have_attribute('aria-pressed','true')
            shortcut.evaluate("el=>el.style.removeProperty('right')")
            button.evaluate("el => window.scrollBy(0, el.getBoundingClientRect().bottom - (innerHeight - 235))")
            expect(shortcut).to_be_visible()
            # Keyboard use of the helper still lands at the main exam chooser.
            shortcut.focus()
            expect(shortcut).to_be_focused()
            shortcut.press('Enter')
            expect(page.locator('#exam-navigation')).to_be_focused()
        assert not errors,errors
        assert not [r for r in blocked if r[0]!='GET'],blocked
    print(f'{width}×{height} {mode}: real chapter click wins for four courses and floating helper still keyboard-focusable',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as b:
            for width,height,mode in ((390,840,'light'),(390,690,'dark'),(740,350,'dark'),(1280,860,'light')):
                run(b,width,height,mode)
