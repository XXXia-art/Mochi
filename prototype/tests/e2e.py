"""Headless offline integration check. Run after npm run build. See README."""

from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

html = Path("dist/Mochi.html").resolve()
url = "http://localhost/"
assert html.exists()
with sync_playwright() as pw:
    args = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
    if len(sys.argv) > 1:
        fixture = Path(sys.argv[1]).resolve()
        assert fixture.is_file()
        args.append("--use-file-for-fake-video-capture=" + str(fixture))
    browser = pw.chromium.launch( args=args)
    page = browser.new_page(viewport={"width": 1376, "height": 964})
    page.set_default_timeout(8000)
    requests = []
    errors = []

    def serve(route):
        if route.request.url == url:
            route.fulfill(path=html, content_type="text/html")
        else:
            requests.append(route.request.url)
            route.abort()

    page.route("**/*", serve)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda d: d.accept())
    page.goto(url)
    click = page.click

    def text(selector):
        return page.locator(selector).inner_text()

    for w in [320, 375, 430, 750, 820, 1000, 1376]:
        page.set_viewport_size({"width": w, "height": 964})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
    assert page.locator("#codex").is_disabled()
    click("#quiz")
    assert "两条" in text("#notice")
    click("#help")
    assert "配置" in text("#body") or "Codex" in text("#body")
    click("#close")
    click("#add")
    phrase = "修 bug & #?"
    output = "请检查 XSS\n&path=/oops <script> 中文。"
    page.fill("#name", phrase)
    page.fill("#output", output)
    click("dialog .primary")
    click(".icon >> nth=0")
    assert page.input_value("#draft") == output
    click("#clear")
    click("#settings")
    with page.expect_download() as download:
        click("text=导出备份")
    backup = download.value.path().read_bytes()
    click("text=恢复初始状态")
    assert text("#total") == "4"
    click("#settings")

    def upload(data):
        page.set_input_files(
            "#file", dict(name="test.json", mimeType="application/json", buffer=data)
        )

    upload(b"[{}]")
    page.wait_for_selector("#error:not(:empty)")
    assert text("#total") == "4"
    upload(backup)
    page.wait_for_selector("dialog", state="hidden")
    assert text("#total") == "5"
    page.reload()
    assert phrase in text("#items")
    print("OK: layout, editing, storage, invalid input, export/import", flush=True)
    page.evaluate("""() => {
        const media=navigator.mediaDevices
        window.original=media.getUserMedia.bind(media)
        media.getUserMedia=async()=>{throw new DOMException('test','NotAllowedError')}
    }""")
    click("#on")
    page.wait_for_function(
        "document.querySelector('#notice').textContent.includes('权限')"
    )
    page.evaluate("""() => {
        navigator.mediaDevices.getUserMedia=async c=>{
            window.constraints=c
            return window.stream=await original(c)
        }
    }""")
    click("#on")
    page.locator("#status").filter(has_not_text="正在启动本地模型").wait_for(
        timeout=18000
    )
    assert page.evaluate(
        "constraints.audio===false&&stream.getAudioTracks().length===0"
    )
    if len(sys.argv) > 1:
        page.wait_for_selector("#record:enabled")
        click("#record")
        page.keyboard.press("Escape")
        assert "取消" in text("#notice")
        for i in range(3):
            page.keyboard.down("Space")
            page.wait_for_timeout(1550)
            page.keyboard.up("Space")
            print(text("#notice"), flush=True)
            assert str(i + 1) + " / 3" in text(".selected")
        assert "1 条可识别" in text("#count")
        click("#recognize")
        click("#record")
        page.wait_for_timeout(1450)
        click("#record")
        print("Recognition:", text("#notice"), text("#results"), flush=True)
        assert not page.input_value("#draft")
        if text("#results"):
            click("#results button")
            assert page.input_value("#draft") == output
        click("#off")
        click("#on")
        page.wait_for_selector("#record:enabled")
    click("#off")
    assert page.evaluate("stream.getTracks().every(t=>t.readyState==='ended')")
    assert not errors, errors
    assert not requests, requests
    print("OK: denial, camera, microphone off, teardown, zero external requests")
    browser.close()
