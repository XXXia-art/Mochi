import os

"""Two simulated video inputs, no physical camera, microphone, or relaxed CSP."""

import re
from playwright.sync_api import expect, sync_playwright

URL = f"http://127.0.0.1:{int(os.getenv('MOCHI_TRIAL_PORT', '3000'))}/"
MOCK = """
const devices = navigator.mediaDevices;
window.cam = { calls: [], tracks: [], deny: false, mode: 'both' };
const phone = { kind:'videoinput', label:'iPhone Camera', deviceId:'phone', groupId:'p' };
const mac = { kind:'videoinput', label:'FaceTime HD Camera (Built-in)', deviceId:'mac', groupId:'m' };
devices.enumerateDevices = async () => {
  if (cam.mode === 'hidden') return [{ kind:'videoinput', deviceId:'', label:'', groupId:'' }];
  return cam.mode === 'phone' ? [phone] : [phone, mac];
};
devices.getUserMedia = async options => {
  cam.calls.push(structuredClone(options));
  if (cam.deny) throw new DOMException('Permission denied', 'NotAllowedError');
  if (cam.mode === 'hidden') cam.mode = 'phone';
  const d = options.video?.deviceId?.exact === 'mac' ? mac : phone;
  const canvas = document.createElement('canvas');
  canvas.width = 640; canvas.height = 480;
  const ctx = canvas.getContext('2d');
  const stream = canvas.captureStream(25), t = stream.getVideoTracks()[0];
  Object.defineProperty(t, 'label', {value:d.label});
  const settings = t.getSettings.bind(t);
  t.getSettings = () => ({ ...settings(), deviceId:d.deviceId, groupId:d.groupId });
  cam.tracks.push(t);
  const timer = setInterval(() => {
    if (t.readyState === 'ended') return clearInterval(timer);
    ctx.fillStyle = d === mac ? '#456' : '#654'; ctx.fillRect(0,0,640,480);
  }, 40);
  return stream;
};
"""


def exercise(browser, hidden):
    page = browser.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.add_init_script(MOCK + ("cam.mode = 'hidden';" if hidden else ""))
    page.goto(URL, wait_until="networkidle")
    primary = page.locator("#primary")
    source = page.locator("#cameraSource")
    expect(source).to_have_value("")
    assert page.evaluate("cam.calls.length") == 0

    def live(device):
        expect(primary).to_contain_text("开始采集")
        expect(source).to_be_enabled()
        expect(page.locator("#video")).to_be_visible()
        assert page.evaluate(
            """device => {
          const t = document.querySelector('#video').srcObject?.getVideoTracks()[0];
          return t && t.getSettings().deviceId === device && t.readyState === 'live'
              && cam.tracks.every(old => old === t || old.readyState === 'ended');
        }""",
            device,
        )
        assert page.evaluate("cam.calls.at(-1).video.deviceId?.exact") == device

    primary.click()
    if hidden:
        expect(primary).to_contain_text("开始采集")
        assert page.evaluate("cam.tracks[0].getSettings().deviceId") == "phone"
        page.evaluate("cam.mode = 'both'")
        page.locator("#refreshCameras").click()
    else:
        expect(primary).to_contain_text("开始采集")
        assert page.evaluate("cam.calls[0].video.deviceId?.exact") == "mac"
    # A device-switch handler can begin asynchronously while the old preview is visible.
    for device in ["mac"] if hidden else ["mac", "phone", "mac"]:
        if (
            not hidden
            and page.evaluate("cam.tracks.at(-1)?.getSettings().deviceId") != device
        ):
            source.select_option(device)
        for _ in range(100):
            if page.evaluate(
                """id => document.querySelector('#video').srcObject
                ?.getVideoTracks()[0]?.getSettings().deviceId === id""",
                device,
            ):
                break
            page.wait_for_timeout(50)
        live(device)

    page.locator("#second").click()
    expect(primary).to_contain_text("开启摄像头")
    assert page.evaluate("cam.tracks.every(t => t.readyState === 'ended')")
    page.evaluate("cam.deny = true")
    primary.click()
    expect(page.locator("#error")).to_contain_text(re.compile("权限|允许"))
    assert page.evaluate("cam.calls.every(o => o.audio === false)")
    assert not errors, errors
    print("initially hidden" if hidden else "labeled", "passed", flush=True)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("MOCHI_CHROMIUM"))
        try:
            exercise(browser, False)
            exercise(browser, True)
        finally:
            browser.close()
