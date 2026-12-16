# Renders a post's slides to JPEG with headless Chromium (Playwright).
# Instagram: 1080x1350 (4:5). TikTok: 1080x1920 (9:16) with room for TikTok's on-screen buttons.
import os
from slides import build_page

SIZES = {"ig": (1080, 1350), "tt": (1080, 1920)}


class Renderer:
    def __init__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        exe = os.environ.get("BESFC_CHROME")  # optional: use an installed Chrome instead of Playwright's Chromium
        self._browser = self._pw.chromium.launch(executable_path=exe) if exe else self._pw.chromium.launch()

    def render(self, post, fmt, teams, cfg, out_dir):
        w, h = SIZES[fmt]
        page = self._browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        try:
            page.set_content(build_page(post, fmt, teams, cfg), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.evaluate("window.fitAll()")
            files = []
            for i, el in enumerate(page.query_selector_all("section.slide")):
                f = os.path.join(out_dir, f"{fmt}-{i + 1:02d}.jpg")
                el.screenshot(path=f, type="jpeg", quality=90)
                files.append(f)
            return files
        finally:
            page.close()

    def close(self):
        try:
            self._browser.close()
        finally:
            self._pw.stop()
