"""Record docs/demo.webm: a ~60s walkthrough of the sofa app.

Run from anywhere with `python docs/make_demo.py`. The script boots
`app.main:app` under uvicorn on a free port (with GEMINI_API_KEY stripped
from the environment), records a headless Edge session at 390x844 while
clicking through the us-deferred sample and the /precheck flow, then moves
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
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
VIDEO_PATH = DOCS_DIR / "demo.webm"
VIDEO_LIMIT = 8 * 1024 * 1024  # the final clip must stay under 8 MiB

QUESTION_PAUSE_MS = 3_500  # dwell time after each answered question
QUESTION_BUDGET_S = 40.0   # hard cap on the whole interview phase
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


def first_visible(locator: Locator) -> Locator | None:
    """Return the first visible match of `locator`, or None."""
    for i in range(locator.count()):
        nth = locator.nth(i)
        try:
            if nth.is_visible():
                return nth
        except Exception:  # element detached between count() and check
            continue
    return None


def try_wait_visible(page: Page, selector: str, timeout_ms: int) -> None:
    """Wait for a selector to become visible; ignore timeouts."""
    try:
        page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
    except PlaywrightTimeoutError:
        pass


def pause_rest_of(page: Page, total_ms: int, anchor_monotonic: float) -> None:
    """Wait so that `total_ms` elapses in total since `anchor_monotonic`."""
    remaining = total_ms - int((time.monotonic() - anchor_monotonic) * 1000)
    if remaining > 0:
        page.wait_for_timeout(remaining)


def show_home(page: Page, base: str) -> None:
    """Load `/` (us-deferred sofa sample loads by default) and confirm it."""
    page.goto(f"{base}/")
    page.wait_for_timeout(1_500)
    page.mouse.wheel(0, 160)      # slight scroll to show the sample
    page.wait_for_timeout(900)
    page.mouse.wheel(0, -160)
    page.wait_for_timeout(1_600)  # ~4s on the home screen

    page.click("#confirm")
    page.wait_for_timeout(5_000)


def pick_answer(prompt: str) -> str:
    """Map a question's wording to a sensible demo answer."""
    if "each month" in prompt:
        return "100"
    if "apr" in prompt or "rate" in prompt:
        return "29.99"
    if "less would you pay" in prompt:
        return "50"
    return "0"


def answer_questions(page: Page, deadline: float) -> None:
    """Answer the #question interview until it hides (or the budget runs out)."""
    question = page.locator("#question").first
    for _ in range(10):  # hard cap on question count
        if time.monotonic() > deadline:
            break
        if question.count() == 0 or not question.is_visible():
            break

        text_input = question.locator("#q-input").first
        has_input = text_input.count() > 0 and text_input.is_visible()
        choice = first_visible(question.locator(".choices button:not(.idk)"))
        if not has_input and choice is None:
            break

        if has_input:
            try:
                prompt = (question.inner_text() or "").lower()
            except Exception:
                prompt = ""
            text_input.fill(pick_answer(prompt))
            page.wait_for_timeout(300)
            submit = question.locator("button[type='submit']").first
            if submit.count() > 0 and submit.is_visible():
                submit.click()
            else:
                text_input.press("Enter")
        else:
            # Prefer the interesting options, fall back to the first choice.
            for wanted in ("Deferred", "Use savings"):
                preferred = first_visible(
                    question.locator(".choices button:not(.idk)").filter(has_text=wanted)
                )
                if preferred is not None:
                    choice = preferred
                    break
            choice.click()

        page.wait_for_timeout(QUESTION_PAUSE_MS)


def show_number_detail(page: Page) -> None:
    """Open the first visible .num chip and peek at the #detail dialog."""
    chip = first_visible(page.locator("#output .num"))
    if chip is None:
        return
    opened = time.monotonic()
    chip.click()
    try_wait_visible(page, "#detail", 5_000)  # ~4s with the dialog open
    pause_rest_of(page, 4_000, opened)

    close = page.locator("#detail-close").first
    if close.count() > 0:
        try:
            close.click(timeout=5_000)
        except PlaywrightTimeoutError:
            pass
    page.wait_for_timeout(2_000)


def show_precheck(page: Page, base: str) -> None:
    """Run /precheck for us-deferred and hold on the #report."""
    page.goto(f"{base}/precheck")
    page.wait_for_timeout(800)
    try:
        page.select_option("#pre-sample", value="us-deferred")
    except PlaywrightTimeoutError:
        page.select_option("#pre-sample", label="us-deferred")
    page.wait_for_timeout(600)

    submitted = time.monotonic()
    page.click("#pre-form button[type='submit']")
    try_wait_visible(page, "#report", 15_000)
    pause_rest_of(page, 2_500, submitted)
    for _ in range(6):  # scroll through the report
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(1_300)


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
            show_home(page, base)
            answer_questions(page, deadline=time.monotonic() + QUESTION_BUDGET_S)
            show_number_detail(page)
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
