"""End-to-end fixtures: boots the FastAPI app (app.main:app) under uvicorn
and drives it with Playwright against headless Microsoft Edge (msedge),
or Playwright's own Chromium when Edge is missing."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

try:
    from playwright.sync_api import Browser, BrowserContext, ConsoleMessage, Page, sync_playwright
except ImportError:  # pragma: no cover - environment without Playwright
    sync_playwright = None  # type: ignore[assignment]
    pytest.skip('playwright not installed', allow_module_level=True)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VIEWPORT = (1280, 720)
SERVER_STARTUP_TIMEOUT = 15.0
POLL_INTERVAL = 0.25
FORBIDDEN_TEXT = ('NaN', 'undefined', 'null', 'Infinity', '[object')


def assert_clean(page: Page, errors: list[str], allow_statuses: tuple[int, ...] = ()) -> None:
    """Assert the page rendered without errors, horizontal overflow,
    or leaked debug tokens in its visible text.

    Console entries reporting an HTTP status listed in ``allow_statuses``
    are ignored, so tests that intentionally trigger those responses
    (e.g. the missing-GEMINI_API_KEY 503 path) still pass; every other
    console/page error still fails the assertion.
    """
    unexpected = [
        error
        for error in errors
        if not any(f'status of {code} ' in error for code in allow_statuses)
    ]
    assert unexpected == [], f'console/page errors were captured: {unexpected}'
    no_horizontal_overflow = page.evaluate(
        'document.documentElement.scrollWidth <= document.documentElement.clientWidth'
    )
    assert no_horizontal_overflow, 'page content overflows horizontally'
    visible_text = page.evaluate('document.body.innerText') or ''
    for token in FORBIDDEN_TEXT:
        assert token not in visible_text, f'visible text contains forbidden token {token!r}'


class PageHarness:
    """A Playwright page plus the console/page errors collected from it."""

    def __init__(self, page: Page, errors: list[str]) -> None:
        self.page = page
        self.errors = errors

    def assert_clean(self, allow_statuses: tuple[int, ...] = ()) -> None:
        assert_clean(self.page, self.errors, allow_statuses)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.fixture(scope='session')
def server_url() -> Iterator[str]:
    """Start ``uvicorn app.main:app`` on a free 127.0.0.1 port and yield its base URL."""
    port = _free_port()
    base_url = f'http://127.0.0.1:{port}'
    env = os.environ.copy()
    env.pop('GEMINI_API_KEY', None)  # keep e2e runs hermetic
    env['UNSAID_RATE_LIMIT'] = '1000'
    log_file = tempfile.TemporaryFile('w+', encoding='utf-8')
    command = [
        sys.executable, '-m', 'uvicorn', 'app.main:app',
        '--host', '127.0.0.1', '--port', str(port),
    ]
    proc = subprocess.Popen(
        command,
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )

    def fail(message: str) -> None:
        log_file.flush()
        log_file.seek(0)
        tail = log_file.read()[-2000:]
        pytest.fail(f'{message}\n--- server log tail ---\n{tail}')

    try:
        deadline = time.monotonic() + SERVER_STARTUP_TIMEOUT
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                fail(f'uvicorn exited early with code {proc.returncode}')
            try:
                with urllib.request.urlopen(f'{base_url}/api/samples', timeout=2.0) as response:
                    if response.status == 200:
                        ready = True
                        break
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(POLL_INTERVAL)
        if not ready:
            fail(f'server did not become ready within {SERVER_STARTUP_TIMEOUT:.0f}s')
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        log_file.close()


@pytest.fixture(scope='session')
def browser() -> Iterator[Browser]:
    """A single headless browser (msedge, else Chromium) shared by the whole test session."""
    with sync_playwright() as p:
        try:
            instance = p.chromium.launch(channel='msedge', headless=True)
        except Exception:
            try:
                instance = p.chromium.launch(headless=True)
            except Exception as exc:
                pytest.skip(f'neither msedge nor Playwright Chromium is available: {exc}')
        try:
            yield instance
        finally:
            instance.close()


@pytest.fixture(scope='function')
def make_page(browser: Browser) -> Callable[..., PageHarness]:
    """Factory fixture: ``open_page(width, height)`` -> :class:`PageHarness`.

    Every context created through the factory is closed when the test finishes.
    """
    opened: list[BrowserContext] = []

    def open_page(width: int = DEFAULT_VIEWPORT[0], height: int = DEFAULT_VIEWPORT[1]) -> PageHarness:
        context = browser.new_context(viewport={'width': width, 'height': height})
        opened.append(context)
        page = context.new_page()
        errors: list[str] = []

        def on_console(message: ConsoleMessage) -> None:
            if message.type == 'error':
                errors.append(f'console.error: {message.text}')

        page.on('console', on_console)
        page.on('pageerror', lambda exc: errors.append(f'pageerror: {exc}'))
        return PageHarness(page, errors)

    try:
        yield open_page
    finally:
        for context in opened:
            try:
                context.close()
            except Exception:  # pragma: no cover - best-effort teardown
                pass


@pytest.fixture(scope='function')
def e2e_page(request: pytest.FixtureRequest, make_page: Callable[..., PageHarness]) -> PageHarness:
    """Ready-to-use page with console/pageerror tracking.

    Override the viewport via indirect parametrization::

        @pytest.mark.parametrize('e2e_page', [(390, 844)], indirect=True)
    """
    width, height = getattr(request, 'param', DEFAULT_VIEWPORT)
    return make_page(width, height)
