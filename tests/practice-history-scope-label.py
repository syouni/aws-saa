"""History labels describe the saved range, independent of current setup."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location("smoke",Path(__file__).with_name("practice-ui-smoke.py"))
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)


def history_labels(browser,track,width):
    prefix="saa-practice-v1:" if track=="saa" else f"study-lab:{track}:v1:"
    key=prefix+"guest:round-v1:history"
    # In both the course-level and direct chapter entry, retain older unknown
    # categories without misidentifying them as the currently selected chapter.
    if track=="saa":
        rows=[
            ("chapter-storage","all","章节相关题：存储 · 不限状态"),
            ("chapter-network","unanswered","章节相关题：网络 · 未做"),
            ("chapter-network","wrong","章节相关题：网络 · 错题"),
            ("chapter-unknown","all","chapter-unknown · 全部题目"),
            ("all","all","全部题目"),
            ("chapter-storage","wrong","章节相关题：存储 · 错题"),
        ]
        guide_urls=["/practice.html","/practice.html?from=storage&set=chapter-storage"]
    else:
        domain=json.loads((smoke.ROOT/f"track-{track}.json").read_text())["domains"][0]
        rows=[
            (domain["id"],"all",domain["title"]+" · 不限状态"),
            (domain["id"],"unanswered",domain["title"]+" · 未做"),
            ("chapter-storage","all","chapter-storage · 全部题目"),
            ("all","all","全部领域 · 全部题目"),
        ]
        guide_urls=[f"/track-practice.html?course={track}",
                    f"/track-practice.html?course={track}&set={domain['id']}"]
    raw=json.dumps([
        {"round_id":f"scope-label-{i}","completed_at":f"2026-12-09T01:{59-i:02d}:00Z",
         "filter_mode":status,"category":category,"total_count":1,"correct_count":1,
         "answers":[{"question_id":"saa-v1-053" if track=="saa" and i==len(rows)-1 else f"{track}-v1-505",
                     "selected":[0],"correct":True}]}
        for i,(category,status,_) in enumerate(rows)
    ],ensure_ascii=False)
    blocked,errors=[],[]
    with browser.new_context(viewport={"width":width,"height":780},color_scheme="dark") as c:
        c.route("**/*",lambda r:smoke.intercept(r,blocked))
        c.add_init_script(smoke.GUEST_SDK)
        c.add_init_script(f"localStorage.setItem({json.dumps(key)},{json.dumps(raw)});")
        p=c.new_page()
        p.on("pageerror",lambda err:errors.append(str(err)))
        for path in guide_urls:
            p.goto(smoke.ORIGIN+path)
            expect(p.locator("#filter")).to_be_enabled()
            labels=p.locator("#round-history-list > li summary .saa-round-history-meta > span")
            expect(labels).to_have_text([label for _,_,label in rows])
            expect(p.locator("#round-history-list > li summary .saa-round-history-recap strong")).to_have_text(["100%"]*len(rows))
            if track=="saa":
                archive=next(q for q in json.loads((smoke.ROOT/"qa-archive-saa.json").read_text()) if q["id"]=="saa-v1-053")
                archived=p.locator("#round-history-list > li > details").last
                archived.locator(":scope > summary").press("Enter")
                expect(archived.locator(".qa-history-item > summary")).to_contain_text(archive["prompt"][:25])
            assert p.evaluate("k=>localStorage.getItem(k)",key)==raw
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors and not blocked,(errors,blocked)
    print(f"{track} {width}px: exact history scope, answer-state filter, unknown legacy key and unchanged saved results",flush=True)

if __name__=="__main__":
    with sync_playwright() as pw,pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for slug,w in (("saa",320),("saa",390),("dva",390),("sap",1280),("dop",320)):
            history_labels(b,slug,w)
