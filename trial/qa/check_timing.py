import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from e2e import fixtures, BASE, HERE

with tempfile.TemporaryDirectory(dir=HERE) as folder, sync_playwright() as pw:
    camera, clip = fixtures(Path(folder))
    browser = pw.chromium.launch(
        executable_path=os.getenv("MOCHI_CHROMIUM"),
        args=[
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            "--use-file-for-fake-video-capture=" + str(camera),
        ],
    )
    p = browser.new_page(viewport={"width": 1280, "height": 920})
    p.set_default_timeout(12000)
    p.goto(BASE)
    p.click("#demo")
    p.wait_for_selector("#words:visible")
    p.click("#wipe")
    p.evaluate(
        """() => {window.calls=[];new MutationObserver(()=>calls.push([Math.round(performance.now()),document.querySelector('#guide').textContent])).observe(document.querySelector('#guide'),{childList:true})}"""
    )
    for _ in range(2):
        p.evaluate("window.calls=[]")
        p.click("#primary")
        p.get_by_text("开始采集", exact=True).last.wait_for(state="visible")
        print(
            "resolution",
            p.evaluate(
                """() => {const s=document.querySelector('video').srcObject.getVideoTracks()[0].getSettings(); return [s.width,s.height,s.frameRate]}"""
            ),
        )
        p.click("#primary")
        p.get_by_text("结束采集", exact=True).last.wait_for(state="visible")
        p.wait_for_timeout(2250)
        p.click("#primary")
        print(p.evaluate("window.calls"), p.inner_text("#error"))
        if p.is_visible("#review"):
            p.click("#wipe")
    browser.close()
