import pytest

# nothing may scroll sideways or spill out of the tag, at any of the sizes we claim
FITS = """() => {
  const tag = document.querySelector('#ticket').getBoundingClientRect();
  const spills = [...document.querySelectorAll('#ticket .versus-v, #ticket .verdict strong, #ticket .line-amount')]
    .filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > tag.right + 1);
  return { sideways: document.documentElement.scrollWidth - innerWidth, spills: spills.map(e => e.className) };
}"""


@pytest.mark.parametrize("width,height", [(360, 800), (390, 844), (768, 1024), (900, 700), (980, 700), (1280, 720), (1440, 900)])
@pytest.mark.parametrize("name", ["Phone", "Sofa", "Desk"])
def test_nothing_spills_at_this_size(browser, server_url, name, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    try:
        page.goto(server_url + "/")
        page.wait_for_function("() => !document.querySelector('#confirm').disabled")
        if name != "Phone":
            page.locator("#samples button", has_text=name).click()
            page.wait_for_function("n => document.querySelector('#samples button[aria-pressed=\"true\"]').textContent.includes(n)", arg=name)
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        page.locator("#confirm").click()
        page.locator("#split").get_by_text("not a probability").wait_for()
        fits = page.evaluate(FITS)
        assert fits["sideways"] <= 0 and not fits["spills"], fits
    finally:
        page.close()
