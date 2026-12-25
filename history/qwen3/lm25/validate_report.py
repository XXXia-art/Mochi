from pathlib import Path
from playwright.sync_api import sync_playwright
import json

stats = json.loads(Path("summary.json").read_text())["results"]
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium", headless=True)
    for w, h in [(1180, 930), (390, 865)]:
        tab = browser.new_page(viewport=dict(width=w, height=h), offline=True)
        errors = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.set_content(Path("report.html").read_text())
        assert tab.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert tab.locator("#records tbody tr").count() == 60
        tab.screenshot(path=f"scratch/report{w}.png")
        for mode in ("selected", "generated", "after"):
            tab.click('[data-mode="' + mode + '"]')
            for filt, k in [
                ("changed", "changed"),
                ("broken", "correct_to_wrong"),
                ("fixed", "wrong_to_correct"),
                ("more", "worse"),
                ("fewer", "better"),
            ]:
                tab.select_option("#filter", filt)
                assert tab.locator("#records tbody tr").count() == stats[mode][k]
        tab.fill("#q", "不会有这句话吧")
        assert tab.is_visible("#blank")
        assert not errors
        print(w, "checks passed")
        tab.close()
    browser.close()
