"""Record docs/demo.webm: a ~60s walkthrough of the price tag and the pre-publish proof.

Run from anywhere with `python docs/make_demo.py`. The script boots
`app.main:app` under uvicorn on a free port (with GEMINI_API_KEY stripped
from the environment), records a headless Edge session at 390x844 while
going through the phone offer and its /precheck report, then moves
the clip to docs/demo.webm. The uvicorn subprocess is always stopped in a
`finally:` block.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import (
    Page,
    sync_playwright,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
VIDEO_PATH = DOCS_DIR / "demo.webm"
VIDEO_LIMIT = 8 * 1024 * 1024  # the final clip must stay under 8 MiB

TARGET_DURATION_S = 55.0   # tail top-up keeps the clip in the ~55-65s window


def free_port() -> int:
    """Grab a free TCP port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_server(port: int) -> subprocess.Popen:
    """Run `uvicorn app.main:app` on a free port without GEMINI_API_KEY."""
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)  # keep the demo fully local/deterministic
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "127.0.0.1", "--port", str(port),
        ],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}/api/samples"
    deadline = time.monotonic() + 30.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"uvicorn exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return proc
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.4)
    raise RuntimeError(f"server never returned 200 from {url}")


def stop_server(proc: subprocess.Popen | None) -> None:
    """Always terminate (then kill) the uvicorn subprocess."""
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def walk_through(page: Page, base: str) -> None:
    """The phone offer: print the tag, drag, answer, settle, open the cases."""
    page.goto(f"{base}/")
    page.wait_for_function("() => !document.querySelector('#confirm').disabled")
    page.wait_for_timeout(4_000)
    page.click("#confirm")
    page.wait_for_selector("#q-slider")
    page.wait_for_timeout(4_500)

    page.locator("#cases-title").scroll_into_view_if_needed()
    page.locator("#cases-title").click()
    page.wait_for_selector("#cases-note:not(:empty)")
    page.locator("#allcases").evaluate("e => e.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(4_500)
    page.locator("#cases-title").click()
    page.locator("#q-slider").evaluate("e => e.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(600)

    slider = page.locator("#q-slider")
    slider.scroll_into_view_if_needed()
    box = slider.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] / 2, y)
    page.mouse.down()
    for share in (0.35, 0.15, 0.5):
        page.mouse.move(box["x"] + box["width"] * share, y, steps=14)
        page.wait_for_timeout(1_400)
    page.mouse.up()
    page.locator("#q-input").fill("3000")
    page.wait_for_timeout(1_200)
    page.locator("#question button", has_text="Answer").click()
    page.wait_for_timeout(4_500)
    page.locator("#question .choices button", has_text="Use savings").click()
    page.wait_for_selector("#decided:not([hidden])")
    page.wait_for_timeout(5_000)


def show_precheck(page: Page, base: str) -> None:
    """The other view: the same offer as a corrected proof."""
    page.goto(f"{base}/precheck")
    page.wait_for_selector("#pre-sample option[value=in-nocost]", state="attached")
    page.wait_for_timeout(1_200)
    page.select_option("#pre-sample", value="in-nocost")
    page.click("#pre-form button[type='submit']")
    page.wait_for_selector("#report", state="visible")
    page.locator("#report").evaluate("e => e.scrollIntoView({block: 'start'})")
    page.wait_for_timeout(2_000)
    page.locator(".proof-ad").evaluate("e => e.scrollIntoView({block: 'start'})")
    page.wait_for_timeout(5_500)
    page.locator(".proof-notes").evaluate("e => e.scrollIntoView({block: 'start'})")
    page.wait_for_timeout(4_000)


def hold_for_target_length(page: Page, started: float) -> None:
    """Top up the tail so the recording lands in the ~55-65s window."""
    elapsed = time.monotonic() - started
    top_up = min(12.0, max(0.0, TARGET_DURATION_S - elapsed))
    if top_up > 0:
        page.wait_for_timeout(int(top_up * 1000))


def publish_video(tmp_dir: str, started: float) -> None:
    """Move the finished .webm to docs/demo.webm and verify its size."""
    recordings = sorted(Path(tmp_dir).glob("*.webm"))
    if not recordings:
        raise RuntimeError("Playwright produced no .webm recording")
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    if VIDEO_PATH.exists():
        VIDEO_PATH.unlink()
    shutil.move(str(recordings[0]), str(VIDEO_PATH))

    if not VIDEO_PATH.exists():
        raise RuntimeError("docs/demo.webm was not written")
    size = VIDEO_PATH.stat().st_size
    if size >= VIDEO_LIMIT:
        raise RuntimeError(f"docs/demo.webm is {size} bytes (limit is {VIDEO_LIMIT})")
    print(
        f"docs/demo.webm: {size} bytes ({size / 1024:.0f} KiB), "
        f"session length ~{time.monotonic() - started:.0f}s"
    )


def record_demo(tmp_dir: str, port: int) -> None:
    """Drive the app with headless Edge and record the whole session."""
    base = f"http://127.0.0.1:{port}"
    started = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)  # one browser at a time
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            record_video_dir=tmp_dir,
            record_video_size={"width": 390, "height": 844},
        )
        page = context.new_page()
        page.set_default_timeout(10_000)
        try:
            walk_through(page, base)
            show_precheck(page, base)
            hold_for_target_length(page, started)
        finally:
            page.close()
            context.close()
            browser.close()
    publish_video(tmp_dir, started)


def main() -> None:
    tmp_dir = tempfile.mkdtemp(prefix="make-demo-")
    server: subprocess.Popen | None = None
    try:
        port = free_port()
        server = start_server(port)
        print(f"recording demo against http://127.0.0.1:{port}")
        record_demo(tmp_dir, port)
    finally:
        stop_server(server)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
