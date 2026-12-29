"""Bake the native pattern layers with Chromium. Run before the PSD and Spine exporters."""
from pathlib import Path
import base64
import json
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
src = root / "parts" / "stage1_fat"
dst = root / "fat_poses" / "stage1_fat"
dst.mkdir(parents=True,exist_ok=True)
layout = json.loads((src / "layout.json").read_text(encoding="utf-8"))
textures = {k: "data:image/png;base64," + base64.b64encode((src / (k+".png")).read_bytes()).decode()
            for k in ("head", "torso", "leg_near_front", "arm_near", "arm_far")}
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page()
    baked = page.evaluate((root / "fat_patterns.js").read_text(encoding="utf-8"), dict(textures=textures, layout=layout))
    browser.close()
for name, url in baked["result"].items():
    (dst / (name+".png")).write_bytes(base64.b64decode(url.split(",")[1]))
(dst / "layout.json").write_text(json.dumps(baked["layout"], indent=2), encoding="utf-8")

