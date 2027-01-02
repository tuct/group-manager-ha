"""Make the pictures and animations of the documentation again, from the page as it is now.

They show example data (demo.html), not a real home.

    pip install playwright pillow
    python tools/pictures/make.py                 all of them
    python tools/pictures/make.py loop-see ...    only these
    python tools/pictures/make.py --list          the names

It uses the installed Google Chrome, and gets the font from Google Fonts. To add one, write a
function with @picture("name") (one frame) or @loop("name") (a user who works with the page).
"""

import argparse
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import threading

from PIL import Image, ImageDraw
from playwright.sync_api import Browser, Locator, Page, sync_playwright

ROOT = Path(__file__).parents[2]
IMAGES = ROOT / "images"
MAKERS: dict[str, Callable[[Browser, str], Path]] = {}
FRAME = 80  # ms


def open_page(
    browser: Browser, url: str, size: tuple[int, int] = (1280, 1160), scale: float = 1.5
) -> Page:
    """Open a page of this folder, and wait until it shows its data."""
    page = browser.new_context(
        viewport={"width": size[0], "height": size[1]}, device_scale_factor=scale
    ).new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_function("window.ready === true", timeout=20_000)
    if errors:
        raise RuntimeError(errors)
    return page


def shot(page: Page) -> Image.Image:
    return Image.open(BytesIO(page.screenshot())).convert("RGB")


def save_animation(name: str, frames: list[tuple[Image.Image, int]], quality: int = 75) -> Path:
    """Save a WebP animation. The same picture two times becomes one that stays longer."""
    merged: list[tuple[Image.Image, int]] = []
    for image, ms in frames:
        if merged and merged[-1][0].tobytes() == image.tobytes():
            merged[-1] = (image, merged[-1][1] + ms)
        else:
            merged.append((image, ms))
    images = [i for i, _ in merged]
    data = BytesIO()  # an error does not damage the file that is there now
    images[0].save(
        data,
        "WEBP",
        save_all=True,
        append_images=images[1:],
        duration=[ms for _, ms in merged],
        loop=0,
        quality=quality,
        method=4,
    )
    path = IMAGES / f"{name}.webp"
    path.write_bytes(data.getvalue())
    return path


# ---- one frame ----


def picture(name: str, query: str = "", size: tuple[int, int] = (1280, 1160)):
    def add(work: Callable[[Page], None]):
        def make(browser: Browser, base: str) -> Path:
            page = open_page(browser, f"{base}/demo.html{query}", size)
            work(page)
            page.mouse.move(0, 0)
            page.wait_for_timeout(300)
            path = IMAGES / f"{name}.png"
            shot(page).save(path, optimize=True)
            return path

        MAKERS[name] = make
        return work

    return add


def card(page: Page, name: str) -> Locator:
    """Give the card of an item on the start page."""
    return page.locator(".cols [data-key]").filter(has=page.get_by_text(name, exact=True)).first


def member(page: Page, entity_id: str) -> Locator:
    """Give the row of a light in a list with check boxes."""
    return page.locator(".pick").filter(
        has=page.locator(f'[value="{entity_id}"], [data-id="{entity_id}"]')
    )


@picture("start-page")
def start_page(page: Page) -> None:
    pass


@picture("start-page-selected", "?screens", (1280, 920))
def start_page_selected(page: Page) -> None:
    for kind in ("dashboard", "tessera"):
        page.locator(f'[data-action=left][data-value="{kind}"]').click()
    card(page, "Movie").click()
    page.get_by_role("button", name="Related").click()


@picture("lights-and-switches", "?lamps", (1280, 1290))
def lights_and_switches(page: Page) -> None:
    page.get_by_role("button", name="Lights and switches").click()


@picture("scene-overlap", "?twice", (1280, 620))
def scene_overlap(page: Page) -> None:
    card(page, "Movie").click()
    page.locator(".bar").get_by_role("button", name="Open details").click()


@picture("repair-scene", "", (1280, 662))
def repair_scene(page: Page) -> None:
    card(page, "Cozy evening").click()
    page.locator(".bar").get_by_role("button", name="Open details").click()
    page.get_by_role("button", name="Repair scene").click()
    page.locator("select").nth(1).select_option("light.tree")


# ---- a user who works with the page ----


class Recorder:
    """Records the page, with a pointer that moves. The pointer is drawn on the pictures."""

    SCALE = 1.2
    POINTER = ((0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12))

    def __init__(self, page: Page) -> None:
        self.page = page
        self.frames: list[tuple[Image.Image, int]] = []
        self.at = (760.0, 640.0)
        self.now = shot(page)

    def add(self, ms: int, ring: int = 0) -> None:
        image = self.now.copy()
        draw = ImageDraw.Draw(image)
        x, y = (v * self.SCALE for v in self.at)
        if ring:
            draw.ellipse((x - ring, y - ring, x + ring, y + ring), outline="#4fc3f7", width=3)
        points = [(x + a * 1.3, y + b * 1.3) for a, b in self.POINTER]
        draw.polygon(points, fill="white", outline="black", width=2)
        self.frames.append((image, ms))

    def hold(self, ms: int) -> None:
        self.page.wait_for_timeout(250)
        self.now = shot(self.page)
        self.add(ms)

    def scroll(self, to: float) -> None:
        start = self.page.evaluate("scrollY")
        end = self.page.evaluate("document.documentElement.scrollHeight - innerHeight")
        to = max(0, min(to, end))
        if abs(to - start) < 2:
            return
        for k in range(1, 8):
            part = k / 7
            y = start + (to - start) * part * part * (3 - 2 * part)
            self.page.evaluate("y => scrollTo(0, y)", y)
            self.now = shot(self.page)
            self.add(FRAME)
        self.add(400)

    def show(self, item: Locator) -> tuple[float, float, float, float]:
        """Scroll, if the item is not in the free part of the window."""
        item.wait_for()
        box = item.bounding_box()
        assert box
        if self.page.locator("dialog[open]").count() == 0:
            height = self.page.viewport_size["height"]
            if box["y"] < 190 or box["y"] + box["height"] > height - 50:
                middle = box["y"] + box["height"] / 2
                self.scroll(self.page.evaluate("scrollY") + middle - height * 0.6)
                box = item.bounding_box()
                assert box
        return box["x"], box["y"], box["width"], box["height"]

    def click(self, item: Locator, after: int = 1200, x: float = 0.5) -> None:
        left, top, width, height = self.show(item)
        start, to = self.at, (left + width * x, top + height * 0.6)
        for k in range(1, 7):
            part = k / 6
            part = part * part * (3 - 2 * part)
            self.at = tuple(a + (b - a) * part for a, b in zip(start, to, strict=True))
            self.add(FRAME)
        self.page.mouse.move(*to)
        self.hold(240)
        self.page.evaluate("hideToast()")
        self.page.mouse.click(*to)
        self.add(FRAME, 12)
        self.page.wait_for_timeout(250)
        self.now = shot(self.page)
        self.add(FRAME, 20)
        self.add(after)

    def button(self, name: str, after: int = 1200, within: str = "") -> None:
        scope = self.page.locator(within) if within else self.page
        self.click(scope.get_by_role("button", name=name, exact=True).last, after)


def loop(name: str, query: str = ""):
    def add(work: Callable[[Recorder], None]):
        def make(browser: Browser, base: str) -> Path:
            url = f"{base}/demo.html{query}"
            recorder = Recorder(open_page(browser, url, (1100, 688), Recorder.SCALE))
            recorder.hold(1200)
            work(recorder)
            return save_animation(name, recorder.frames)

        MAKERS[name] = make
        return work

    return add


@loop("loop-see")
def see(r: Recorder) -> None:
    r.click(card(r.page, "Window lamp"), 600)
    r.show(card(r.page, "Window lamp"))  # the bar above is now higher
    r.add(2000)
    r.button("Only connected", 2200)
    r.button("Open details", 3600, ".bar")


@loop("loop-replace", "?story=replace")
def replace(r: Recorder) -> None:
    r.click(card(r.page, "Kitchen"), 1600)
    r.button("Open details", 1400, ".bar")
    r.button("Edit group", 1200)
    r.click(member(r.page, "light.dining"), 800, 0.04)
    r.click(member(r.page, "light.dining_new"), 1000, 0.04)
    r.button("Save", 1400)
    r.click(r.page.locator("dialog[open]").get_by_text("Change Kitchen"), 2200)
    r.button("Save group", 2200)
    r.button("Back", 3600)


@loop("loop-combine", "?story=combine")
def combine(r: Recorder) -> None:
    r.click(card(r.page, "Couch"), 1600)
    r.button("Open details", 1600, ".bar")
    r.button("Add lights", 1200)
    r.click(member(r.page, "light.shelf"), 600, 0.04)
    r.click(member(r.page, "switch.star"), 800, 0.04)
    r.button("Show preview", 2600)
    r.button("Create group", 2400)
    r.button("Show group", 2400)
    r.button("Back", 800)
    if r.page.get_by_role("button", name="Back", exact=True).count():
        r.button("Back", 800)
    r.click(card(r.page, "Couch all"), 3600)


@loop("loop-suggested")
def suggested(r: Recorder) -> None:
    idea = r.page.locator("[data-idea]").filter(has_text="Patio lights")
    r.show(idea)
    r.add(1200)
    r.click(idea.get_by_role("button", name="Create group"), 1800)
    r.button("Create", 2000)
    r.button("Create group", 2600, "dialog[open]")
    r.button("Use group", 2200)
    r.button("Close", 1400)
    if r.page.get_by_role("button", name="Back", exact=True).count():
        r.button("Back", 800)
    r.click(card(r.page, "Patio lights"), 3600)


@loop("loop-again", "?story=again")
def again(r: Recorder) -> None:
    group = card(r.page, "Living room")
    r.show(group)
    r.add(1800)
    r.button("Lights and switches (1)", 2200)
    r.click(r.page.get_by_text("Use this", exact=True), 3600)
    r.button("Replace", 300)
    r.scroll(0)
    r.add(2600)
    r.button("Close", 1600)
    while r.page.get_by_role("button", name="Back", exact=True).count():
        r.button("Back", 800)
    r.click(group, 3600)


# ---- an animation with its own page ----


def groups_and_scenes(browser: Browser, base: str) -> Path:
    page = open_page(browser, f"{base}/groups-and-scenes.html", (1320, 826), 1)
    frames = []
    for k in range(round(page.evaluate("LENGTH") * 1000 / FRAME)):
        page.evaluate("t => draw(t)", k * FRAME / 1000)
        frames.append((shot(page), FRAME))
    return save_animation("groups-and-scenes", frames, 90)  # the light of the lamps is soft


MAKERS["groups-and-scenes"] = groups_and_scenes


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass


Quiet.extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}


def make(name: str, base: str) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            path = MAKERS[name](browser, base)
        finally:
            browser.close()
    with Image.open(path) as image:
        size = "{} x {}".format(*image.size)
    return f"{path.relative_to(ROOT).as_posix()}: {size}, {path.stat().st_size // 1024} KB"


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("names", nargs="*", help="only these (default: all)")
    parser.add_argument("--list", action="store_true", help="show the names")
    options = parser.parse_args()
    if options.list:
        print("\n".join(MAKERS))
        return
    if unknown := set(options.names) - set(MAKERS):
        parser.error(f"unknown: {', '.join(sorted(unknown))}. Use --list to see the names")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/tools/pictures"
    failed = False
    with ProcessPoolExecutor(4) as pool:
        jobs = {n: pool.submit(make, n, base) for n in options.names or MAKERS}
        for name, job in jobs.items():
            try:
                print(job.result(), flush=True)
            except Exception as error:  # the others continue
                failed = True
                print(f"{name}: FAILED. {error}", flush=True)
    server.shutdown()
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
