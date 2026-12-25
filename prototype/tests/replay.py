"""Drive the actual browser model with two clips supplied via a canvas video stream."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import base64, subprocess, sys

root = Path(sys.argv[1])


def frames(k):
    rows = [
        l.split()
        for l in (root / (k + ".align")).read_text().splitlines()
        if l and l.split()[-1] not in ["sil", "sp"]
    ]
    start = max(0, int(rows[0][0]) // 1000 - 4)
    stop = int(rows[2][1]) // 1000 + 2
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-threads",
            "1",
            "-loglevel",
            "error",
            "-i",
            str(root / (k + ".mpg")),
            "-an",
            "-vf",
            "crop=240:240:36:42,scale=480:480",
            "-q:v",
            "2",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-",
        ]
    )
    return [
        base64.b64encode(z + b"\xff\xd9").decode() for z in data.split(b"\xff\xd9") if z
    ][start:stop]


with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page()
    p.set_default_timeout(20000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route(
        "http://localhost/",
        lambda r: r.fulfill(path="dist/Mochi.html", content_type="text/html"),
    )
    p.goto("http://localhost/")
    p.evaluate(
        """async clips=>{
      const canvas=document.createElement("canvas")
      canvas.width=canvas.height=480
      const ctx=canvas.getContext("2d")
      const pictures=await Promise.all(clips.map(clip=>Promise.all(clip.map(async src=>{
        const pic=new Image();pic.src="data:image/jpeg;base64,"+src
        await pic.decode();return pic
      }))))
      let current=pictures[0][0]
      setInterval(()=>ctx.drawImage(current,0,0),50)
      navigator.mediaDevices.getUserMedia=async()=>canvas.captureStream(20)
      window.showFirst=i=>current=pictures[i][0]
      window.replay=async index=>{
        const delay=ms=>new Promise(res=>setTimeout(res,ms))
        document.getElementById('record').click()
        for(const image of pictures[index]){
          current=image;await delay(112)
        }
        await delay(140)
        document.getElementById('record').click()
      }
    }""",
        [frames(k) for k in ["bbaf2n", "lwae8n"]],
    )

    def capture(i):
        p.evaluate("i=>{showFirst(i)}", i)
        p.wait_for_timeout(500)
        p.wait_for_selector("#record:enabled")
        p.evaluate("i=>replay(i)", i)
        print(i, p.inner_text("#notice"), flush=True)

    p.click("#on")
    p.wait_for_selector("#record:enabled")
    for index in range(2):
        p.locator(".rtext").nth(index).click()
        for take in range(3):
            capture(index)
            assert str(take + 1) + " / 3" in p.inner_text(".selected")
    p.click("#recognize")
    for index in [0, 1]:
        capture(index)
        assert (
            p.locator("#results button")
            .first.inner_text()
            .startswith(["继续", "跑测试"][index])
        )
        assert p.input_value("#draft") == ""
        p.locator("#results button").first.click()
        assert ["请继续", "请运行"][index] in p.input_value("#draft")
        p.click("#clear")
    p.click("#quiz")
    for i in range(6):
        capture(int("跑测试" in p.inner_text("#target")))
    assert "首选命中" in p.inner_text("dialog")
    assert p.input_value("#draft") == ""
    print(p.inner_text("dialog"), flush=True)
    assert not errors, errors
    b.close()
