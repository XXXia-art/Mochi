import os
from cameras import MOCK, URL, sync_playwright, expect

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("MOCHI_CHROMIUM"))
    for mode in ["hidden", "disconnected"]:
        pg = b.new_page()
        script = MOCK.replace("cam.mode = 'phone'", "cam.mode = 'both'")
        if mode == "disconnected":
            script = script.replace(
                "const d = options.video",
                """if(cam.calls.length===1)throw new DOMException('busy','NotReadableError');
            const d = options.video""",
            )
        pg.add_init_script(script + "cam.mode='hidden';")
        pg.goto(URL)
        pg.click("#primary")
        expect(pg.locator("#primary")).to_contain_text("开始采集")
        assert pg.evaluate(
            "cam.calls.length===2 && !cam.calls[0].video.deviceId && cam.calls[1].video.deviceId.exact==='mac'"
        )
        assert pg.evaluate(
            "cam.tracks.at(-1).readyState==='live' && cam.tracks.slice(0,-1).every(t=>t.readyState==='ended')"
        )
        expect(pg.locator("#cameraNote")).to_contain_text("FaceTime")
        print(mode, "passed")
        pg.close()
    b.close()
