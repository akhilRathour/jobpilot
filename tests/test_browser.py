import pytest
from playwright.sync_api import sync_playwright

from pilot.browser import confirmed, fill


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        p = b.new_page()
        p.route("**/*", lambda r: r.abort())
        yield p
        b.close()


@pytest.mark.parametrize(
    "site,fields",
    [
        (
            "greenhouse",
            '<input name="first_name"><input name="last_name"><input name="email">',
        ),
        ("lever", '<input name="name"><input name="email">'),
        ("ashby", '<input name="_systemfield_name"><input name="_systemfield_email">'),
    ],
)
def test_native_forms(site, fields, page, candidate, tmp_path):
    (tmp_path / "resume.pdf").write_bytes(b"%PDF-test")
    (tmp_path / "letter.txt").write_text("Local test")
    page.set_content(
        '<form onsubmit="throw Error()">'
        + fields
        + """
      <label>Resume<input type=file accept=".pdf"></label>
      <label>Cover letter<input type=file></label>
      <label for="a">Location</label><select id="a"><option>Choose</option><option>India</option></select>
      <fieldset><legend>Available?</legend><label><input name="ok" type="radio">Yes</label><label><input name="ok" type="radio">No</label></fieldset>
      <button type=submit>Submit</button></form>"""
    )
    done, review = fill(
        page, site, candidate, {"Location": "India", "Available?": "No"}, tmp_path
    )
    assert not review and len(done) >= 6
    assert page.locator("input[type=file]").first.evaluate("e=>e.files.length") == 1
    assert (
        page.locator("select").input_value() == "India"
        and page.get_by_role("radio", name="No").is_checked()
    )
    assert candidate.email in page.locator("input").evaluate_all(
        "els=>els.map(e=>e.value)"
    )
    assert not confirmed(page)
    page.set_content("<form><label>Visa sponsorship?<input required></label></form>")
    assert fill(page, site, candidate, {}, tmp_path)[1]
    assert page.locator("input").input_value() == ""
    page.set_content("<div>Thank you for applying</div>")
    assert confirmed(page)


@pytest.mark.parametrize(
    "block",
    [
        "CAPTCHA",
        "Verification code",
        "I certify that",
        "Technical assessment",
        "I agree",
    ],
)
def test_block(page, candidate, tmp_path, block):
    page.set_content("<form>" + block + "<input name=email></form>")
    assert not fill(page, "lever", candidate, {}, tmp_path)[0]
    assert page.locator("input").input_value() == ""
