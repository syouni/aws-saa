"""Exact official-link destination without internet access, and same answer after closing it."""
import importlib.util
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright

root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("decisions",root/"tests/qa-decision-browser.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
cases={"saa":953,"dva":518,"sap":541,"dop":509}
STORE="""() => JSON.stringify(Object.entries(localStorage)
        .filter(([k])=>k.startsWith('saa-practice-v1:')||k.startsWith('study-lab:')).sort())"""
SCROLL="""e=>{const r=e.getBoundingClientRect(), focus=document.activeElement===e;
      const x=Math.max(1,Math.min(innerWidth-1,r.left+r.width/2)),y=Math.max(1,Math.min(innerHeight-1,r.top+r.height/2));
      return {y:Math.round(r.y),height:Math.round(r.height),yPage:scrollY,focus,hit:e.contains(document.elementFromPoint(x,y)),
              width:Math.round(r.width), overflow:document.documentElement.scrollWidth-innerWidth};}"""

def run(browser,course,width,height,theme,full_history,input_mode):
    rows=qa.data(course)
    pos=next((i for i,r in enumerate(rows) if r["id"]==f"{course}-v1-{cases[course]}"))
    q=rows[pos]
    by_id={item["id"]:item for item in rows}
    overlay=json.loads((root/f"{course}-plain-explanations.json").read_text())["entries"]
    expected=overlay[q["id"]].get("reviewSource",q["review_source"])
    route="/practice.html" if course=="saa" else f"/track-practice.html?course={course}"
    results,blocked,errors,docs=[],[],[],[]
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             has_touch=width<600,is_mobile=width<600) as c:
        qa.route_catalog(c,rows,course,blocked)
        def stub_document(r):
            u=urlsplit(r.request.url)
            assert r.request.method=="GET"
            assert u.hostname in ("aws.amazon.com","docs.aws.amazon.com","awsstatic.com") or u.hostname.endswith(".awsstatic.com")
            docs.append(r.request.url)
            return r.fulfill(status=200,content_type="text/html",
                 body="<doctype html><title>Local reference placeholder</title><main><h1>Official destination intercepted locally</h1></main>")
        c.route(re.compile(r"^https://(?:aws\.amazon\.com|docs\.aws\.amazon\.com|(?:[a-z0-9.-]+\.)?awsstatic\.com)/"),stub_document)
        p=c.new_page();p.set_default_timeout(7000)
        p.on("pageerror",lambda err:errors.append(str(err)))
        p.goto(qa.base.ORIGIN+route)
        expect(p.locator("#catalog-status")).to_contain_text(f"{len(rows)} 道原创题")
        p.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}",pos)
        p.locator("#round-start").press("Enter")
        title=p.locator("#question-title")
        expect(title).to_be_focused()
        round_state=lambda: p.evaluate("""() => JSON.parse(Object.entries(localStorage).find(([k])=>k.includes(':active:all:all'))[1])""")
        assert round_state()["ids"][0]==q["id"],(course,q["id"],round_state()["ids"][0])
        choices=p.locator("#choices input")
        for i in qa.wrong_key(q): choices.nth(i).press("Space")
        next_=p.locator("#next")
        next_.press("Enter")
        expect(p.locator("#qa-answer-status")).to_have_text("答错了。")
        prompt=title.text_content()

        def reference(panel, shortcut, name):
            detail=panel.locator(".qa-beginner-professional")
            expect(detail).not_to_have_attribute("open","")
            link=detail.locator(".qa-source")
            expect(link).to_be_hidden()
            if input_mode=="tap":
                shortcut.tap()
            else:
                shortcut.press("Enter")
            expect(detail).to_have_attribute("open","")
            expect(detail.locator("summary")).to_be_focused()
            expect(link).to_be_visible()
            expect(link).to_have_attribute("target","_blank")
            expect(link).to_have_attribute("href",expected)
            assert set(link.get_attribute("rel").split())=={"noopener","noreferrer"}
            text=link.inner_text()
            accessible=link.get_attribute("aria-label") or text
            assert "新标签页" in text,(name,text)
            expect(link).to_have_accessible_name("AWS 官方文档 · 新标签页")
            if input_mode=="tap":
                link.scroll_into_view_if_needed()
            else:
                p.keyboard.press("Tab")
                expect(link).to_be_focused()
            expect(link).to_be_in_viewport(ratio=.94)
            before=link.evaluate(SCROLL)
            assert before["hit"] and before["overflow"]==0,before
            snapshots=[p.url,p.evaluate(STORE),detail.get_attribute("id"),detail.inner_text()]
            with c.expect_page() as event:
                if input_mode=="tap":link.tap()
                else:p.keyboard.press("Enter")
            doc=event.value
            expect(doc).to_have_url(expected)
            expect(doc.get_by_role("heading",name="Official destination intercepted locally")).to_be_visible()
            assert doc.evaluate("window.opener === null")
            assert len(c.pages)==2
            can_return=doc.evaluate("history.length")
            doc.close()
            expect(link).to_be_focused()
            expect(detail).to_have_attribute("open","")
            after=link.evaluate(SCROLL)
            assert after["hit"] and abs(before["yPage"]-after["yPage"])<=2,(before,after)
            assert [p.url,p.evaluate(STORE),detail.get_attribute("id"),detail.inner_text()]==snapshots
            results.append(dict(section=name,href=expected,text=text,accessible=accessible,before=before,after=after,
                                initial_popup_history=can_return))

        reference(p.locator("#qa-answer-content"),p.locator("#jump-to-reasons"),"active-reviewed-answer")
        expect(title).to_have_text(prompt)
        expect(p.locator("#qa-answer-status")).to_have_text("答错了。")
        if full_history:
            ids=round_state()["ids"]
            next_.press("Enter")
            for j,id_ in enumerate(ids[1:],1):
                expect(p.locator("#counter")).to_contain_text(f"第 {j+1} / {len(ids)}")
                for i in by_id[id_]["correct"]: choices.nth(i).press("Space")
                next_.press("Enter")
                expect(p.locator("#qa-answer-status")).to_have_text("答对了。")
                next_.press("Enter")
            expect(p.locator("#round-score-value")).to_have_text("95%")
            p.locator("#round-result-history-wrong").press("Enter")
            item=p.locator(".qa-history-item:visible").first
            item.locator(":scope > summary").press("Enter")
            panel=item.locator(":scope > .qa-explanation")
            reference(panel,panel.locator(".qa-learning-jump"),"history-wrong-answer")
            expect(item).to_have_attribute("open","")
            expect(p.locator("#round-score-value")).to_have_text("95%")
            p.get_by_role("checkbox",name="只看错题").uncheck()
            right_group=p.locator('.saa-review-group[data-outcome="right"]')
            for j,id_ in enumerate(ids[1:]):
                if not (overlay.get(id_,{}).get("reviewSource") or by_id[id_].get("review_source")):
                    continue
                right=right_group.locator(".qa-history-item").nth(j)
                right.locator(":scope > summary").press("Enter")
                link=right.locator(".qa-source")
                expect(link).to_have_count(1)
                expect(link).to_have_text("核对考点：AWS 官方文档")
                assert not link.get_attribute("aria-label")
                break
            else:
                raise AssertionError("expected a current correct history answer with an official source")
    assert not errors and not blocked,(errors,blocked)
    assert docs==[expected]*len(results),docs
    print(json.dumps(dict(course=course,question=q["id"],profile=[width,height,theme,input_mode],refs=results),
                     ensure_ascii=False),flush=True)

if __name__=="__main__":
    with sync_playwright() as pw,pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for key in cases:
            run(b,key,320,667,"dark",True,"keyboard")
            run(b,key,390,780,"light",False,"tap")
