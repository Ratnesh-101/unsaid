import pytest

SAMPLES = ("Phone", "Sofa", "Desk")


def _arrive(browser, server_url, width, height, name):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(server_url + "/")
    page.locator("#samples button", has_text=name).click()
    page.wait_for_function("n => document.querySelector('#samples button[aria-pressed=\"true\"]').textContent.includes(n)"
                           " && !document.querySelector('#confirm').disabled", arg=name)
    return page


@pytest.mark.parametrize("width,height", [(1280, 720), (1366, 768), (1440, 900)])
@pytest.mark.parametrize("name", SAMPLES)
def test_laptop_arrival_shows_ad_tag_and_button(browser, server_url, width, height, name):
    page = _arrive(browser, server_url, width, height, name)
    try:
        for part in ("#ad-copy .poster-claim", "#claim-offer", "#slots", "#confirm"):
            box = page.locator(part).bounding_box()
            assert box and box["y"] >= 0 and box["y"] + box["height"] <= height, part
        small = page.evaluate("Math.min(...[...document.querySelectorAll('#slots label, .lede')]"
                              ".map(e => parseFloat(getComputedStyle(e).fontSize)))")
        assert small >= 15
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.close()


@pytest.mark.parametrize("width,height", [(390, 844), (360, 800)])
@pytest.mark.parametrize("name", SAMPLES)
def test_phone_arrival_button_does_not_cover_the_gap(browser, server_url, width, height, name):
    page = _arrive(browser, server_url, width, height, name)
    try:
        hole, button = page.locator("#hole").bounding_box(), page.locator("#confirm").bounding_box()
        assert hole["y"] + hole["height"] <= button["y"] - 4
    finally:
        page.close()
