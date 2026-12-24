"""Exercise the browser workflow offline with synthetic samples. No USB required."""
from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
html = (root / "panel.html").read_text().replace("/* APP_JS */", (root / "panel.js").read_text())
defaults = dict(ranges=[[0, 2048, 4095]]*8, centered=11, invert=0, dead=20, margin=16, jitter=6)
state = dict(raw=[2047,2047,600,2047,1100,3200,2100,2000], output=[2047,2047,0,2047,300,3400,2100,2700],
             buttons=0, profile=defaults, unsaved=False)
calls = []
reads = []


def route(r):
    url = r.request.url
    if url == "http://localhost/":
        return r.fulfill(body=html,content_type="text/html")
    if url == "http://localhost/favicon.ico":
        return r.abort()
    assert url.startswith("http://localhost/")
    assert r.request.headers["x-local-session"] == "test"
    cmd = url.split("/")[-1]
    if cmd == "state":
        reads.append(cmd)
    else:
        calls.append(cmd)
        if cmd in ("preview", "save"):
            state.update(profile=json.loads(r.request.post_data), unsaved=cmd=="preview")
        else:
            assert cmd == "revert"
            state.update(profile=defaults, unsaved=False)
    r.fulfill(json=state)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, **({"channel":"chrome"} if "--chrome" in sys.argv else {}))
    p = browser.new_page(viewport={"width":1200,"height":1080})
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**/*",route)
    p.goto("http://localhost/#test")
    p.wait_for_selector("#next:enabled")
    p.click("#listen")
    p.evaluate("""() => {
      document.hasFocus = () => false;
      window.dispatchEvent(new Event('blur'));
    }""")
    p.get_by_text("Paused · focus this tab to resume").wait_for()
    p.wait_for_timeout(120)
    paused = len(reads)
    p.wait_for_timeout(550)
    assert len(reads) == paused
    assert p.locator("#listen").inner_text() == "Listen"
    p.evaluate("delete document.hasFocus")
    p.wait_for_selector("#next:enabled")
    assert len(reads) > paused
    assert p.locator(".btn").count() == 28
    assert p.locator("#lv").inner_text() == "0.0% / -100.0%"
    state.update(buttons=2)
    p.wait_for_selector("#b1.active")
    p.click("#listen")
    state.update(buttons=2,output=[2048,2046,0,2047,300,3400,2100,2700])
    p.wait_for_timeout(120)
    assert p.locator("#listen").inner_text() == "Cancel"
    state.update(buttons=0)
    p.wait_for_selector("#b1:not(.active)")
    state.update(buttons=2)
    p.get_by_text("SF · 2-way · B1 · Button 2",exact=False).wait_for()
    p.click("#listen")
    state.update(output=[2048,2046,0,2047,1420,3400,2100,2700])
    p.get_by_text("S1 knob · A4",exact=False).wait_for()
    p.click("#listen")
    p.click("#listen")
    p.get_by_text("Canceled.",exact=False).wait_for()
    for b in range(28):
        state.update(buttons=1<<b)
        p.wait_for_selector(f"#b{b}.active")
    state.update(buttons=0)
    p.wait_for_selector("#b27.done")
    p.get_by_text("28 / 28 checked").wait_for()
    if "--screenshot" in sys.argv:
        p.evaluate("identify('SF · 2-way · B1 · Button 2 in games that count from 1')")
        state.update(buttons=0x2184,output=[3276,2661,0,2047,1024,3684,3000,205])
        p.wait_for_selector("#b2.active")
        p.screenshot(path=str(root/"docs/panel.png"),full_page=True)
    p.click("#next")
    p.click("#next")
    p.evaluate("""() => {
      Object.defineProperty(document, 'hidden', {value: true, configurable: true});
      document.dispatchEvent(new Event('visibilitychange'));
    }""")
    p.get_by_text("Capture interrupted.",exact=False).wait_for()
    p.evaluate("delete document.hidden")
    p.wait_for_selector("#next:enabled")
    assert p.locator("#next").inner_text() == "Capture centers"
    p.click("#next")
    p.get_by_text("Measure the stops",exact=False).wait_for()
    p.click("#next")
    p.get_by_text("Still need both stops",exact=False).wait_for()
    state.update(raw=[500]*8)
    p.wait_for_timeout(200)
    state.update(raw=[3580]*8)
    p.get_by_text("8 / 8 swept").wait_for()
    p.click("#next")
    p.get_by_text("Verify the output",exact=False).wait_for()
    assert state["profile"]["ranges"][0] == [500,2047,3580]
    assert state["profile"]["ranges"][2] == [500,2040,3580]
    p.click("#next")
    p.get_by_text("Profile saved.",exact=False).wait_for()
    p.click("summary")
    p.check("#invert0")
    p.click("#preview")
    p.get_by_text("Preview applied.",exact=False).wait_for()
    assert state["profile"]["invert"] == 1
    p.click("#revert")
    p.wait_for_function("() => !document.querySelector('#invert0').checked")
    for width in (390,820,1280):
        p.set_viewport_size({"width":width,"height":900})
        assert p.evaluate("document.body.scrollWidth <= window.innerWidth")
    assert calls == ["preview","save","preview","revert"], calls
    assert not errors, errors
    browser.close()
    print("PASS: listen, button transitions, center, missing travel, sweep, preview, save, restore, mobile layout")
