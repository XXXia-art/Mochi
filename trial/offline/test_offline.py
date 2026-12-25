import os
from pathlib import Path
import sys, json, tempfile, zipfile, urllib.request as req
from playwright.sync_api import sync_playwright, expect

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "qa"))
from e2e import fixtures

pagefile = here / "Mochi-Capture.html"
base = f"http://127.0.0.1:{int(os.getenv('MOCHI_TRIAL_PORT', '3000'))}/"
url = "http://127.0.0.1:17952/"
with tempfile.TemporaryDirectory(dir=here) as temp, sync_playwright() as pw:
    d = Path(temp)
    camera, clip = fixtures(d)
    b = pw.chromium.launch(
        executable_path=os.getenv("MOCHI_CHROMIUM"),
        args=[
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            "--use-file-for-fake-video-capture=" + str(camera),
        ],
    )
    c = b.new_context(offline=True)
    pg = c.new_page()
    errors = []
    network = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on(
        "console",
        lambda msg: print("console", msg.text[:200]) if msg.type == "error" else None,
    )

    def check_request(r):
        if r.request.url == url:
            return r.fulfill(
                path=str(pagefile), content_type="text/html; charset=utf-8"
            )
        if r.request.url.startswith(("blob:", "data:")):
            return r.continue_()
        network.append(r.request.url[:90])
        r.abort()

    pg.route("**/*", check_request)
    pg.goto(url)
    expect.set_options(timeout=11500)
    p = pg.locator("#primary")
    try:
        for w in (390, 1180):
            pg.set_viewport_size({"width": w, "height": 850})
            assert pg.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if os.getenv("MOCHI_SCREENSHOTS") == "1":
                pg.screenshot(path=str(here / ("capture-%d.png" % w)))
        for method in ("import", "camera"):
            if method == "camera":
                p.click()
                expect(p).to_contain_text("开始采集")
                assert pg.evaluate(
                    "document.querySelector('video').srcObject.getAudioTracks().length===0"
                )
                p.click()
                expect(p).to_contain_text("结束采集")
                pg.wait_for_timeout(2000)
                p.click()
            else:
                pg.locator("#file").set_input_files(clip)
            expect(p).to_contain_text("保存嘴部片段")
            assert not errors and not network, (errors, network)
            with pg.expect_download(timeout=4000) as resp:
                p.click()
            z = resp.value
            assert z.suggested_filename == "mochi-mouth.zip"
            with zipfile.ZipFile(z.path()) as f:
                assert sorted(f.namelist()) == ["manifest.json", "mouth.gray"]
                meta = json.loads(f.read("manifest.json"))
                data = f.read("mouth.gray")
                assert 6 <= meta["frames"] <= 176 and len(data) == meta["frames"] * 9216
            pg.click("#wipe")
            expect(p).to_have_text("开启摄像头")
            assert pg.is_hidden("#review")
            token = json.load(req.urlopen(base + "config"))["token"]
            result = json.load(
                req.urlopen(
                    req.Request(
                        base + "api/free",
                        data,
                        {"Content-Type": "application/octet-stream", "X-Mochi": token},
                    ),
                    timeout=30,
                )
            )
            assert result["state"] == "review" and len(result["candidates"]) == 3
            print(
                "PASS",
                method,
                meta["frames"],
                "frames",
                len(result["candidates"]),
                "candidates, no outside requests",
                flush=True,
            )
        assert not errors and not network, (errors, network)
    except Exception:
        print(
            "ERROR:",
            errors,
            network,
            pg.inner_text("#error"),
            pg.inner_text("#primary"),
        )
        raise
    finally:
        b.close()
