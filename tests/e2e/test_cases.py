import pytest


@pytest.mark.parametrize("width,height", [(390, 844), (1366, 768)])
def test_case_chart_matches_the_split_and_is_only_fetched_when_open(browser, server_url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    asked = []
    page.on("request", lambda r: r.url.endswith("/api/evaluate") and asked.append('"cases":true' in r.post_data))
    try:
        page.goto(server_url + "/")
        page.locator("#confirm").click()
        page.locator("#cases-title").wait_for()
        assert page.inner_text("#cases-title") == "See all 1,125 cases"
        assert asked == [False]
        page.locator("#cases-title").click()
        page.locator("#cases-summary", has_text="paying now is cheaper in 817 and the plan in 308").wait_for()
        assert asked == [False, True]
        assert "not a probability" in page.inner_text("#cases-note")
        assert "817" in page.inner_text("#cases-right") and "308" in page.inner_text("#cases-left")
        assert page.evaluate("document.querySelector('#field').width") > 0
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#q-input").fill("3000")
        page.keyboard.press("Enter")
        page.locator("#cases-summary", has_text="Of 225 cases").wait_for()
    finally:
        page.close()
