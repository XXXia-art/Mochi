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
proc=subprocess.Popen([sys.executable,'-u',str(app/'run.py'),'--models',str(root/'mochi_zh/models'),'lab','--port','17694'],stdout=subprocess.PIPE,text=True)
ps=psutil.Process(proc.pid)

def cpu_time():
    s=ps.cpu_times()
    return s.user+s.system

try:
    assert base in proc.stdout.readline()
    with sync_playwright() as pw:
        b=pw.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+str(camera)])
        a=b.new_page(viewport={'width':1280,'height':900})
        a.set_default_timeout(30000)
        failures=[]; external=[]; calls=[]
        a.on('pageerror',lambda e:failures.append(str(e)))
        a.on('request',lambda q: (external if not q.url.startswith(base) else calls).append(q.url))
        with a.expect_response(lambda r:r.url.endswith('/status')) as resp:
            a.goto(base)
        assert 'local_correction' not in resp.value.json()
        for w in [390,1280]:
            a.set_viewport_size(dict(width=w,height=960))
            assert a.evaluate("document.documentElement.scrollWidth<=innerWidth")
        a.click('#on')
        a.wait_for_selector('#capture:enabled')
        assert a.evaluate("document.querySelector('video').srcObject.getAudioTracks().length===0")
        a.evaluate("window.firstTrack=document.querySelector('video').srcObject.getVideoTracks()[0]")
        start=time.perf_counter(); before=cpu_time()
        print("checking real 60s camera timeout",flush=True)
        a.wait_for_selector('#capture:disabled',timeout=70000)
        assert a.evaluate("firstTrack.readyState==='ended' && !document.querySelector('video').srcObject")
        elapsed=time.perf_counter()-start
        idle=cpu_time()-before
        assert 58 <= elapsed < 68 and a.is_disabled('#capture') and not any(s.endswith('/clip') for s in calls),calls
        print('idle',elapsed,idle,flush=True)
        a.click('#on'); a.wait_for_selector('#capture:enabled')
        a.click('#capture'); a.wait_for_timeout(2050)
        with a.expect_response(lambda r:r.url.endswith('/clip')) as response:
            a.click('#capture')
        data=response.value.json()
        assert data.get('state')=='review' and data['text']==data['candidates'][0], data
        assert not {'suggestion','correction','correction_failed','selected'}.intersection(data)
        a.wait_for_selector('#free:enabled')
        assert a.inner_text('#text')==data['text'] and a.locator('#suggestion').count()==0
        assert not any(('.gguf' in m.path or 'libllama' in m.path) for m in ps.memory_maps())
        a.click('#known'); assert a.is_visible('#phrases')
        a.click('#on')
        assert a.evaluate("!document.querySelector('video').srcObject")
        assert not external and not failures, (external,failures)
        result=dict(idle_preview_s=elapsed,server_cpu_s=idle,server_percent_per_core=100*idle/elapsed,clip_count=sum(q.endswith('/clip') for q in calls),camera_stop=True,external_requests=len(external),candidates=len(data['candidates']))
        (test/'idle-rerun.json').write_text(json.dumps(result,indent=2))
        print('lab check passed',result,flush=True)
        a.close()
        b.close()
finally:
    proc.terminate();proc.wait(timeout=15)
    camera.unlink(missing_ok=True)
