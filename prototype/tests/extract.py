import subprocess as sp, json, sys, base64
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1])
js = sp.check_output(
    [
        "node_modules/.bin/esbuild",
        "--bundle",
        "--minify",
        "--format=iife",
        "--sourcefile=dev.js",
    ],
    input=b"""import {load} from './web/camera.js';import {mouth} from './web/match.js';window.init=async()=>{let model=await load();let t=0;window.run=async(imgs)=>{let res=[];for(let src of imgs){let i=new Image();i.src='data:image/jpeg;base64,'+src;await i.decode();const p=model.detectForVideo(i,t+=40).faceLandmarks[0];res.push(p?mouth(p,i.width,i.height):'missing')}return res}}""",
).decode()
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.on("pageerror", lambda e: print(e))
    page.route(
        "http://localhost/",
        lambda r: r.fulfill(path="dist/Mochi.html", content_type="text/html"),
    )
    page.goto("http://localhost/")
    page.add_script_tag(content=js)
    page.evaluate("init()")
    for f in sorted(root.glob("*.mpg")):
        out = f.with_suffix(".json")
        if out.exists():
            continue
        rows = [
            l.split()
            for l in f.with_suffix(".align").read_text().splitlines()
            if l and l.split()[-1] not in ["sil", "sp"]
        ]
        first = int(rows[0][0]) // 1000
        end = int(rows[2][1]) // 1000
        images = sp.check_output(
            [
                "ffmpeg",
                "-threads",
                "1",
                "-loglevel",
                "error",
                "-i",
                str(f),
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
        imgs = [
            base64.b64encode(z + b"\xff\xd9").decode()
            for z in images.split(b"\xff\xd9")
            if z
        ][max(0, first - 5) : end + 2]
        vecs = page.evaluate("imgs=>run(imgs)", imgs)
        out.write_text(json.dumps(vecs))
        print(
            f.stem,
            first,
            end,
            len(vecs),
            sum(isinstance(v, list) for v in vecs),
            flush=True,
        )
