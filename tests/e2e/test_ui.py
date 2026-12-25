"""E2E UI tests: samples, questions, undo, stale edits, invalid inputs, assumptions, dialog, uploads, precheck, keyboard."""

import re

import pytest
from playwright.sync_api import expect

SAMPLES = ("us-deferred", "in-nocost", "disclosed-cheap")

QUESTION_ADVANCED_JS = """old => {
  const q = document.querySelector('#question');
  if (!q) return true;
  const cs = getComputedStyle(q);
  if (cs.display === 'none' || cs.visibility === 'hidden') return true;
  const t = q.querySelector('#q-title');
  return !t || t.innerText.trim() !== old;
}
"""

DONE_RE = re.compile(r"Can[’']t tell yet|No more questions")
NON_EMPTY_RE = re.compile(r"\S")


def _load_sample(page, sample_id):
    page.locator(f"#samples button[data-id='{sample_id}']").click()
    confirm = page.locator("#confirm")
    expect(confirm).to_be_enabled()
    confirm.click()
    expect(page.locator("#output")).to_be_visible()
    expect(page.locator("#headline")).to_contain_text(NON_EMPTY_RE)


def _question_title(page):
    return page.locator("#q-title").inner_text().strip()


def _has_question(page):
    q = page.locator("#question")
    if q.count() == 0 or not q.is_visible():
        return False
    if q.locator("#q-input").is_visible():
        return True
    choices = q.locator(".choices button:not(.idk)")
    return choices.count() > 0 and choices.first.is_visible()


def _text_answer(title):
    t = title.lower()
    if any(k in t for k in ("month", "term", "long", "duration")):
        return "24"
    if any(k in t for k in ("rate", "apr")):
        return "10"
    if any(k in t for k in ("payment", "afford")):
        return "200"
    if "fee" in t:
        return "0"
    return "500"


def _answer_question(page):
    q = page.locator("#question")
    title = _question_title(page)
    text = q.locator("#q-input")
    if text.is_visible():
        text.fill(_text_answer(title))
        q.locator("button[type='submit']").click()
    else:
        choices = q.locator(".choices button:not(.idk)")
        for preferred in ("Deferred", "Use savings"):
            match = choices.filter(has_text=preferred)
            if match.count():
                match.first.click()
                break
        else:
            choices.first.click()
    page.wait_for_function(QUESTION_ADVANCED_JS, arg=title)
    return title


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_samples_answer_all(server_url, make_page, viewport):
    for sample in SAMPLES:
        h = make_page(viewport[0], viewport[1])
        page = h.page
        page.goto(server_url)
        h.assert_clean()
        _load_sample(page, sample)
        h.assert_clean()
        for _ in range(30):
            if not _has_question(page):
                break
            _answer_question(page)
            h.assert_clean()
        assert not _has_question(page), f"unanswered questions remain for {sample}"
        expect(page.locator("#headline")).to_contain_text(NON_EMPTY_RE)
        h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_idk_every_question(server_url, make_page, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    h.assert_clean()
    _load_sample(page, "us-deferred")
    for _ in range(30):
        if not _has_question(page):
            break
        idk = page.locator("#question button.idk").first
        expect(idk).to_be_visible()
        title = _question_title(page)
        idk.click()
        page.wait_for_function(QUESTION_ADVANCED_JS, arg=title)
        h.assert_clean()
    expect(page.locator("#headline")).to_contain_text(DONE_RE)
    assert not _has_question(page)
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_undo_answer(server_url, make_page, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    h.assert_clean()
    _load_sample(page, "us-deferred")
    assert _has_question(page), "expected at least one question after confirm"
    title = _answer_question(page)
    undo = page.locator("#answered button", has_text="Undo").first
    expect(undo).to_be_visible()
    h.assert_clean()
    undo.click()
    q = page.locator("#question")
    expect(q).to_be_visible()
    expect(q.locator("#q-title")).to_contain_text(title)
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_edit_after_confirm_stale(server_url, make_page, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    h.assert_clean()
    _load_sample(page, "us-deferred")
    h.assert_clean()
    page.locator("#f-price").fill("4500")
    expect(page.locator("#stale")).to_be_visible()
    expect(page.locator("#fresh")).to_be_hidden()
    h.assert_clean()
    page.locator("#confirm").click()
    expect(page.locator("#fresh")).to_be_visible()
    expect(page.locator("#stale")).to_be_hidden()
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_invalid_inputs(server_url, make_page, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    h.assert_clean()
    _load_sample(page, "us-deferred")
    confirm = page.locator("#confirm")
    price = page.locator("#f-price")
    months = page.locator("#f-months")

    def expect_error():
        expect(page.locator(".field-error").first).to_be_visible()
        h.assert_clean()

    for value in ("", "0", "-10", "abc"):
        price.fill(value)
        if confirm.is_enabled():
            confirm.click()
        expect_error()

    price.fill("1,200")
    confirm.click()
    expect(page.locator(".field-error").first).to_be_hidden()
    expect(page.locator("#fresh")).to_be_visible()
    h.assert_clean()

    price.fill("5%")
    if confirm.is_enabled():
        confirm.click()
    expect_error()

    price.fill("5000")
    months.fill("1,200")
    confirm.click()
    expect_error()

    months.fill("24")
    price.fill("999999999999999999999")
    confirm.click()
    expect_error()

    price.fill("5000")
    months.fill("999")
    confirm.click()
    expect_error()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_assumptions_edit_invalid_reset(server_url, make_page, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    h.assert_clean()
    _load_sample(page, "us-deferred")
    h.assert_clean()
    details = page.locator("#assumptions")
    if details.get_attribute("open") is None:
        page.locator("summary#assume-title").click()
    term = next(
        t
        for t in ("price", "months", "fee", "bank_rate", "apr", "monthly_payment", "cash_discount")
        if page.locator(f"#a-{t}-low").count()
    )
    low = page.locator(f"#a-{term}-low")
    high = page.locator(f"#a-{term}-high")
    expect(low).to_be_visible()
    expect(high).to_be_visible()
    low_value = low.input_value()
    high_value = high.input_value()

    low.fill("999999")
    high.fill("1")
    page.locator("#assume-apply").click()
    expect(page.locator(".field-error").first).to_be_visible()
    h.assert_clean()

    low.fill(low_value)
    high.fill(high_value)
    page.locator("#assume-apply").click()
    expect(page.locator(".field-error").first).to_be_hidden()
    h.assert_clean()

    page.locator("#assume-reset").click()
    expect(low).to_have_value(low_value)
    expect(high).to_have_value(high_value)
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_number_dialog_escape_focus(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)

    page.locator('#confirm').click()
    expect(page.locator('#output')).to_be_visible()

    btn = page.locator('#fresh button.num').first
    btn.click()
    detail = page.locator('dialog#detail')
    expect(detail).to_be_visible()
    expect(page.locator('#detail-title')).to_contain_text(re.compile(r'\S'))

    page.keyboard.press('Escape')
    expect(detail).not_to_be_visible()
    expect(btn).to_be_focused()

    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_double_click_confirm_and_answer(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)

    page.locator('#confirm').dblclick()
    expect(page.locator('#output')).to_be_visible()
    expect(page.locator('#error')).to_be_hidden()

    expect(page.locator('#question')).to_be_visible()
    q_input = page.locator('#q-input')
    if q_input.count() and q_input.is_visible():
        q_input.fill('12')
    else:
        page.locator('#question label, #question button:not([type="submit"])').first.click()

    page.locator('#question button[type="submit"]').dblclick()
    expect(page.locator('#output')).to_be_visible()

    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_paste_text_without_key(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    page.locator('.own-link').click()
    page.locator('#own-text').fill('Buy for $1200 at 0% for 12 months')
    page.locator('#own-form button[type="submit"]').click()
    status = page.locator('#quick-notice')
    expect(status).to_be_visible()
    expect(status).to_contain_text(re.compile(r'simple pattern reader', re.IGNORECASE))
    expect(status).to_contain_text(re.compile(r'no model key', re.IGNORECASE))
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_upload_wrong_type_and_oversize(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)

    page.locator('.own-link').click()
    own_file = page.locator('#own-file')
    submit = page.locator('#own-form button[type="submit"]')
    status = page.locator('#own-status')

    own_file.set_input_files(
        {'name': 'sample.txt', 'mimeType': 'text/plain', 'buffer': b'hello'}
    )
    submit.click()
    expect(status).to_contain_text(re.compile(r'PNG|JPEG|WebP', re.IGNORECASE))

    own_file.set_input_files(
        {
            'name': 'big.png',
            'mimeType': 'image/png',
            'buffer': b'\x89PNG\r\n\x1a\n' + b'0' * (5 * 1024 * 1024 + 1024),
        }
    )
    submit.click()
    expect(status).to_contain_text(re.compile(r'5\s*MB', re.IGNORECASE))

    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_precheck_sample_and_text_no_key(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(f'{server_url}/precheck')
    page.locator('#pre-sample').select_option('us-deferred')
    page.locator('#pre-form button[type="submit"]').click()
    expect(page.locator('article#report')).to_be_visible()
    page.locator('#pre-text').fill('0% APR for 12 months')
    page.locator('#pre-form button[type="submit"]').click()
    expect(page.locator('article#report')).to_be_visible()
    expect(page.locator('#status')).to_contain_text(re.compile(r'simple pattern reader', re.IGNORECASE))
    h.assert_clean()


@pytest.mark.parametrize('viewport', [(375, 740), (1280, 900)])
def test_keyboard_only_verdict(make_page, server_url, viewport):
    h = make_page(viewport[0], viewport[1])
    page = h.page
    page.goto(server_url)
    # the confirm button is skipped by Tab until the first offer has loaded
    expect(page.locator('#confirm')).to_be_enabled()

    reached = False
    for _ in range(40):
        page.keyboard.press('Tab')
        if page.evaluate("document.activeElement && document.activeElement.id === 'confirm'"):
            reached = True
            break
    assert reached, '#confirm was not reachable via keyboard within 40 Tab presses'

    page.keyboard.press('Enter')
    expect(page.locator('#output')).to_be_visible()

    headline = page.locator('#headline')
    expect(headline).to_be_visible()
    expect(headline).to_contain_text(re.compile(r'\d|%|verdict', re.IGNORECASE))

    h.assert_clean()


def test_printed_result_keeps_amounts(make_page, server_url):
    h = make_page()
    page = h.page
    page.goto(server_url)
    _load_sample(page, 'us-deferred')
    on_screen = page.locator('#headline').inner_text()
    assert '$' in on_screen
    page.emulate_media(media='print')
    assert page.locator('#headline').inner_text() == on_screen
    expect(page.locator('#bar-cost .num').first).to_be_visible()
    expect(page.locator('#own')).to_be_hidden()


def test_unused_blank_is_not_called_filled(make_page, server_url):
    h = make_page()
    page = h.page
    page.goto(server_url)
    _load_sample(page, 'in-nocost')
    for _ in range(30):
        if not _has_question(page):
            break
        _answer_question(page)
    assert page.locator('#f-monthly_payment').input_value() == ''
    expect(page.locator('#question')).to_contain_text('not used in this calculation: Monthly payment')
    expect(page.locator('#question')).not_to_contain_text('Every blank is filled')


def test_new_offer_clears_spoken_result(make_page, server_url):
    h = make_page()
    page = h.page
    page.goto(server_url)
    _load_sample(page, 'us-deferred')
    expect(page.locator('#live')).not_to_be_empty()
    page.locator("#samples button[data-id='in-nocost']").click()
    expect(page.locator('#waiting')).to_be_visible()
    expect(page.locator('#live')).to_be_empty()


def test_upload_without_key_says_what_to_do(make_page, server_url):
    h = make_page()
    page = h.page
    page.goto(server_url)
    page.locator('.own-link').click()
    page.locator('#own-file').set_input_files(
        {'name': 'ad.png', 'mimeType': 'image/png', 'buffer': b'\x89PNG\r\n\x1a\n' + b'0' * 64}
    )
    page.locator('#own-form button[type="submit"]').click()
    expect(page.locator('#own-status')).to_contain_text('Paste the offer text instead')
    h.assert_clean(allow_statuses=(503,))


def test_numbers_are_at_least_24px_to_tap(make_page, server_url):
    h = make_page(390, 844)
    page = h.page
    page.goto(server_url)
    _load_sample(page, 'us-deferred')
    for box in page.locator('#fresh button.num').evaluate_all(
            'els => els.map(e => e.getBoundingClientRect()).map(r => [r.width, r.height])'):
        assert min(box) >= 24
