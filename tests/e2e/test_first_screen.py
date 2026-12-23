import pytest


@pytest.mark.parametrize("width,height", [(360, 800), (390, 844)])
def test_verdict_split_and_question_fit_the_first_screen(browser, server_url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    try:
        page.goto(server_url + "/")
        page.locator("#confirm-top").click()
        page.locator("#split").get_by_text("not a probability").wait_for()
        for part in ("#headline", "#split", "#question"):
            box = page.locator(part).bounding_box()
            assert box and box["y"] >= -1 and box["y"] + box["height"] <= height, part
        page.locator("#q-input").fill("100")
        page.keyboard.press("Enter")
        page.locator("#split").get_by_text("Before this answer").wait_for()
    finally:
        page.close()
