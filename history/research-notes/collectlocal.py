from pathlib import Path
import json,zipfile,sys
from playwright.sync_api import sync_playwright
source=Path('../research/loop.y4m').resolve()
dest=Path('../scratch/verify-zh/dummy-mouth.zip')
dest.parent.mkdir(exist_ok=True,parents=True)
f=Path('../shared/Mochi-Silent.html').resolve()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+str(source)])
 a=b.new_page(viewport={'width':1360,'height':940});a.set_default_timeout(45000)
 remote=[];errs=[]
 a.on('pageerror',lambda e:errs.append(str(e)))
 a.on('request',lambda q:remote.append(q.url[:70]) if q.url.startswith(('http:','https:')) else None)
 a.on('dialog',lambda d:d.accept())
 a.goto('http://127.0.0.1:17625/')
 a.screenshot(path='../shared/Mochi-Silent-preview.png',full_page=True)
 for w in [350,390,700,768,899,1360]:
    a.set_viewport_size({'width':w,'height':960})
    assert a.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
 a.click('#on'); a.wait_for_selector('#rec:enabled')
 assert a.evaluate('document.querySelector("video").srcObject.getAudioTracks().length')==0
 print('ready',a.inner_text('#state'),flush=True)
 a.click('#rec');a.wait_for_timeout(370);a.keyboard.press('Escape'); assert a.is_hidden('#review')
 print('cancel ok',flush=True)
 n=int(sys.argv[1]) if len(sys.argv)>1 else 8
 for i in range(n):
    for j in range(3):
        a.click('#rec')
        a.wait_for_timeout(1490+i*27+j*66)
        if a.locator('#rec').inner_text()=='结束采集':a.click('#rec')
        if a.is_visible('#review'):break
        print('retry',a.inner_text('#message'),flush=True)
    assert a.is_visible('#review'),a.inner_text('#message')
    print('clip',i,a.inner_text('#duration'),flush=True)
    a.click('#ok')
 print('counts',a.inner_text('#stats'),flush=True)
 with a.expect_download() as ev:a.click('#download')
 ev.value.save_as(dest)
 with zipfile.ZipFile(dest) as z:
    meta=json.loads(z.read('manifest.json'));assert len(z.namelist())==n+1
    assert len(meta['records'])==n
    for item in meta['records']:
        assert item['frames']*9216==len(z.read(item['file']))
 assert a.evaluate('document.querySelector("video").srcObject===null')
 a.click('#undo')
 assert a.inner_text('#total').startswith(str(n-1)+' /')
 a.click('#clear')
 assert a.is_disabled('#download')
 assert not errs,errs
 assert remote==['http://127.0.0.1:17625/'],remote
 print('clean',dest.stat().st_size,flush=True)
 b.close()
