import pytest


def _result(browser, server_url, width, height, sample="Phone"):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(server_url + "/")
    page.locator("#samples button", has_text=sample).click()
    page.locator("#confirm").click()
    page.wait_for_selector("#q-slider")
    return page


@pytest.mark.parametrize("width,height", [(390, 844), (1366, 768)])
def test_slider_previews_without_answering(browser, server_url, width, height):
    page = _result(browser, server_url, width, height)
    try:
        total = page.locator("#bar-cost").inner_text()
        assert page.locator("#q-input").input_value() == ""
        assert page.get_attribute("#q-slider", "aria-valuetext") == "not set"
        page.locator("#q-slider").focus()
        page.keyboard.press("End")
        page.wait_for_selector("#ticket[data-preview]")
        assert page.locator("#q-input").input_value() == "6000"
        assert page.locator("#bar-cost").inner_text() != total
        assert "Press Answer to keep it" in page.inner_text(".versus-note")
        assert page.locator("#answered li").count() == 0
        assert page.locator("#ticket[data-preview] button.num").count() == 0
        page.locator("#q-input").fill("")
        page.wait_for_selector("#ticket:not([data-preview])")
        assert page.locator("#bar-cost").inner_text() == total
    finally:
        page.close()


def test_answer_keeps_what_was_previewed(browser, server_url):
    page = _result(browser, server_url, 390, 844)
    try:
        page.locator("#q-slider").focus()
        page.keyboard.press("Home")
        page.keyboard.press("ArrowRight")
        page.wait_for_selector("#ticket[data-preview]")
        shown = page.locator("#bar-cost").inner_text()
        page.locator("#question button", has_text="Answer").click()
        page.wait_for_selector("#answered li")
        assert page.locator("#ticket[data-preview]").count() == 0
        assert page.locator("#bar-cost").inner_text() == shown
    finally:
        page.close()
