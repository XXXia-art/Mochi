import os

"""Run against an already-running trial. No camera access or photos in screenshots."""

from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = f"http://127.0.0.1:{int(os.getenv('MOCHI_TRIAL_PORT', '3000'))}/"
SIZE = 96 * 96


def fixtures(folder):
    # CC BY 4.0, Jian Zhou, https://doi.org/10.5281/zenodo.17424107 (normal).
    if not os.getenv("MOCHI_QA_VIDEO"):
        raise SystemExit("请通过 MOCHI_QA_VIDEO 指定获准借作模拟摄像头的本地正脸视频。")
    source = Path(os.environ["MOCHI_QA_VIDEO"]).resolve()
    camera, clip = folder / "fake.y4m", folder / "silent.mp4"
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-an",
        "-t",
        "6.9",
        "-vf",
        "scale=640:360,fps=25,format=yuv420p",
    ]
    subprocess.run(args + [str(camera)], check=True)
    subprocess.run(
        args
        + [
            "-c:v",
            "libx264",
            "-crf",
            "19",
            "-g",
            "12",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(clip),
        ],
        check=True,
    )
    return camera, clip


def exercise(browser, clip):
    page = browser.new_page(viewport={"width": 1280, "height": 920})
    page.set_default_timeout(45000)
    expect.set_options(timeout=14000)
    problems, posts = [], []
    page.on("pageerror", lambda error: problems.append(str(error)))

    def privacy(route):
        req = route.request
        if req.url.startswith(("blob:", "data:")):
            return route.continue_()
        if not req.url.startswith(BASE):
            problems.append("External request blocked")
            return route.abort()
        if req.method == "POST":
            posts.append(req.url)
            if req.url not in (BASE + "api/free", BASE + "api/known"):
                problems.append("Unexpected POST")
                return route.abort()
        return route.continue_()

    page.route("**/*", privacy)
    page.goto(BASE)
    main = page.locator("#primary")
    words = page.locator("#words")
    wipe = page.locator("#wipe")

    def button(label):
        expect(main).to_contain_text(label)
        expect(main).to_be_enabled()

    def send(trigger, path, count):
        assert len(posts) == count, "A clip was sent without confirmation"
        with page.expect_response(
            lambda r: r.url == BASE + path and r.request.method == "POST"
        ) as event:
            trigger.click()
        res = event.value
        assert res.ok, (res.status, res.text()[:160])
        result = res.json()
        assert len(posts) == count + 1 and posts[-1] == res.url
        req = res.request
        assert req.headers["content-type"].split(";")[0] == "application/octet-stream"
        body = req.post_data_buffer
        assert body and 6 <= result["frames"] <= 176
        assert len(body) == SIZE * result["frames"]
        assert not body.startswith((b"YUV4MPEG2", b"RIFF", b"\xff\xd8\xff", b"\x89PNG"))
        assert body[4:8] != b"ftyp" and body[:SIZE] != body[-SIZE:]
        assert not problems, problems
        print(
            path,
            "OK",
            result["frames"],
            "grayscale frames,",
            result["state"],
            flush=True,
        )
        return result

    try:
        button("开启摄像头")
        expect(page.locator("#demo")).to_be_enabled()
        for width, height in [(1280, 920), (390, 844)]:
            page.set_viewport_size({"width": width, "height": height})
            expect(page.locator("#art")).to_be_visible()
            expect(page.locator("#video")).to_be_hidden()
            expect(page.locator("#review")).to_be_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if os.getenv("MOCHI_SCREENSHOTS") == "1":
                page.screenshot(path=HERE / f"idle-{width}.png", animations="disabled")
        page.set_viewport_size({"width": 1280, "height": 920})
        demo = send(page.locator("#demo"), "api/free", 0)
        assert demo["text"] == "我们需要帮助"
        expect(words).to_have_value("我们需要帮助")
        wipe.click()
        button("开启摄像头")
        main.click()
        button("开始采集")
        assert page.locator("#video").evaluate(
            "v => v.srcObject.getAudioTracks().length === 0 && v.srcObject.getVideoTracks().length === 1"
        )
        main.click()
        button("结束采集")
        page.wait_for_timeout(2250)
        main.click()
        button("发送并识别")
        expect(page.locator("#review")).to_be_visible()
        expect(page.locator("#video")).to_be_hidden()
        free = send(main, "api/free", 1)
        assert free["state"] in ("review", "uncertain")
        if free["text"]:
            expect(words).to_have_value(free["text"])
        wipe.click()
        button("开启摄像头")
        page.locator("#known").click()
        expect(page.locator("#known")).to_have_attribute("aria-pressed", "true")
        page.locator("#file").set_input_files(clip)
        button("发送并识别")
        expect(page.locator("#review")).to_be_visible()
        known = send(main, "api/known", 2)
        assert known["state"] in ("unknown", "candidate", "ambiguous")
        assert not problems and len(posts) == 3, problems
        print(
            "Demo, camera, local import, consent and same-origin checks passed.",
            flush=True,
        )
    except Exception:
        print(
            "Stage",
            page.inner_text("#stateText"),
            page.inner_text("#primary"),
            "error",
            page.inner_text("#error"),
            problems,
            flush=True,
        )
        raise
    finally:
        page.close()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory(prefix="fake-", dir=HERE) as folder,
        sync_playwright() as pw,
    ):
        camera, clip = fixtures(Path(folder))
        browser = pw.chromium.launch(
            executable_path=os.getenv("MOCHI_CHROMIUM"),
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--use-file-for-fake-video-capture=" + str(camera),
            ],
        )
        try:
            exercise(browser, clip)
        finally:
            browser.close()
