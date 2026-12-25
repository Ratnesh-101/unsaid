import pytest

AD = "Washer at $749. Pay over 12 months.\nNo interest if paid in full. APR 28.99%."


@pytest.mark.parametrize("width,height", [(390, 844), (1366, 768)])
def test_own_offer_opens_where_the_ad_sits_and_comes_back_marked(browser, server_url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    try:
        page.goto(server_url + "/")
        page.wait_for_function("() => !document.querySelector('#confirm').disabled")
        assert page.locator("#own").is_hidden()
        page.locator(".own-link").click()
        box = page.locator("#own-text").bounding_box()
        assert box and box["y"] < height * 0.75 and page.locator("#ad-copy").is_hidden()
        assert page.evaluate("document.activeElement.id") == "own-text"
        page.locator("#own-text").fill(AD)
        page.locator("#own-form button[type=submit]").click()
        page.wait_for_selector("#ad-copy[data-ad=own] mark")
        labels = page.eval_on_selector_all("#ad-copy mark", "m => m.map(x => x.dataset.label)")
        assert "price" in labels and "months" in labels
        assert page.locator("#own").is_hidden() and page.locator("#confirm").is_visible()
        page.locator(".own-link").click()
        page.locator("#own-close").click()
        assert page.locator("#own").is_hidden() and page.locator("#ad-copy").is_visible()
    finally:
        page.close()
