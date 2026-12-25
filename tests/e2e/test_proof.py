import pytest


@pytest.mark.parametrize("sample,gaps", [("in-nocost", 3), ("us-deferred", 4), ("disclosed-cheap", 0)])
def test_report_is_a_proof_and_prints_on_one_page(browser, server_url, sample, gaps):
    page = browser.new_page()
    try:
        page.goto(server_url + "/precheck")
        page.wait_for_selector(f"#pre-sample option[value={sample}]", state="attached")
        page.select_option("#pre-sample", value=sample)
        page.locator("#pre-form button[type=submit]").click()
        page.wait_for_selector("#report", state="visible")
        assert page.locator(".void").count() == gaps and page.locator(".proof-notes .term").count() == gaps
        pdf = page.pdf(format="A4", prefer_css_page_size=True)
        assert pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page\r") == 1
    finally:
        page.close()
