import unittest

import pandas as pd
from fasthtml.common import to_xml
from starlette.testclient import TestClient

import app


class ViewerBehaviorTests(unittest.TestCase):
    def setUp(self):
        frame = pd.DataFrame({
            "Name": ["Alpha", "Beta", "Gamma"],
            "Note": ["red apple", "blue", "red sky"],
            "Category": ["fruit", "color", "weather"],
        }).reset_index(drop=True)
        app.S.update(
            df=frame, all_dfs={"Sheet1": frame}, sheets=["Sheet1"],
            sheet="Sheet1", filename="demo.csv", cols=list(frame.columns),
            tc="Name", sc="Note", dc=list(frame.columns), flt={}, ft={},
            search="", sel=None, error="",
        )
        self.client = TestClient(app.app)
        self.htmx = {"HX-Request": "true"}

    def test_global_search_matches_any_column(self):
        app.S["search"] = "red"
        self.assertEqual(list(app.filt().index), [0, 2])

    def test_filtered_cards_keep_original_row_identity(self):
        app.S["search"] = "red"
        cards = to_xml(app.row_list(app.filt()))
        self.assertIn('hx-get="/row/0"', cards)
        self.assertIn('hx-get="/row/2"', cards)
        response = self.client.get("/row/2", headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Gamma", response.text)

    def test_detail_columns_can_be_intentionally_empty(self):
        app.S["sel"] = 1
        response = self.client.post(
            "/cfg/detail-cols", data={"dc_present": "1"}, headers=self.htmx
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["dc"], [])
        self.assertIn("No detail columns selected", response.text)

    def test_detail_columns_show_only_selected_values(self):
        app.S["sel"] = 2
        response = self.client.post(
            "/cfg/detail-cols",
            data={"dc_present": "1", "dc": "Note"},
            headers=self.htmx,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["dc"], ["Note"])
        self.assertIn('data-copy-value="red sky"', response.text)
        self.assertNotIn('data-copy-value="Gamma"', response.text)

    def test_partial_filter_submission_preserves_other_filters(self):
        app.S["flt"] = {"Category": {"fruit"}}
        app.S["ft"] = {"Note": "apple"}
        response = self.client.post(
            "/apply", data={"search": "Alpha"}, headers=self.htmx
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["flt"], {"Category": {"fruit"}})
        self.assertEqual(app.S["ft"], {"Note": "apple"})
        self.assertIn('hx-swap-oob="true"', response.text)

    def test_subtitle_column_can_be_cleared(self):
        response = self.client.post("/cfg", data={"sc": ""}, headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["sc"], "")
        self.assertIn('id="main-wrap"', response.text)


class MultiLineColumnFilterTests(unittest.TestCase):
    """Filters on columns whose NAME or VALUES contain a newline.

    Browsers rewrite LF to CRLF in submitted field names AND values, so the
    old `f_{col}` / `ft_{col}` field names never matched the key /apply looked
    for, and the filter was accepted then silently dropped. Field names now
    carry the column index instead.
    """

    def setUp(self):
        frame = pd.DataFrame({
            "SCF Domain": ["Govern", "Identify", "Govern"],
            # the real header from secure-controls-framework-scf-2026-3.xlsx
            "NIST CSF\nFunction Grouping": ["Detect", "Govern", "Govern"],
            "Multi\nLine\nValue": ["a\nb", "plain", "a\nb"],
            "Sparse": ["x", None, "x"],
        }).reset_index(drop=True)
        app.S.update(
            df=frame, all_dfs={"Sheet1": frame}, sheets=["Sheet1"],
            sheet="Sheet1", filename="scf.xlsx", cols=list(frame.columns),
            tc="SCF Domain", sc="NIST CSF\nFunction Grouping",
            dc=list(frame.columns), fc=list(frame.columns),
            flt={}, ft={}, search="", sel=None, error="",
        )
        self.client = TestClient(app.app)
        self.htmx = {"HX-Request": "true"}

    def mangled(self, body):
        """Re-submit a form body the way a browser sends it: newlines in both
        names and values become CRLF."""
        return {
            k.replace("\n", "\r\n"): [v.replace("\n", "\r\n") for v in vs]
            if isinstance(vs, list) else str(vs).replace("\n", "\r\n")
            for k, vs in body.items()
        }

    def test_chip_filter_on_multi_line_column_name(self):
        idx = app.S["cols"].index("NIST CSF\nFunction Grouping")
        response = self.client.post("/apply", data={
            f"cf_{idx}": "Govern", f"cf_{idx}_present": "1",
        }, headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["flt"], {"NIST CSF\nFunction Grouping": {"Govern"}})
        self.assertEqual(len(app.filt()), 2)

    def test_chip_value_with_newline_survives_browser_mangling(self):
        idx = app.S["cols"].index("Multi\nLine\nValue")
        response = self.client.post(
            "/apply", data=self.mangled({
                f"cf_{idx}": "a\nb", f"cf_{idx}_present": "1"}),
            headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["flt"], {"Multi\nLine\nValue": {"a\nb"}})
        self.assertEqual(list(app.filt().index), [0, 2])

    def test_text_filter_on_multi_line_column_name(self):
        idx = app.S["cols"].index("NIST CSF\nFunction Grouping")
        response = self.client.post("/apply", data={f"ft_{idx}": "gov"},
                                    headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["ft"], {"NIST CSF\nFunction Grouping": "gov"})
        self.assertEqual(len(app.filt()), 2)

    def test_blank_chip_filters_empty_cells(self):
        idx = app.S["cols"].index("Sparse")
        body = to_xml(app.filter_group_body(idx, "Sparse"))
        self.assertIn('value="%s"' % app.BLANK, body)
        self.assertIn("(blank)", body)
        response = self.client.post("/apply", data={
            f"cf_{idx}": app.BLANK, f"cf_{idx}_present": "1"}, headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(app.filt().index), [1])

    def test_unknown_index_ignored(self):
        response = self.client.post("/apply", data={
            "cf_99": "x", "cf_99_present": "1", "ft_99": "y"}, headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(app.S["flt"], {})
        self.assertEqual(app.S["ft"], {})


if __name__ == "__main__":
    unittest.main()
