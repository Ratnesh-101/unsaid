import pytest

# the changed total, and the controls of whatever comes next, must be on screen without scrolling
SEEN = """() => {
  const inside = e => { if (!e || !e.getClientRects().length) return true;
    const b = e.getBoundingClientRect(); return b.top >= -1 && b.bottom <= innerHeight + 1; };
  const decided = document.querySelector('#decided:not([hidden])');
  const out = {total: inside(document.querySelector('#bar-cost'))};
  if (decided && document.activeElement && document.activeElement.id === 'd-title') out.decided = inside(decided);
  else {
    out.title = inside(document.querySelector('#q-title'));
    out.controls = [...document.querySelectorAll('#question .field, #question .choices button, #question form button')].every(inside);
  }
  return out;
}"""


def _answer(page):
    if page.locator("#question").is_hidden():
        return False
    if page.locator("#q-input").count():
        title = page.inner_text("#q-title").lower()
        page.locator("#q-input").fill("100" if "each month" in title else "3000" if "rupees" in page.inner_text("#question") and "less" in title
                                      else "50" if "less" in title else "0")
        page.keyboard.press("Enter")
    elif page.locator("#question .choices button:not(.idk)").count():
        page.locator("#question .choices button:not(.idk)").first.click()
    else:
        return False
    page.wait_for_timeout(500)
    return True


@pytest.mark.parametrize("width,height", [(390, 844), (360, 800)])
@pytest.mark.parametrize("name", ["Phone", "Sofa"])
def test_after_each_answer_the_total_and_the_next_question_are_visible(browser, server_url, name, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    try:
        page.goto(server_url + "/")
        page.locator("#samples button", has_text=name).click()
        page.locator("#confirm").click()
        page.wait_for_selector("#q-input")
        answered = 0
        while answered < 8 and _answer(page):
            answered += 1
            seen = page.evaluate(SEEN)
            assert all(seen.values()), (answered, seen)
        assert answered
    finally:
        page.close()
