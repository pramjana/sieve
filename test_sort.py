"""Tests for the row-card sort (sidebar Sort section), the Detail pane's A-Z
field order, and the Detail/Filter columns section counts that used to go
stale after All/Clear + Apply.

VIEWS_FILE is patched into a temp dir for the whole class — tests never
touch the real saved_views.json.
"""

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd
from starlette.testclient import TestClient

import app


class SortTests(unittest.TestCase):
    def setUp(self):
        tmpdir = tempfile.mkdtemp(prefix="xv-sort-")
        self.addCleanup(shutil.rmtree, tmpdir, True)
        patcher = mock.patch.object(
            app, "VIEWS_FILE", Path(tmpdir) / "views.json")
        patcher.start()
        self.addCleanup(patcher.stop)

        # "Note" sorts with ties and blanks, so the stable-order and
        # blanks-last rules are both visible.
        frame = pd.DataFrame({
            "Name": ["Alpha", "Beta", "Gamma", "Delta"],
            "Note": ["red apple", "blue", "blue", None],
            "Category": ["fruit", "color", "weather", "sky"],
        }).reset_index(drop=True)
        app.S.update(
            df=frame, all_dfs={"Sheet1": frame}, sheets=["Sheet1"],
            sheet="Sheet1", filename="demo.csv", cols=list(frame.columns),
            tc="Name", sc="Note", dc=list(frame.columns), fc=list(frame.columns),
            flt={}, ft={}, search="", sel=None, error=None, view_restored=False,
            sort="", sort_dir="asc", dc_az=False, dates=[],
        )
        self.client = TestClient(app.app)
        self.htmx = {"HX-Request": "true"}

    def titles(self):
        """Row-card titles in the order the middle pane renders them."""
        html = self.client.get("/", headers=self.htmx).text
        return re.findall(r'class="rtitle"[^>]*>([^<]*)<', html)

    def labels(self):
        """Detail-pane field labels in the order the pane renders them."""
        self.client.get("/row/0", headers=self.htmx)
        html = self.client.get("/", headers=self.htmx).text
        return re.findall(r'class="lbl"[^>]*>([^<]*)<', html)

    # ── stale section counts ───────────────────────────────────────────
    def test_detail_cols_apply_refreshes_section_count(self):
        app.S["dc"] = ["Name"]
        response = self.client.post(
            "/cfg/detail-cols",
            data={"dc_present": "1", "dc": ["Name", "Note", "Category"]},
            headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="detail-pick"', response.text)
        self.assertIn("hx-swap-oob", response.text)
        self.assertIn("3 of 3", response.text)
        self.assertNotIn("1 of 3", response.text)

    def test_detail_cols_clear_apply_shows_zero(self):
        app.S["dc"] = ["Name", "Note"]
        response = self.client.post("/cfg/detail-cols",
                                    data={"dc_present": "1"}, headers=self.htmx)
        self.assertIn("0 of 3", response.text)
        self.assertEqual(app.S["dc"], [])

    def test_filter_cols_apply_refreshes_section_count(self):
        app.S["fc"] = ["Name"]
        response = self.client.post(
            "/cfg/filter-cols",
            data={"fc_present": "1", "fc": ["Category"]},
            headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="col-filters"', response.text)
        self.assertIn('id="filter-pick"', response.text)
        self.assertIn("1 of 3", response.text)
        self.assertEqual(app.S["fc"], ["Category"])

    # ── row-card sort ──────────────────────────────────────────────────
    def test_no_sort_keeps_sheet_order(self):
        self.assertEqual(self.titles(), ["Alpha", "Beta", "Gamma", "Delta"])

    def test_sort_ascending_then_descending(self):
        r = self.client.post("/cfg", data={"sort": "Note", "sort_dir": "asc"},
                             headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        # Ties (two "blue") keep sheet order: kind="stable".
        self.assertEqual(self.titles(), ["Beta", "Gamma", "Alpha", "Delta"])
        self.client.post("/cfg", data={"sort_dir": "desc"}, headers=self.htmx)
        # Blanks stay last under Z → A, and ties keep sheet order in both
        # directions (stable sort), so the "blue" pair does not flip.
        self.assertEqual(self.titles(), ["Alpha", "Beta", "Gamma", "Delta"])

    def test_sort_column_must_exist(self):
        self.client.post("/cfg", data={"sort": "Nope"}, headers=self.htmx)
        self.assertEqual(app.S["sort"], "")
        self.client.post("/cfg", data={"sort": "Category"}, headers=self.htmx)
        self.assertEqual(app.S["sort"], "Category")
        self.client.post("/cfg", data={"sort": ""}, headers=self.htmx)
        self.assertEqual(app.S["sort"], "")

    def test_sort_bad_direction_ignored(self):
        self.client.post("/cfg", data={"sort": "Note", "sort_dir": "bogus"},
                         headers=self.htmx)
        self.assertEqual(app.S["sort_dir"], "asc")

    def test_sort_applies_to_export_row_count(self):
        """A sorted view must not change which rows match — only their order."""
        before = self.client.get("/", headers=self.htmx).text
        self.assertIn("4 of 4 rows", before)
        self.client.post("/cfg", data={"sort": "Category", "sort_dir": "desc"},
                         headers=self.htmx)
        self.assertIn("4 of 4 rows", self.client.get("/", headers=self.htmx).text)

    def test_sort_resets_on_sheet_switch(self):
        app.S.update(all_dfs={"Sheet1": app.S["df"], "Sheet2": app.S["df"]},
                     sheets=["Sheet1", "Sheet2"])
        app.S["cols"] = app.S["cols"] + []
        self.client.post("/cfg", data={"sort": "Note"}, headers=self.htmx)
        self.assertEqual(app.S["sort"], "Note")
        self.client.post("/sheet", data={"s": "Sheet2"}, headers=self.htmx)
        self.assertEqual(app.S["sort"], "")
        self.assertEqual(app.S["dc_az"], False)

    # ── Detail pane A-Z ────────────────────────────────────────────────
    def test_detail_fields_az_is_view_only(self):
        app.S["dc"] = ["Category", "Name", "Note"]
        response = self.client.post("/cfg/detail-az", headers=self.htmx)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(app.S["dc_az"])
        self.assertEqual(self.labels(), ["Category", "Name", "Note"])
        # Second press restores column order; S["dc"] never moved.
        self.client.post("/cfg/detail-az", headers=self.htmx)
        self.assertFalse(app.S["dc_az"])
        self.assertEqual(self.labels(), ["Category", "Name", "Note"])
        self.assertEqual(app.S["dc"], ["Category", "Name", "Note"])

    def test_detail_fields_az_is_case_insensitive(self):
        frame = pd.DataFrame({"beta": [1], "Alpha": [2], "gamma": [3]})
        app.S.update(df=frame, all_dfs={"Sheet1": frame}, cols=list(frame.columns),
                     dc=list(frame.columns), tc="beta", sc="", sel=None)
        app.S["dc_az"] = True
        self.assertEqual(self.labels(), ["Alpha", "beta", "gamma"])

    def test_az_toggle_rendered_in_detail_picker_only(self):
        html = self.client.get("/", headers=self.htmx).text
        self.assertIn("Fields A-Z", html)
        self.assertEqual(html.count("Fields A-Z"), 1)

    # ── saved views ────────────────────────────────────────────────────
    def test_saved_view_round_trips_sort_and_az(self):
        app.S.update(sort="Note", sort_dir="desc", dc_az=True)
        self.client.post("/view/save", headers=self.htmx)
        entry = json.loads(app.VIEWS_FILE.read_text(encoding="utf-8"))["demo.csv"]["Sheet1"]
        self.assertEqual(entry["sort"], "Note")
        self.assertEqual(entry["sort_dir"], "desc")
        self.assertTrue(entry["dc_az"])

        app.S.update(sort="", sort_dir="asc", dc_az=False)
        app.apply_view(entry)
        self.assertEqual(app.S["sort"], "Note")
        self.assertEqual(app.S["sort_dir"], "desc")
        self.assertTrue(app.S["dc_az"])

    def test_saved_view_without_sort_keys_falls_back(self):
        app.apply_view({"tc": "Name", "sc": "", "dc": ["Name"], "fc": ["Category"],
                        "flt": {}, "ft": {}, "search": ""})
        self.assertEqual(app.S["sort"], "")
        self.assertEqual(app.S["sort_dir"], "asc")
        self.assertFalse(app.S["dc_az"])

    def test_saved_view_sort_for_missing_column_is_dropped(self):
        app.apply_view({"tc": "Name", "sc": "", "dc": ["Name"], "fc": ["Category"],
                        "flt": {}, "ft": {}, "search": "",
                        "sort": "Gone", "sort_dir": "desc", "dc_az": True})
        self.assertEqual(app.S["sort"], "")
        self.assertEqual(app.S["sort_dir"], "desc")


if __name__ == "__main__":
    unittest.main()
