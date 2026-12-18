"""Optional browser integration check. Uses the synthetic sample only."""
import json
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import sync_playwright,expect

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from rebatecheck.web import make_server


def check(browser,width):
    with make_server() as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        tab=browser.new_page(viewport={"width":width,"height":900})
        try:
            tab.goto("http://"+server.host+"/?key="+server.token)
            tab.get_by_role("button",name="Run demo").click()
            expect(tab.get_by_text("3 items need review")).to_be_visible()
            tab.get_by_text("View 2 source records").first.click()
            expect(tab.get_by_text("claims.csv record 2",exact=True)).to_be_visible()
            with tab.expect_download() as event:
                tab.get_by_text("Review CSV",exact=True).click()
            assert b"issued_below_request" in event.value.path().read_bytes()
            tab.get_by_text("Discard batch",exact=True).click()
            for key in ("claims","responses","postings"):
                tab.locator(f'input[name="{key}"]').set_input_files(root/"rebatecheck/sample"/(key+".csv"))
            if width == 1280:
                tab.get_by_text("Optional mapping, approved notes and control totals").click()
                tab.locator('input[name="controls"]').set_input_files(root/"examples/controls.json")
            tab.get_by_role("button",name="Check columns").click()
            expect(tab.get_by_role("heading",name="Confirm columns")).to_be_visible()
            tab.get_by_role("button",name="Compare records").click()
            expect(tab.get_by_text("Short credit",exact=True)).to_be_visible()
            if width == 1280:
                expect(tab.get_by_text("Control totals matched", exact=False)).to_be_visible()
            fits = "document.documentElement.scrollWidth <= window.innerWidth"
            assert tab.evaluate(fits)
            tab.get_by_text("Discard batch",exact=True).click()
            tab.get_by_role("button",name="Run one-cent demo").click()
            expect(tab.get_by_role("heading", name="2 items need review")).to_be_visible()
            expect(tab.get_by_text("Posting modified", exact=True)).to_have_count(2)
            with tab.expect_download() as result:
                tab.get_by_text("JSON",exact=True).click()
            data = json.loads(result.value.path().read_bytes())
            assert data["reference"]["changes"] == 2
            assert [r["left_minus_right_usd"] for r in data["exceptions"]] == ["0.01", "-0.01"]
            assert tab.evaluate(fits)
            tab.get_by_text("Discard batch",exact=True).click()
            tab.get_by_text("Compare with an earlier export",exact=True).click()
            for key in ("claims", "responses", "postings"):
                file = root/"rebatecheck/sample"/(key+".csv")
                tab.locator(f'input[name="{key}"]').set_input_files(file)
                tab.locator(f'input[name="ref_{key}"]').set_input_files(file)
            tab.get_by_role("button",name="Check columns").click()
            expect(tab.get_by_text("Earlier export · Posted credits")).to_be_visible()
            assert tab.evaluate(fits)
            tab.get_by_role("button",name="Compare records").click()
            expect(tab.get_by_text("0 record changes",exact=False)).to_be_visible()
            expect(tab.get_by_text("3 items need review")).to_be_visible()
            assert tab.evaluate(fits)
            tab.get_by_text("Discard batch",exact=True).click()
            tab.locator('select[name="accounting"]').select_option("yes")
            for name in ("claims.xlsx", "responses.tsv", "postings.xlsx"):
                tab.locator(f'input[name="{Path(name).stem}"]').set_input_files(root/"examples/accounting"/name)
            tab.get_by_role("button",name="Check columns").click()
            expect(tab.locator('select[name="claims.claim"]')).to_have_value("Claim No")
            tab.locator('input[name="confirm"]').check()
            tab.locator('select[name="order"]').select_option("largest")
            assert tab.evaluate(fits)
            tab.get_by_role("button",name="Compare records").click()
            expect(tab.locator("article h3").first).to_have_text("On hold")
            with tab.expect_download() as review:
                tab.get_by_text("JSON",exact=True).click()
            imported = json.loads(review.value.path().read_bytes())
            assert imported["exceptions"][0]["source_records"][0] == "claims.xlsx row 4"
            assert len(imported["exceptions"]) == 3
            assert tab.evaluate(fits)
            tab.get_by_text("Discard batch",exact=True).click()
            print(f"Chromium {width}px passed both demos, references, accounting imports and downloads")
        finally:
            tab.close()
            server.shutdown()


if __name__=="__main__":
    with sync_playwright() as api:
        with api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH')) as browser:
            for size in (390,1280):
                check(browser,size)
