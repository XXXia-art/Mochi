from pathlib import Path
import json,struct
from playwright.sync_api import sync_playwright
base='http://127.0.0.1:17624/'
fixture=Path('../research/loop.y4m').resolve()
practice=json.load(open('mochi_zh/practice.json'))
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+str(fixture)])
    a=b.new_page(viewport={'width':1260,'height':1160})
    a.set_default_timeout(95000)
    errors=[];remote=[]
    a.on('pageerror',lambda e:errors.append(str(e)))
    a.on('request',lambda q:remote.append(q.url) if not q.url.startswith(base) else None)
    a.on('dialog',lambda d:d.accept())
    a.add_init_script("""const send=window.fetch;window.payloads=[];
    window.fetch=async function(path,params){
        if(path==='/clip')window.payloads.push(Array.from(new Uint8Array(await params.body.slice(0,6).arrayBuffer())));
        return send.call(window,path,params)
    }""")
    a.goto(base)
    a.wait_for_selector('#free:enabled')
    a.click('#clear');a.wait_for_selector('#free:enabled')
    a.click('#guide')
    def camera():
        a.click('#on');a.wait_for_selector('#capture:enabled')
        assert a.evaluate('document.querySelector("video").srcObject.getAudioTracks().length')==0
    camera()
    n=0
    for part,prompts in practice.items():
        if part=='test':
            assert '校准并验证' in a.inner_text('#guideTake')
            with a.expect_response(lambda r:r.url.endswith('/fit')) as res:a.click('#guideTake')
            assert res.value.ok,res.value.status
            a.wait_for_selector('#free:enabled')
            assert '字错误率' in a.inner_text('#result')
            print('fit success',flush=True)
            camera()
        for i,t in enumerate(prompts):
            assert a.inner_text('#guideText')==t
            for attempt in range(3):
                a.click('#capture')
                a.wait_for_timeout(1010+(n*37%340))
                with a.expect_response(lambda r:r.url.endswith('/clip')) as res:a.click('#capture')
                response=res.value
                raw=bytes(a.evaluate('window.payloads.at(-1)'))
                length=struct.unpack('<I',raw[:4])[0]
                assert json.loads(raw[4:4+length])==[]
                a.wait_for_selector('#free:enabled')
                if response.ok:break
                print('retry',attempt,flush=True)
            assert response.ok,response.json().get('error','failed')
            assert not a.inner_text('#text')
            assert a.is_enabled('#guideTake')
            with a.expect_response(lambda r:r.url.endswith('/add')) as res:a.click('#guideTake')
            assert res.value.ok,res.value.json().get('error','add failed')
            a.wait_for_selector('#free:enabled')
            state=res.value.json()
            assert (state[part] if part!='test' else state['test']['clips'])==i+1
            n+=1
            if n%4==0:print('confirmed',n,flush=True)
    assert n==26 and a.is_visible('#scoreboard') and a.is_hidden('#guideTake')
    assert a.is_disabled('#train')
    with a.expect_download() as dl:a.click('#saveReport')
    scores=json.loads(Path(dl.value.path()).read_text())
    assert scores['learning']==12 and scores['validation']==4 and scores['result']['clips']==10
    assert scores['result']['characters']==98
    print('scores',scores['learning'],scores['validation'],scores['result']['clips'],scores['result']['characters'],flush=True)
    a.click('#clear');a.wait_for_selector('#free:enabled')
    assert a.is_hidden('#scoreboard')
    assert not errors and not remote
    b.close()
print('all 26 pass')
