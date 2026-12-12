"""Offline actual practice: supplemental SAA retry must stay local and optional."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("decision", Path(__file__).with_name("qa-decision-browser.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

GATE = """
(() => {
  const fetch=window.fetch.bind(window);
  window.exampleRequests=[];
  window.fixtureExampleGates=[];
  window.fetch=(url,options)=>{
    if (new URL(String(url),location).pathname!=='/saa-beginner.json') return fetch(url,options);
    const timestamp=performance.now(), response=fetch(url,options);
    return new Promise((resolve,reject)=>{
      const entry={started:timestamp};
      window.exampleRequests.push(entry);
      const abort=()=>{
        entry.timedOut=true;
        reject(options.signal.reason);
      };
      options.signal.addEventListener('abort',abort,{once:true});
      response.then(result=>{
        window.fixtureExampleGates.push(action=>{
          if (entry.timedOut) return false;
          options.signal.removeEventListener('abort',abort);
          if (action==='skip') {
            return result.json().then(value=>{
              delete value.entries['saa-v1-665'];
              resolve(new Response(JSON.stringify(value)));
              return true;
            });
          }
          resolve(action==='ok'?result:new Response('{}',{status:503}));
          return true;
        });
      },reject);
    });
  };
})();
"""


def prepare(ctx, mode, track):
    rows = qa.data(track)
    suffix = "665" if track == "saa" else "601"
    index = next(i for i,q in enumerate(rows) if q["id"] == f"{track}-v1-{suffix}")
    target = rows[index]
    if mode == "archive":
        archive = json.loads((qa.base.ROOT/"qa-archive-saa.json").read_text())
        target = next(q for q in archive if q["id"] == "saa-v1-053")
        assert target["id"] not in {row["id"] for row in rows}
    if mode == "stale":
        target["explanation"] += "（历史原解）"
    blocked, errors, requests = [], [], []
    qa.route_catalog(ctx, rows, track, blocked)
    ctx.add_init_script(GATE)
    if mode in ("history","archive"):
        key = "saa-practice-v1:guest:round-v1:active:all:all"
        draft = dict(round_id="retry-offline-fixture", category="all", filter_mode="all",
                     ids=[target["id"]], index=0, answers=[])
        ctx.add_init_script(f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(draft))});")
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on("request", lambda r:requests.append(r.url))
    page.on("pageerror", lambda err:errors.append(str(err)))
    page.goto(qa.base.ORIGIN+("/practice.html" if track=="saa" else "/track-practice.html?course=dop"))
    if track == "saa":
        gate(page,0,"hold")
        expect(page.locator("#round-start")).to_be_disabled()
        if mode=="timeout":
            page.wait_for_function("window.exampleRequests[0].timedOut")
        else:
            gate(page,0,"ok" if mode=="normal" else "error")
    expect(page.locator("#round-start")).to_be_enabled()
    expect(page.locator("#catalog-status")).to_contain_text(f"{len(rows)} 道原创题")
    page.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}",index)
    page.locator("#round-start").click()
    title=page.locator("#question-title")
    if mode=="archive":
        expect(title).to_have_text(target["prompt"])
    else:
        expect(title).to_contain_text("灾备库" if track=="saa" else "金丝雀")
    for wrong in qa.wrong_key(target):
        page.locator("#choices input").nth(wrong).check()
    page.locator("#next").press("Enter")
    expect(page.locator("#qa-answer-status")).to_have_text("答错了。")
    return page, blocked, errors, requests


def gate(page,index,action):
    page.wait_for_function("i=>window.fixtureExampleGates.length>i",arg=index)
    if action!="hold":
        assert page.evaluate("([i,a])=>window.fixtureExampleGates[i](a)",[index,action])


def check(page,mode,track):
    panel=page.locator("#qa-answer-content")
    notice=panel.locator(".qa-saa-example-retry")
    retry=panel.get_by_role("button",name="重试零基础示例")
    status=notice.get_by_role("status")
    heading=panel.locator(".qa-learning > h3")
    professional=panel.locator(".qa-beginner-professional")
    if mode in ("normal","stale","archive","dop"):
        if mode in ("normal","dop"):
            expect(panel.locator(".qa-worked-example")).to_be_visible()
        elif mode=="stale":
            expect(panel.locator(".qa-overview")).to_contain_text("（历史原解）")
        else:
            expect(panel.locator(".qa-overview")).to_be_visible()
        expect(notice).to_have_count(0)
        assert page.evaluate("window.exampleRequests.length") == (1 if track=="saa" else 0)
        return

    expect(status).to_contain_text("已有解析仍可看")
    expect(panel.locator(".qa-plain")).to_be_attached()
    expect(panel.locator(".qa-choices")).to_be_visible()
    expect(page.locator("#jump-to-reasons")).to_be_visible()
    assert page.evaluate("window.exampleRequests.length")==1  # no automatic retry while reading
    if mode == "history":
        page.locator("#next").press("Enter")
        page.locator("#round-result-history").click()
        page.locator("#round-history-list .round-review details > summary").first.press("Enter")
        expect(page.locator("#round-history-list .qa-overview").first).to_be_visible()
        expect(page.locator("#round-history-list .qa-saa-example-retry")).to_have_count(0)
        assert page.evaluate("window.exampleRequests.length")==1
        return
    retry.press("Enter")
    gate(page,1,"hold")
    expect(status).to_have_text("正在重试零基础示例…")
    expect(retry).to_be_focused()
    expect(retry).to_have_attribute("aria-disabled","true")
    for _ in range(3):
        page.keyboard.press("Enter")
    assert page.evaluate("window.exampleRequests.length")==2
    if mode in ("leave", "original"):
        if mode=="leave":
            page.locator("#next").press("Enter")
            expect(page.locator("#counter")).to_contain_text("第 2 /")
            expect(page.locator("#feedback")).to_be_hidden()
        else:
            page.locator("#back-to-question").press("Enter")
            expect(page.locator("#question-title")).to_be_focused()
        gate(page,1,"ok")
        if mode=="leave":
            expect(page.locator("#question-title")).to_be_focused()
            expect(panel.locator(".qa-learning")).to_have_count(0)
            expect(notice).to_have_count(0)
        else:
            expect(heading).to_have_text("零基础解析")
            expect(page.locator("#question-title")).to_be_focused()
            expect(notice).to_have_count(0)
        return
    if mode=="missing":
        gate(page,1,"skip")
        expect(status).to_contain_text("这道题的零基础示例暂不可用")
        expect(status).to_be_focused()
        expect(retry).to_have_count(0)
        expect(panel.locator(".qa-choices")).to_be_visible()
        return
    if mode=="plain-focus":
        plain=panel.locator(".qa-plain")
        panel.get_by_role("button",name="直接看大白话 ↓").press("Enter")
        summary=plain.locator("summary")
        expect(summary).to_be_focused()
        expect(summary).to_be_in_viewport()
        before=summary.bounding_box()["y"]
        gate(page,1,"ok")
        expect(heading).to_have_text("零基础解析")
        expect(summary).to_be_focused()
        expect(summary).to_be_in_viewport()
        expect(plain).to_have_attribute("open","")
        assert abs(summary.bounding_box()["y"]-before)<=2
        expect(notice).to_have_count(0)
        return
    if mode=="while-reading":
        jump=page.locator("#jump-to-reasons")
        jump.press("Enter")
        detail=panel.locator("#active-choice-review-title")
        expect(detail).to_be_focused()
        gate(page,1,"ok")
        expect(heading).to_have_text("零基础解析")
        expect(detail).to_be_focused()
        expect(professional).to_have_attribute("open","")
        expect(notice).to_have_count(0)
        return
    if mode=="failed-retry":
        gate(page,1,"error")
        expect(status).to_have_text("零基础示例还没载入。可继续查看已有解析，或再试一次。")
        expect(retry).to_be_enabled()
        expect(retry).to_be_focused()
        expect(panel.locator(".qa-overview")).to_be_visible()
        retry.press("Enter")
        gate(page,2,"ok")
    else:
        gate(page,1,"ok")
    expect(heading).to_have_text("零基础解析")
    expect(heading).to_be_focused()
    expect(heading).to_be_in_viewport()
    expect(panel.locator(".qa-worked-example")).to_contain_text("管理员也不能")
    expect(panel.locator(".qa-worked-example li")).to_have_count(3)
    expect(notice).to_have_count(0)
    expect(professional).not_to_have_attribute("open","")
    expect(page.locator("#qa-answer-status")).to_have_text("答错了。")


def run(browser, mode, track, width):
    with browser.new_context(viewport={"width":width,"height":780},color_scheme="dark",
                             is_mobile=width<600,has_touch=width<600) as ctx:
        page,blocked,errors,requests=prepare(ctx,mode,track)
        check(page,mode,track)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        example_urls=[url for url in requests if urlsplit(url).path=="/saa-beginner.json"]
        assert len(set(example_urls))<=1, example_urls
        assert len(example_urls)=={"dop":0,"normal":1,"stale":1,"archive":1,"history":1,"failed-retry":3}.get(mode,2),example_urls
    assert not blocked and not errors,(blocked,errors)
    print(f"{track} {width} {mode}: exact static request, fallback, focus and current-answer scope verified",flush=True)


def mock_stays_unaffected(browser):
    """Both built-in mock loads can fail exactly as before; no new retry appears."""
    rows, blocked, errors, requests = qa.data("saa"), [], [], []
    q = next(row for row in rows if row["id"]=="saa-v1-665")
    paper = next(p for p in qa.mock.PLAN["papers"] if q["id"] in p["ids"])
    index = paper["ids"].index(q["id"])
    with browser.new_context(viewport={"width":390,"height":840},color_scheme="dark") as ctx:
        qa.route_catalog(ctx,rows,"saa",blocked)
        ctx.add_init_script(GATE)
        page=ctx.new_page()
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.on("request",lambda r:requests.append(r.url))
        page.goto(qa.mock.URL)
        gate(page,0,"error")
        page.locator(f"#paper-start-{paper['id']}").click()
        gate(page,1,"error")
        expect(page.locator("#exam-title")).to_have_text(f"第 {paper['id']} 套")
        page.locator("#open-navigator").click()
        page.locator("#navigator button").nth(index).click()
        for wrong in qa.wrong_key(q):
            page.locator("#option-list input").nth(wrong).check()
        page.locator("#open-submit").click()
        page.get_by_role("button",name="确认交卷").click()
        expect(page.locator("#result-title")).to_contain_text("答对 0 / 65")
        item=page.locator("#review > li").filter(has_text=f"{index+1}. 答错")
        item.locator(":scope > details > summary").press("Enter")
        expect(item.locator(".qa-overview")).to_be_visible()
        expect(item.locator(".qa-choices")).to_be_visible()
        expect(page.locator(".qa-saa-example-retry")).to_have_count(0)
        assert page.evaluate("window.exampleRequests.length")==2
        assert len([u for u in requests if urlsplit(u).path=="/saa-beginner.json"])==2
    assert not blocked and not errors,(blocked,errors)
    print("public mock 390 double failure: original two requests only, full reasons and result, no practice retry",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for mode,track,width in [
            ("timeout","saa",390),("failed-retry","saa",1024),("while-reading","saa",390),
            ("plain-focus","saa",390),
            ("leave","saa",390),("original","saa",1024),("stale","saa",390),("normal","saa",1024),
            ("missing","saa",390),("history","saa",1024),("archive","saa",390),("dop","dop",390),
        ]:
            run(browser,mode,track,width)
        mock_stays_unaffected(browser)
