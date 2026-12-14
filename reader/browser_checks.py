"""Browser regression checks against visible Japanese in the local reader."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

BOOK = "bookworm-01-prologue"
MONO = "monogatari-01-opening"


def glyph_point(locator):
    # Measure a painted text node, independently of the reader event target.
    return locator.evaluate("""node => {
      const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      let first = walker.nextNode();
      while (!first.length) first = walker.nextNode();
      const range = document.createRange();
      range.setStart(first, 0);
      range.setEnd(first, 1);
      const r = range.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2];
    }""")


def settle_layout(page):
    page.evaluate("new Promise(next => requestAnimationFrame(() => requestAnimationFrame(next)))")


def hover_at(page, locator):
    locator.scroll_into_view_if_needed()
    settle_layout(page)
    x, y = glyph_point(locator)
    page.mouse.move(x, y)
    expect(page.locator("#hover-card")).to_have_attribute("data-word", locator.get_attribute("data-word"))


def exercise_desktop(browser, base, screens, device_scale):
    context = browser.new_context(viewport={"width": 1410, "height": 925},
                                  device_scale_factor=device_scale, reduced_motion="reduce")
    attempted = []
    external = []
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/")
                  else (external.append(route.request.url), route.abort()))
    page = context.new_page()
    page.on("pageerror", lambda error: attempted.append(str(error)))
    page.goto(base)
    expect(page.locator("h1")).to_have_text("プロローグ")
    expect(page.locator("#side")).to_be_hidden()
    expect(page.locator("#hover-card")).to_be_hidden()
    expect(page.locator("ruby rt").first).to_have_text("もとす")
    page.evaluate("document.fonts.ready")
    first = page.locator(f'[id="{BOOK}.s001"] .lookup')
    repeated = first.filter(has_text="本").last
    more_books = page.locator(f'[id="{BOOK}.s002"] .lookup').get_by_text("本", exact=True)
    assert more_books.first.get_attribute("data-word") != repeated.get_attribute("data-word")
    hover_at(page, more_books.first)
    hover_at(page, repeated)
    for zoom in (1, 1.25, 2):
        page.evaluate("factor => document.body.style.zoom = factor", zoom)
        hover_at(page, first.first)
        hover_at(page, repeated)
        page.mouse.move(4, 10)
        expect(page.locator("#hover-card")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#hover-card")).to_be_hidden()
    page.evaluate("document.body.style.zoom = 1")
    previous = first.nth(1)
    hover_at(page, previous)
    hover_at(page, repeated)
    page.screenshot(path=str(screens / f"horizontal-{device_scale}x.png"))
    x, y = glyph_point(repeated)
    old = repeated.bounding_box()
    page.mouse.click(x, y)
    expect(page.locator("#side")).to_have_attribute("data-word", repeated.get_attribute("data-word"))
    assert abs(old["y"] - repeated.bounding_box()["y"]) < 1
    page.get_by_text("Word details", exact=True).click()
    expect(page.locator("#side-content")).to_contain_text("Dictionary form")
    page.get_by_role("button", name="Explain sentence").click()
    expect(page.locator("#side")).to_be_visible()
    published = page.request.get(base + "/chapter/" + BOOK).json()["notes"]
    expected = published[0]["translation"] if published else "Sentence notes are being prepared."
    expect(page.locator("#side")).to_contain_text(expected)
    page.keyboard.press("Escape")
    expect(page.locator("#side")).to_be_hidden()
    expect(repeated).to_be_focused()
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.dataset.word") != repeated.get_attribute("data-word")
    page.keyboard.press("Enter")
    expect(page.locator("#side")).to_be_visible()
    page.keyboard.press("Escape")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("localStorage.getItem('position:bookworm-01-prologue')?.endsWith('s001') === false")
    page.reload()
    expect(page.locator("#next button")).to_have_text("新しい生活 →")

    page.locator("#library summary").click()
    page.locator("#volume").select_option("monogatari-01")
    expect(page.locator(".vertical-rl")).to_be_visible()
    vfirst = page.locator(".vertical-rl .lookup").nth(3)
    hover_at(page, vfirst)
    page.locator(".vertical-rl").evaluate("node => node.scrollLeft = -node.scrollWidth")
    last = page.locator(".vertical-rl .lookup").last
    hover_at(page, last)
    rt = page.locator("rt").first
    rt.scroll_into_view_if_needed()
    settle_layout(page)
    x, y = glyph_point(rt)
    page.mouse.move(x, y)
    expect(page.locator("#hover-card")).to_have_attribute("data-word",
        rt.evaluate("node => node.closest('.lookup').dataset.word"))
    page.set_viewport_size({"width": 1040, "height": 740})
    hover_at(page, vfirst)
    page.screenshot(path=str(screens / f"vertical-{device_scale}x.png"))
    page.locator("#volume").select_option("bookworm-32")
    expect(page.locator("#source-view img")).to_be_visible()
    expect(page.locator("#message")).to_contain_text("original PDF")
    pdf_range = context.request.get(base + "/pdf/bookworm-32", headers={"Range": "bytes=0-99"})
    assert pdf_range.status == 206 and pdf_range.body().startswith(b"%PDF")
    assert not attempted, attempted
    assert not external, external
    context.close()


def exercise_touch(browser, base, screens):
    context = browser.new_context(viewport={"width": 390, "height": 820}, is_mobile=True,
                                  has_touch=True, device_scale_factor=2)
    page = context.new_page()
    page.goto(base)
    first = page.locator(".lookup").first
    first.tap()
    expect(page.locator("#side")).to_have_attribute("data-word", first.get_attribute("data-word"))
    page.get_by_role("button", name="Explain sentence").tap()
    expect(page.locator("#side")).to_be_visible()
    page.screenshot(path=str(screens / "touch.png"))
    page.set_viewport_size({"width": 820, "height": 390})
    expect(page.locator("#side")).to_be_visible()
    page.get_by_role("button", name="Close reading notes").tap()
    expect(page.locator("#side")).to_be_hidden()
    cdp = context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 175, "y": 320}]})
    for y in (290, 255, 205, 140):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": 175, "y": y}]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    expect(page.locator("#side")).to_be_hidden()
    context.close()


def exercise_bundle_states(browser, base):
    context = browser.new_context()
    page = context.new_page()
    payload = page.request.get(base + "/chapter/" + BOOK).json()
    packet = payload["packet"]
    vertical = page.request.get(base + "/chapter/" + MONO).json()["packet"]["sentences"]
    first, second = packet["sentences"][:2]
    words = [{"id": w["id"], "gloss": "Browser test"} for w in second["tokens"] if "id" in w]
    payload["notes"] = [{"id": second["id"], "translation": "Browser fixture",
                         "explanation": "Browser fixture", "citations": [first["id"]], "words": words}]
    url = base + "/chapter/" + BOOK
    # A browser fixture exercises the panel without publishing invented notes.
    page.route(url, lambda route: route.fulfill(json=payload))
    page.goto(base)
    token = page.locator(f'[id="{second["id"]}"] .lookup').first
    token.click(modifiers=["Shift"])
    expect(page.locator("#side")).to_contain_text("Browser fixture")
    page.get_by_text("Earlier in the chapter", exact=False).click()
    expect(page.locator("#side details p")).to_have_text(first["text"])
    page.get_by_role("button", name="Close reading notes").click()
    expect(token).to_be_focused()
    # Same-document transition between real PDF excerpts. The source pages
    # are separate and are intentionally combined only for this browser test.
    packet["sentences"] = [first, second, *vertical]
    page.reload()
    expect(page.locator(".region")).to_have_count(2)
    hover_at(page, page.locator(".horizontal-tb .lookup").first)
    hover_at(page, page.locator(".vertical-rl .lookup").first)
    for code in (404, 422):
        page.unroute(url)
        page.route(url, lambda route: route.fulfill(status=code))
        page.reload()
        expect(page.locator("#source-view img")).to_be_visible()
    context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8765")
    parser.add_argument("--screens", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temporary, sync_playwright() as p:
        screenshots = args.screens or Path(temporary)
        screenshots.mkdir(parents=True, exist_ok=True)
        browser = p.chromium.launch(channel="msedge")
        for scale in (1, 2):
            exercise_desktop(browser, args.base, screenshots, scale)
        exercise_touch(browser, args.base, screenshots)
        exercise_bundle_states(browser, args.base)
        browser.close()
    print("Browser checks passed")
