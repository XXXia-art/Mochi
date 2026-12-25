"""Local browser integration test. Uses a public normal sample outside the 60-clip timing benchmark."""
from pathlib import Path
import subprocess, sys, json, time
import psutil
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent.parent
test=root/'low_cpu'
app=root/'mochi_zh'
camera=test/'demo.y4m'
base='http://127.0.0.1:17694/'
subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(root/'compare25/corpus/inputs/Mlt_104.avi'),'-an','-vf','scale=640:360,fps=25,format=yuv420p',str(camera)],check=True)
base='http://127.0.0.1:17695/'
proc=subprocess.Popen([sys.executable,'-u',str(app/'collect.py'),'--port','17695'],stdout=subprocess.PIPE,text=True)
try:
    assert base in proc.stdout.readline()
    with sync_playwright() as pw:
        b=pw.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+str(camera)])
        failures=[]; external=[]
        c=b.new_page()
        c.on('pageerror',lambda e:failures.append(str(e)))
        c.on('request',lambda q:external.append(q.url) if q.url.startswith('http') and not q.url.startswith(base) else None)
        c.goto(base)
        c.click('#on')
        c.wait_for_selector('#rec:enabled')
        c.click('#rec');c.wait_for_timeout(2100);c.click('#rec')
        c.wait_for_selector('#review:visible',timeout=4000)
        print('collector check',c.inner_text('#duration'))
        c.click('#ok')
        assert c.inner_text('#total').startswith('1 /')
        c.click('#on')
        assert not external and not failures,(external,failures)
        b.close()
finally:
    proc.terminate();proc.wait(timeout=15)
    camera.unlink(missing_ok=True)
