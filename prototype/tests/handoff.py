from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1320, "height": 980})
    p.set_default_timeout(20000)
    p.route(
        "http://localhost/",
        lambda r: r.fulfill(path="dist/Mochi.html", content_type="text/html"),
    )
    p.goto("http://localhost/")
    p.wait_for_timeout(350)
    p.click("#add")
    p.click("text=往下翻")
    assert "滚动" in p.input_value("#output")
    p.click("dialog .primary")
    p.locator(".icon").first.click()
    assert "滚动" in p.input_value("#draft")
    p.context.grant_permissions(["clipboard-write", "clipboard-read"])
    p.click("#copy")
    p.wait_for_timeout(250)
    assert p.evaluate(
        "Promise.race([navigator.clipboard.readText(), new Promise(resolve=>setTimeout(()=>resolve(0),1600))])"
    ) == p.input_value("#draft")
    p.fill("#draft", "检查代码\n&path=/foo? 🧪")
    session = p.context.new_cdp_session(p)
    session.send("Page.enable")
    urls = []
    session.on("Page.windowOpen", lambda e: urls.append(e["url"]))
    p.click("#codex", no_wait_after=True)
    p.wait_for_timeout(400)
    print(urls)
    from urllib.parse import unquote

    assert unquote(urls[0]) == "codex://new?prompt=" + p.input_value("#draft")
    assert "%26path%3D" in urls[0]
    b.close()
