"""Optional reviewer UX smoke test for a LOCAL offline HTML artifact; requires Playwright + Chromium."""

import argparse
import json
from pathlib import Path


def verify(root, chromium):
    from playwright.sync_api import sync_playwright

    outcomes = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium, headless=True)
        try:
            for w, h in ((1280, 800), (390, 844), (320, 568)):
                context = browser.new_context(
                    viewport={"width": w, "height": h}, offline=True
                )
                try:
                    page = context.new_page()
                    err = []
                    net = []
                    page.on("pageerror", lambda x: err.append(str(x)))
                    page.on(
                        "request",
                        lambda r: net.append(r.url)
                        if r.url.startswith(("https:", "http:"))
                        else None,
                    )
                    page.goto((root / "demo.html").as_uri())
                    assert (
                        page.locator("#title").inner_text() == "Both agree, both wrong"
                    )
                    assert "x = -3/2" in page.locator("#witness").inner_text()
                    buttons = page.get_by_role("button")
                    assert buttons.count() == 8
                    for i in range(8):
                        btn = buttons.nth(i)
                        btn.click()
                        assert btn.get_attribute("aria-pressed") == "true"
                        assert page.locator("#title").inner_text() == btn.inner_text()
                        assert page.locator("#img").evaluate(
                            "(img)=>img.complete && img.naturalWidth>10"
                        )
                    assert page.locator("#title").inner_text() == "Clean control"
                    assert page.evaluate(
                        "document.documentElement.scrollWidth<=window.innerWidth"
                    )
                    assert not net and not err, (net, err)
                    outcomes[str(w) + "x" + str(h)] = {
                        "working_previews": 8,
                        "external_requests": 0,
                        "javascript_errors": 0,
                        "horizontal_overflow": False,
                    }
                finally:
                    context.close()
        finally:
            browser.close()
    return outcomes


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--chromium", default="/usr/bin/chromium")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    out = (
        json.dumps(verify(Path(__file__).resolve().parent, a.chromium), indent=2) + "\n"
    )
    if a.out:
        a.out.write_text(out)
    print(out, end="")
