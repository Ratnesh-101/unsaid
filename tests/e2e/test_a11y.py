"""End-to-end accessibility tests for the sample application.

Checks (all thresholds are hard requirements; failures are real findings):

1. Target size: every visible ``button, a, summary, input, select`` must be
   >= 44x44 px (``button.num`` is exempt only at >= 24x24 px), measured on
   ``/`` after confirming each sample and on ``/precheck`` after running
   ``us-deferred``, at viewports (390, 844) and (1366, 768).
2. Contrast: visible text must reach 4.5:1 (3:1 when font size >= 24px, or
   >= 19px bold) against its real effective background (ancestor walk with
   alpha compositing plus linear-gradient fallback), on the same pages.
3. Horizontal overflow: ``documentElement.scrollWidth <= clientWidth`` on
   ``/`` (before and after confirm) and on ``/precheck`` (after running
   ``us-deferred``) at viewports (195, 422) and (683, 384).
4. Reduced motion: with ``prefers-reduced-motion: reduce`` no running
   animation may exist on ``/`` (load + confirm) or ``/precheck``.

Each test case creates exactly one browser context at a time and always
closes it, so a failed assertion never leaks a context.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from playwright.sync_api import Browser, Page, TimeoutError as PlaywrightTimeoutError

SAMPLE_IDS = ("us-deferred", "in-nocost", "disclosed-cheap")
TARGET_VIEWPORTS = ((390, 844), (1366, 768))
OVERFLOW_VIEWPORTS = ((195, 422), (683, 384))
REDUCED_MOTION_VIEWPORT = (390, 844)
WAIT_TIMEOUT_MS = 15_000

_CONFIRM_ENABLED_JS = (
    "() => { const b = document.querySelector('#confirm');"
    " return !!b && !b.disabled && b.getAttribute('aria-disabled') !== 'true'; }"
)
_HEADLINE_READY_JS = (
    "() => { const h = document.querySelector('#headline');"
    " return !!h && (h.textContent || '').trim().length > 0; }"
)
_OVERFLOW_JS = (
    "() => ({"
    " scrollWidth: document.documentElement.scrollWidth,"
    " clientWidth: document.documentElement.clientWidth })"
)

# Shared in-page helpers. Every evaluate() script below embeds this block so
# each script is fully self-contained inside its arrow-function body.
_JS_HELPERS = r"""
  // Parse "rgb(...)" / "rgba(...)" (comma or space syntax, % or 0-1 alpha).
  function parseColor(str) {
    if (!str || typeof str !== 'string') return null;
    const m = str.match(/rgba?\(([^)]*)\)/i);
    if (!m) return null;
    const segs = m[1].split(/[\s,\/]+/).filter(function (s) { return s.length > 0; });
    if (segs.length < 3) return null;
    function chan(s) {
      const v = s.indexOf('%') >= 0 ? parseFloat(s) * 2.55 : parseFloat(s);
      return Math.round(v);
    }
    const r = chan(segs[0]);
    const g = chan(segs[1]);
    const b = chan(segs[2]);
    let a = 1;
    if (segs.length >= 4) {
      const raw = segs[3];
      a = raw.indexOf('%') >= 0 ? parseFloat(raw) / 100 : parseFloat(raw);
    }
    if ([r, g, b, a].some(function (x) { return Number.isNaN(x); })) return null;
    return { r: r, g: g, b: b, a: Math.max(0, Math.min(1, a)) };
  }

  // Extract every rgb/rgba color stop from a linear-gradient(...) image.
  function parseGradientStops(image) {
    const stops = [];
    const re = /rgba?\([^)]*\)/gi;
    let m;
    while ((m = re.exec(image)) !== null) {
      const c = parseColor(m[0]);
      if (c) stops.push(c);
    }
    return stops;
  }

  // Source-over alpha compositing of `top` over `bottom`.
  function composite(top, bottom) {
    const a = top.a + bottom.a * (1 - top.a);
    if (a <= 0) return { r: 0, g: 0, b: 0, a: 0 };
    return {
      r: Math.round((top.r * top.a + bottom.r * bottom.a * (1 - top.a)) / a),
      g: Math.round((top.g * top.a + bottom.g * bottom.a * (1 - top.a)) / a),
      b: Math.round((top.b * top.a + bottom.b * bottom.a * (1 - top.a)) / a),
      a: a,
    };
  }

  // Composite a top-first layer stack over `base`.
  function compositeAll(topFirst, base) {
    let out = base;
    for (let i = topFirst.length - 1; i >= 0; i--) out = composite(topFirst[i], out);
    return out;
  }

  function luminance(c) {
    function f(v) {
      v = v / 255;
      return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    }
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }

  function contrastRatio(fg, bg) {
    const l1 = luminance(fg);
    const l2 = luminance(bg);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }

  function formatColor(c) {
    if (!c) return 'unknown';
    if (c.a >= 1) return 'rgb(' + c.r + ', ' + c.g + ', ' + c.b + ')';
    return 'rgba(' + c.r + ', ' + c.g + ', ' + c.b + ', ' + Number(c.a.toFixed(3)) + ')';
  }

  // Readable identifier: tag/#id/.class/[attr] path, up to 4 levels.
  function describe(el) {
    const parts = [];
    let node = el;
    let depth = 0;
    while (node && node.nodeType === 1 && depth < 4) {
      let part = node.nodeName.toLowerCase();
      if (node.id) {
        part += '#' + node.id;
        parts.unshift(part);
        break;
      }
      if (node.classList && node.classList.length > 0) {
        part += '.' + Array.prototype.slice.call(node.classList, 0, 2).join('.');
      }
      const dataId = node.getAttribute('data-id');
      if (dataId) part += '[data-id="' + dataId + '"]';
      const nameAttr = node.getAttribute('name');
      if (nameAttr) part += '[name="' + nameAttr + '"]';
      const typeAttr = node.getAttribute('type');
      if (typeAttr) part += '[type="' + typeAttr + '"]';
      const parent = node.parentElement;
      if (parent) {
        const same = Array.prototype.filter.call(
          parent.children,
          function (c) { return c.nodeName === node.nodeName; }
        );
        if (same.length > 1) part += ':nth-of-type(' + (same.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      node = parent;
      depth++;
    }
    return parts.length > 0 ? parts.join(' > ') : el.nodeName.toLowerCase();
  }

  function snippet(el) {
    let t = '';
    if (el.tagName === 'INPUT' || el.tagName === 'SELECT') {
      t = el.value || el.placeholder || el.getAttribute('aria-label') || el.title || '';
    } else {
      t = el.textContent || el.getAttribute('aria-label') || '';
    }
    t = String(t).replace(/\s+/g, ' ').trim();
    return t.length > 48 ? t.slice(0, 45) + '...' : t;
  }

  // .vh class or clip-based sr-only pattern.
  function isSrOnly(el) {
    if (el.classList.contains('vh')) return true;
    const cs = getComputedStyle(el);
    const clipPath = String(cs.clipPath || 'none').replace(/\s+/g, '');
    if (clipPath !== 'none' && clipPath.indexOf('inset(50') === 0) return true;
    const clip = String(cs.clip || 'auto').replace(/\s+/g, '');
    if (clip.indexOf('rect(0') === 0) return true;
    return false;
  }

  function isUnfocusedSkip(el) {
    return el.classList.contains('skip') && document.activeElement !== el;
  }

  function inClosedDetails(el) {
    const det = el.closest('details');
    return !!(det && !det.open && el.nodeName.toLowerCase() !== 'summary');
  }

  function hasHiddenAncestor(el) {
    let node = el;
    while (node && node.nodeType === 1) {
      if (node.hasAttribute('hidden')) return true;
      if (getComputedStyle(node).display === 'none') return true;
      node = node.parentElement;
    }
    return false;
  }

  function opacityZero(el) {
    let node = el;
    while (node && node.nodeType === 1) {
      if (parseFloat(getComputedStyle(node).opacity) === 0) return true;
      node = node.parentElement;
    }
    return false;
  }

  function targetVisible(el) {
    if (!el || !el.isConnected) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse') return false;
    if (isSrOnly(el)) return false;
    if (isUnfocusedSkip(el)) return false;
    if (inClosedDetails(el)) return false;
    if (hasHiddenAncestor(el)) return false;
    const rect = el.getBoundingClientRect();
    return !(rect.width === 0 && rect.height === 0);
  }

  function textVisible(el) {
    if (!el || !el.isConnected) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse') return false;
    if (isSrOnly(el)) return false;
    if (isUnfocusedSkip(el)) return false;
    if (inClosedDetails(el)) return false;
    if (hasHiddenAncestor(el)) return false;
    if (opacityZero(el)) return false;
    const rect = el.getBoundingClientRect();
    return !(rect.width === 0 && rect.height === 0);
  }

  // Real effective background color(s) behind `el`: walk ancestors, composite
  // alpha over parent/white, and fall back to linear-gradient color stops when
  // backgroundColor is transparent. Gradient text is judged against the worst
  // (lowest-contrast) stop.
  function effectiveBackgrounds(el) {
    const WHITE = { r: 255, g: 255, b: 255, a: 1 };
    const above = [];
    let node = el;
    while (node && node.nodeType === 1) {
      const cs = getComputedStyle(node);
      const bg = parseColor(cs.backgroundColor);
      if (bg && bg.a >= 1) return [compositeAll(above.concat([bg]), WHITE)];
      if (bg && bg.a > 0) {
        above.push(bg);
      } else if (cs.backgroundImage && /linear-gradient/i.test(cs.backgroundImage)) {
        const stops = parseGradientStops(cs.backgroundImage).filter(function (c) {
          return c && c.a > 0;
        });
        if (stops.length > 0) {
          return stops.map(function (s) {
            return compositeAll(above, s.a >= 1 ? s : composite(s, WHITE));
          });
        }
      }
      node = node.parentElement;
    }
    return [compositeAll(above, WHITE)];
  }
"""

_TARGET_SIZE_JS = r"""() => {
""" + _JS_HELPERS + r"""
  const failures = [];
  const els = Array.prototype.slice.call(
    document.querySelectorAll('button, a, summary, input, select')
  );
  for (let i = 0; i < els.length; i++) {
    const el = els[i];
    if (!targetVisible(el)) continue;
    const rect = el.getBoundingClientRect();
    const min = el.matches('button.num') ? 24 : 44;
    if (rect.width < min || rect.height < min) {
      failures.push({
        id: describe(el),
        text: snippet(el),
        w: rect.width,
        h: rect.height,
        min: min,
      });
    }
  }
  return failures;
}"""

_CONTRAST_JS = r"""() => {
""" + _JS_HELPERS + r"""
  const failures = [];
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  const textNodes = [];
  while (walker.nextNode()) textNodes.push(walker.currentNode);
  for (let i = 0; i < textNodes.length; i++) {
    const raw = textNodes[i].textContent || '';
    if (!raw.trim()) continue;
    const el = textNodes[i].parentElement;
    if (!el || !el.isConnected || seen.has(el)) continue;
    seen.add(el);
    if (!textVisible(el)) continue;
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    if (!fg) continue;
    const fontSize = parseFloat(cs.fontSize) || 0;
    let fontWeight = parseInt(cs.fontWeight, 10);
    if (Number.isNaN(fontWeight)) {
      fontWeight = /bold/i.test(String(cs.fontWeight || '')) ? 700 : 400;
    }
    const required = (fontSize >= 24 || (fontWeight >= 700 && fontSize >= 19)) ? 3.0 : 4.5;
    const backgrounds = effectiveBackgrounds(el);
    let worst = null;
    for (let j = 0; j < backgrounds.length; j++) {
      const bg = backgrounds[j];
      const effectiveFg = fg.a >= 1 ? fg : composite(fg, bg);
      const r = contrastRatio(effectiveFg, bg);
      if (!worst || r < worst.ratio) worst = { ratio: r, bg: bg };
    }
    if (worst && worst.ratio + 1e-9 < required) {
      failures.push({
        id: describe(el),
        text: snippet(el),
        fg: formatColor(fg),
        bg: formatColor(worst.bg),
        fontSize: Math.round(fontSize * 10) / 10,
        fontWeight: fontWeight,
        ratio: Math.round(worst.ratio * 100) / 100,
        required: required,
      });
    }
  }
  return failures;
}"""

_RUNNING_ANIMATIONS_JS = r"""() => {
""" + _JS_HELPERS + r"""
  return document.getAnimations()
    .filter(function (a) { return a.playState === 'running'; })
    .map(function (a) {
      let target = null;
      try {
        const effectTarget = a.effect && a.effect.target;
        if (effectTarget && effectTarget.nodeType === 1) {
          target = describe(effectTarget);
        } else if (a.effect && a.effect.pseudoElement) {
          target = String(a.effect.pseudoElement);
        }
      } catch (err) {
        target = null;
      }
      let name = '';
      try {
        if (typeof a.animationName === 'string') {
          name = a.animationName;
        } else if (typeof a.transitionProperty === 'string') {
          name = 'transition:' + a.transitionProperty;
        }
      } catch (err) {
        name = '';
      }
      let duration = null;
      try {
        if (a.effect && a.effect.getTiming) {
          duration = a.effect.getTiming().duration;
        }
      } catch (err) {
        duration = null;
      }
      return {
        type: (a.constructor && a.constructor.name) || 'Animation',
        name: name,
        target: target,
        duration: duration,
        playState: a.playState,
      };
    });
}"""


def _trim_num(value) -> str:
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return text or "0"


def _format_target_failures(label: str, failures: list) -> str:
    lines = [
        f"Target size failures on {label} "
        f"(required >= 44x44px, or >= 24x24px for button.num):"
    ]
    for item in failures:
        lines.append(
            f"  - {item['id']} | text={item['text']!r} | "
            f"{_trim_num(item['w'])}x{_trim_num(item['h'])}px < required "
            f"{item['min']}x{item['min']}px"
        )
    return "\n".join(lines)


def _format_contrast_failures(label: str, failures: list) -> str:
    lines = [f"Contrast failures on {label} (thresholds: 4.5:1 normal, 3:1 large text):"]
    for item in failures:
        lines.append(
            f"  - {item['id']} | text={item['text']!r} | fg={item['fg']} bg={item['bg']} | "
            f"font {item['fontSize']}px / weight {item['fontWeight']} | "
            f"{_trim_num(item['ratio'])}:1 < {_trim_num(item['required'])}:1"
        )
    return "\n".join(lines)


def _format_running_animations(label: str, animations: list) -> str:
    lines = [f"Running animations found on {label} (reduced motion requires none):"]
    for item in animations:
        name = item.get("name") or ""
        lines.append(
            f"  - {item.get('type') or 'Animation'} | name={name!r} | "
            f"target={item.get('target') or 'unknown'} | duration={item.get('duration')} | "
            f"playState={item.get('playState')}"
        )
    return "\n".join(lines)


@contextmanager
def _page(
    browser: Browser,
    viewport: tuple[int, int],
    reduced_motion: str | None = None,
) -> Iterator[Page]:
    """One fresh context + page per test case; always closed in finally."""
    options = {"viewport": {"width": viewport[0], "height": viewport[1]}}
    if reduced_motion is not None:
        options["reduced_motion"] = reduced_motion
    context = browser.new_context(**options)
    page = None
    try:
        page = context.new_page()
        page.set_default_timeout(WAIT_TIMEOUT_MS)
        yield page
    finally:
        if page is not None:
            page.close()
        context.close()


def _settle(page: Page) -> None:
    """Let transient animations/transitions finish so measurements are stable."""
    try:
        page.wait_for_function(
            "() => document.getAnimations()"
            ".filter(function (a) { return a.playState === 'running'; }).length === 0",
            timeout=2_000,
        )
    except PlaywrightTimeoutError:
        page.wait_for_timeout(200)


def _open_home(page: Page, base_url: str, sample_id: str) -> None:
    """Load /, pick the sample and wait until #confirm is enabled."""
    page.goto(base_url + "/")
    page.wait_for_selector(
        f"#samples button[data-id='{sample_id}']", state="visible", timeout=WAIT_TIMEOUT_MS
    )
    page.click(f"#samples button[data-id='{sample_id}']")
    page.wait_for_function(_CONFIRM_ENABLED_JS, timeout=WAIT_TIMEOUT_MS)


def _confirm(page: Page) -> None:
    """Click #confirm, then wait for #output visible and #headline non-empty."""
    page.click("#confirm")
    page.wait_for_selector("#output", state="visible", timeout=WAIT_TIMEOUT_MS)
    page.wait_for_function(_HEADLINE_READY_JS, timeout=WAIT_TIMEOUT_MS)


def _run_precheck(page: Page, base_url: str) -> None:
    """Load /precheck, run sample 'us-deferred' and wait for #report."""
    page.goto(base_url + "/precheck")
    page.wait_for_selector(
        "#pre-sample option[value='us-deferred']", state="attached", timeout=WAIT_TIMEOUT_MS
    )
    page.select_option("#pre-sample", "us-deferred")
    page.click("#pre-form button[type='submit']")
    page.wait_for_selector("#report", state="visible", timeout=WAIT_TIMEOUT_MS)


def _assert_no_horizontal_overflow(page: Page, label: str) -> None:
    metrics = page.evaluate(_OVERFLOW_JS)
    assert metrics["scrollWidth"] <= metrics["clientWidth"], (
        f"Horizontal overflow on {label}: documentElement scrollWidth "
        f"{metrics['scrollWidth']}px > clientWidth {metrics['clientWidth']}px"
    )


# --- 1. Target size ----------------------------------------------------------


@pytest.mark.parametrize("sample_id", SAMPLE_IDS)
@pytest.mark.parametrize(("vw", "vh"), TARGET_VIEWPORTS)
def test_target_size_home_after_confirm(browser, server_url, vw, vh, sample_id):
    """Interactive elements on / after confirm meet the 44x44px target size."""
    with _page(browser, (vw, vh)) as page:
        _open_home(page, server_url.rstrip("/"), sample_id)
        _confirm(page)
        _settle(page)
        failures = page.evaluate(_TARGET_SIZE_JS)
        assert not failures, _format_target_failures(
            f"/ after confirm '{sample_id}' at {vw}x{vh}", failures
        )


@pytest.mark.parametrize(("vw", "vh"), TARGET_VIEWPORTS)
def test_target_size_precheck_after_run(browser, server_url, vw, vh):
    """Interactive elements on /precheck after the run meet the target size."""
    with _page(browser, (vw, vh)) as page:
        _run_precheck(page, server_url.rstrip("/"))
        _settle(page)
        failures = page.evaluate(_TARGET_SIZE_JS)
        assert not failures, _format_target_failures(
            f"/precheck after running 'us-deferred' at {vw}x{vh}", failures
        )


# --- 2. Contrast -------------------------------------------------------------


@pytest.mark.parametrize("sample_id", SAMPLE_IDS)
@pytest.mark.parametrize(("vw", "vh"), TARGET_VIEWPORTS)
def test_contrast_home_after_confirm(browser, server_url, vw, vh, sample_id):
    """Visible text on / after confirm meets the WCAG contrast thresholds."""
    with _page(browser, (vw, vh)) as page:
        _open_home(page, server_url.rstrip("/"), sample_id)
        _confirm(page)
        _settle(page)
        failures = page.evaluate(_CONTRAST_JS)
        assert not failures, _format_contrast_failures(
            f"/ after confirm '{sample_id}' at {vw}x{vh}", failures
        )


@pytest.mark.parametrize(("vw", "vh"), TARGET_VIEWPORTS)
def test_contrast_precheck_after_run(browser, server_url, vw, vh):
    """Visible text on /precheck after the run meets the contrast thresholds."""
    with _page(browser, (vw, vh)) as page:
        _run_precheck(page, server_url.rstrip("/"))
        _settle(page)
        failures = page.evaluate(_CONTRAST_JS)
        assert not failures, _format_contrast_failures(
            f"/precheck after running 'us-deferred' at {vw}x{vh}", failures
        )


# --- 3. Horizontal overflow ---------------------------------------------------


@pytest.mark.parametrize(("vw", "vh"), OVERFLOW_VIEWPORTS)
def test_no_horizontal_overflow(browser, server_url, vw, vh):
    """documentElement must never scroll horizontally at narrow viewports."""
    base_url = server_url.rstrip("/")
    with _page(browser, (vw, vh)) as page:
        page.goto(base_url + "/")
        page.wait_for_selector(
            "#samples button[data-id='us-deferred']", state="visible", timeout=WAIT_TIMEOUT_MS
        )
        _assert_no_horizontal_overflow(page, f"/ at {vw}x{vh} (before confirm)")

        page.click("#samples button[data-id='us-deferred']")
        page.wait_for_function(_CONFIRM_ENABLED_JS, timeout=WAIT_TIMEOUT_MS)
        _confirm(page)
        _settle(page)
        _assert_no_horizontal_overflow(page, f"/ at {vw}x{vh} (after confirm 'us-deferred')")

        _run_precheck(page, base_url)
        _settle(page)
        _assert_no_horizontal_overflow(
            page, f"/precheck at {vw}x{vh} (after running 'us-deferred')"
        )


# --- 4. Reduced motion --------------------------------------------------------


def test_reduced_motion_no_running_animations(browser, server_url):
    """With prefers-reduced-motion: reduce, no animation may be running."""
    base_url = server_url.rstrip("/")
    vw, vh = REDUCED_MOTION_VIEWPORT
    with _page(browser, (vw, vh), reduced_motion="reduce") as page:
        page.goto(base_url + "/")
        page.wait_for_selector(
            "#samples button[data-id='us-deferred']", state="visible", timeout=WAIT_TIMEOUT_MS
        )
        running = page.evaluate(_RUNNING_ANIMATIONS_JS)
        assert not running, _format_running_animations(f"/ after load at {vw}x{vh}", running)

        page.click("#samples button[data-id='us-deferred']")
        page.wait_for_function(_CONFIRM_ENABLED_JS, timeout=WAIT_TIMEOUT_MS)
        _confirm(page)
        running = page.evaluate(_RUNNING_ANIMATIONS_JS)
        assert not running, _format_running_animations(
            f"/ after confirm 'us-deferred' at {vw}x{vh}", running
        )

        _run_precheck(page, base_url)
        running = page.evaluate(_RUNNING_ANIMATIONS_JS)
        assert not running, _format_running_animations(
            f"/precheck after running 'us-deferred' at {vw}x{vh}", running
        )
