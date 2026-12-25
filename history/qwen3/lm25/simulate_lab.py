"""Local functional check with a simulated camera. Do not add to benchmark."""

import subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from fetch_llm import NAME

base = "http://127.0.0.1:17693/"
camera = Path("scratch/demo.y4m").resolve()
subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        "../compare25/corpus/inputs/Mlt_104.avi",
        "-an",
        "-vf",
        "scale=640:360,fps=25,format=yuv420p",
        str(camera),
    ],
    check=True,
)
model = Path("../models") / NAME
proc = subprocess.Popen(
    [
        sys.executable,
        "-u",
        "../mochi_zh/run.py",
        "--models",
        "../models",
        "lab",
        "--llm",
        str(model),
        "--port",
        "17693",
    ],
    stdout=subprocess.PIPE,
    text=True,
)
try:
    assert base in proc.stdout.readline()
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path="/usr/bin/chromium",
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--use-file-for-fake-video-capture=" + str(camera),
            ],
        )
        a = b.new_page(viewport={"width": 1280, "height": 940})
        a.set_default_timeout(60000)
        errors = []
        external = []
        a.on("pageerror", lambda e: errors.append(str(e)))
        a.on(
            "request",
            lambda q: external.append(q.url) if not q.url.startswith(base) else None,
        )
        a.goto(base)
        a.wait_for_function(
            "document.getElementById('counts').textContent.includes('千问')"
        )
        a.click("#on")
        a.wait_for_selector("#capture:enabled")
        assert a.evaluate(
            "document.querySelector('video').srcObject.getAudioTracks().length===0"
        )
        a.click("#capture")
        a.wait_for_timeout(2050)
        with a.expect_response(lambda r: r.url.endswith("/clip")) as response:
            a.click("#capture")
        p = response.value.json()
        assert p.get("state") == "review" and p.get("suggestion") and p.get("selected"), p
        assert p["selected"] in [p["text"], *p["candidates"]]
        a.wait_for_selector("#suggestion:visible")
        assert a.inner_text("#text") == p["text"]
        assert "千问" in a.inner_text("#suggestion")
        for key in ("selected", "suggestion"):
            label = "保留原文" if p[key] == p["text"] else p[key]
            assert label in a.inner_text("#suggestion")
        a.click("#known")
        assert not a.is_visible("#suggestion")
        assert not errors and not external, (errors, external)
        b.close()
        print(
            "Lab check passed, original and suggested outputs presented, no audio tracks or outside requests."
        )
finally:
    proc.terminate()
    proc.wait(timeout=15)
    camera.unlink(missing_ok=True)
