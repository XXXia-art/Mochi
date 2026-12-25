import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
source=Path('../research/loop.y4m').resolve()
base='http://127.0.0.1:17624/'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+str(source)])
 a=b.new_page(viewport={'width':1376,'height':960})
 a.set_default_timeout(90000)
 errors=[]; external=[]
 a.on("pageerror",lambda e:errors.append(str(e)))
 a.on("request",lambda q: external.append(q.url) if not q.url.startswith(base) else None)
 a.on('dialog',lambda d:d.accept())
 a.goto(base)
 a.wait_for_selector('#free:enabled')
 a.screenshot(path='../shared/Mochi-ZH-preview.png',full_page=True)
 a.click('#clear')
 a.wait_for_selector('#free:enabled')
 for w in [360,410,780,960,1376]:
    a.set_viewport_size({'width':w,'height':960})
    assert a.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
 a.click('#on')
 a.wait_for_selector('#capture:enabled')
 assert a.evaluate("document.querySelector('video').srcObject.getAudioTracks().length===0")
 def clip(t):
    a.click('#capture')
    a.wait_for_timeout(t)
    with a.expect_response(lambda r:r.url.endswith('/clip')) as resp:
        a.click('#capture')
    p=resp.value.json()
    print('response',p.get('state'),p.get('frames'),p.get('error'),flush=True)
    assert p.get('sample'),p
    return p
 x=clip(1450)
 assert x['state']=='review'
 assert a.locator('#label').input_value()==''
 a.fill('#label','你好世界')
 a.click('#learn')
 a.wait_for_selector('#free:enabled')
 assert '学习 1' in a.inner_text('#counts')
 a.click('#known')
 assert a.is_visible('#phrases')
 a.fill('#phrases','继续\n跑测试\n修复问题')
 y=clip(1360)
 assert y['state'] in ['ambiguous','unknown','candidate']
 a.fill('#label','你好世界')
 a.click('#validate')
 a.wait_for_selector('#free:enabled')
 assert '必须不同' in a.inner_text('#result')
 a.fill('#label','今天的天气很好')
 a.click('#validate')
 a.wait_for_selector('#free:enabled')
 assert '验证 1' in a.inner_text('#counts')
 a.click('#train')
 a.wait_for_selector('#free:enabled')
 print('fit',a.inner_text('#result'),flush=True)
 assert '字错误率' in a.inner_text('#result')
 assert a.evaluate("document.querySelector('video').srcObject===null")
 a.click('#clear')
 a.wait_for_selector('#free:enabled')
 assert '学习 0' in a.inner_text('#counts')
 assert not errors,errors
 assert not external,external
 print('ok',flush=True)
 b.close()
