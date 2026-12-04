"""Drive the real Reconciliation Workbench UI (Edge, headless) and capture screenshots
for the client presentation. Requires the web app running on http://localhost:8000."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TD = ROOT / "test_data"
OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://localhost:8000/"


def pick(row, name, value):
    sel = row.locator(f'[data-name="{name}"]').first
    if sel.evaluate("e => e.tagName") == "SELECT":
        sel.select_option(value)
    else:
        sel.fill(value)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1500, "height": 900})
    page.goto(URL)
    page.evaluate("localStorage.clear(); sessionStorage.clear()")
    # start from a clean slate (layouts are held in server memory)
    page.request.delete(URL + "api/layouts/input")
    page.request.delete(URL + "api/layouts/output")
    page.reload()
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "ui_01_home.png"))

    # sources + layouts
    page.set_input_files("#source1", str(TD / "fuzzy_source1.csv"))
    page.set_input_files("#source2", str(TD / "fuzzy_source2.csv"))
    page.set_input_files("#source3", str(TD / "fuzzy_source3.csv"))
    page.set_input_files("#layoutFile", str(TD / "Fuzzy Match Input File Layout.txt"))
    page.wait_for_timeout(800)
    page.set_input_files("#outputLayoutFile", str(TD / "Fuzzy Match Output File Layout.txt"))
    page.wait_for_timeout(800)
    page.screenshot(path=str(OUT / "ui_02_sources_layouts.png"), full_page=True)

    # matching configuration
    page.click('button[data-tab="config"]')
    page.fill("#clientName", "ACME Expense Reconciliation")
    page.select_option("#strategyMode", "fuzzy")
    key = page.locator("#keyContainer .key-row").first
    pick(key, "field_group", "employee_email")
    pick(key, "source1_field", "employee_email")
    pick(key, "source2_field", "staff_email")
    pick(key, "source3_field", "user_email")
    pick(key, "key_type", "primary")
    pick(key, "match_type", "fuzzy")

    comps = [
        ("amount", "amount", "claim_amount", "approved_amount", "numeric"),
        ("expense_date", "expense_date", "claim_date", "voucher_date", "date"),
        ("category", "category", "expense_type", "cost_type", "fuzzy"),
        ("department", "department", "dept", "business_unit", "exact"),
    ]
    first = page.locator("#comparisonContainer .comparison-row").first
    for i, (g, s1, s2, s3, mt) in enumerate(comps):
        if i > 0:
            page.click("#addComparisonButton")
        row = page.locator("#comparisonContainer .comparison-row").nth(i)
        pick(row, "field_group", g)
        pick(row, "source1_field", s1)
        pick(row, "source2_field", s2)
        pick(row, "source3_field", s3)
        pick(row, "match_type", mt)
    page.click("#saveConfigButton")
    page.wait_for_timeout(800)
    page.screenshot(path=str(OUT / "ui_03_config.png"), full_page=True)

    # run
    page.click('button[data-tab="process"]')
    page.click("#runButton")
    page.wait_for_selector("#jobStatus.success, #jobStatus.error", timeout=60000)
    status = page.inner_text("#jobStatus")
    print("STATUS:", status)
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "ui_04_result.png"), full_page=True)

    # download workbook
    with page.expect_download() as dl:
        page.click("#downloadLink")
    dl.value.save_as(str(OUT / "fuzzy_ui_output.xlsx"))
    Path(OUT / "ui_status.json").write_text(json.dumps({"status": status}))
    browser.close()
print("done")
