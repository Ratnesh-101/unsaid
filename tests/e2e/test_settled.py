def _settle(page, server_url):
    page.goto(server_url + "/")
    page.locator("#confirm").click()
    page.locator("#q-input").fill("3000")
    page.keyboard.press("Enter")
    page.locator("#question .choices button", has_text="Use savings").click()
    page.wait_for_selector("#decided:not([hidden])")


def test_settled_verdict_is_the_main_thing_and_can_start_again(browser, server_url):
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    try:
        _settle(page, server_url)
        decided = page.inner_text("#decided")
        assert "3,301" in decided and "your savings would earn over 6 months" in decided
        assert "Your answer settled it" in decided
        assert page.evaluate("document.activeElement.id") == "d-title"
        title, question = page.locator("#d-title").bounding_box(), page.locator("#question").bounding_box()
        assert title["y"] < question["y"] and question["y"] > 0
        assert "minor" in page.get_attribute("#question", "class")
        page.locator("#decided button", has_text="Start again").click()
        assert page.get_attribute("body", "data-phase") == "offer"
        assert page.evaluate("document.activeElement.id") == "confirm"
    finally:
        page.close()


def test_a_fully_stated_offer_is_settled_without_a_question(browser, server_url):
    page = browser.new_page()
    try:
        page.goto(server_url + "/")
        page.locator("#samples button", has_text="Desk").click()
        page.locator("#confirm").click()
        page.wait_for_selector("#decided:not([hidden])")
        assert "no charges" in page.inner_text("#decided")
        assert page.locator("#question").is_hidden()
    finally:
        page.close()
