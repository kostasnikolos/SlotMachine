"""feature_capture.py - stills of the Lure and the Feeding from the running game, for the owner and the reviewer.

    python scripts/canvas/feature_capture.py [--url http://localhost:8090] [--out artifacts/canvas]

Uses the scripted hooks (window.__lure.demo, window.__feeding.demo), so it does not buy or spin anything.
Writes feat_lure_lit.png, feat_lure_hit.png, feat_feed_1.png .. feat_feed_4_last.png and feat_sheet.jpg (all six).
A headless page keeps its own clock, so each shot waits for the moment to finish before it is taken.
"""
import argparse
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

REPO = Path(__file__).resolve().parents[2]


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8090")
    ap.add_argument("--out", default=str(REPO / "artifacts" / "canvas"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        pg = await b.new_page(viewport={"width": 1600, "height": 900})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto(a.url + "/static/canvas/index.html?pass=0&intro=0"); await pg.wait_for_timeout(4000)

        async def shot(name):
            # a headless page only advances CSS transitions when frames are produced: pump a few before the still
            for _ in range(8):                      # a throwaway screenshot forces a frame; rAF alone can stall here
                await pg.screenshot(clip={"x": 0, "y": 0, "width": 8, "height": 8}); await pg.wait_for_timeout(60)
            await pg.screenshot(path=str(out / (name + ".png")), clip={"x": 300, "y": 40, "width": 1000, "height": 760})

        await pg.evaluate("window.__lure.demo([[1,1,3],[3,0,2],[2,2,5]])"); await pg.wait_for_timeout(1200); await shot("feat_lure_lit")
        await pg.evaluate("window.__lure.hit([[1,1],[2,2]],8)"); await pg.wait_for_timeout(450); await shot("feat_lure_hit")
        await pg.evaluate("window.__lure.clear()"); await pg.wait_for_timeout(900)
        await pg.evaluate("window.__canvasGame.setState({cols: 6})"); await pg.wait_for_timeout(800)   # the Core's board
        await pg.evaluate("window.__feeding.demo(0)"); await pg.wait_for_timeout(1300); await shot("feat_feed_1")
        await pg.evaluate("window.__feeding.demo(1)"); await pg.wait_for_timeout(900); await shot("feat_feed_2_grown")
        await pg.evaluate("window.__feeding.demo(2)"); await pg.wait_for_timeout(900); await shot("feat_feed_3_pays")
        await pg.evaluate("window.__feeding.demo(3)"); await pg.wait_for_timeout(1600); await shot("feat_feed_4_last")
        await b.close()
    print("page errors:", errors or "none")
    names = ["feat_lure_lit", "feat_lure_hit", "feat_feed_1", "feat_feed_2_grown", "feat_feed_3_pays", "feat_feed_4_last"]
    import subprocess
    args = []
    for n in names:
        args += ["-i", str(out / (n + ".png"))]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex",
                    f"concat=n={len(names)}:v=1:a=0,scale=800:-1,tile=3x2", "-frames:v", "1", "-q:v", "3", str(out / "feat_sheet.jpg")], check=True)
    print("WROTE", out / "feat_sheet.jpg")


asyncio.run(main())
