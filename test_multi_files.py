"""Multi-file session tests: open several files at once, switch between
them through the inspector registry, close individual files, and enforce
the MAX_FILES cap. Each file keeps its own view state; export, saved
views, sheets, filters all follow the ACTIVE file only.
"""

import io
import unittest

import pandas as pd
from fasthtml.common import to_xml
from starlette.testclient import TestClient

import app


def csv_bytes(name):
    return f"Name,Note\n{name},note-{name}\n".encode()


class MultiFileTests(unittest.TestCase):
    def setUp(self):
        app.reset_state()
        self.client = TestClient(app.app)
        self.htmx = {"HX-Request": "true"}

    def upload(self, specs):
        """specs: list of (filename, bytes). One request, one batch."""
        files = [("file", (name, io.BytesIO(data), "text/csv"))
                 for name, data in specs]
        return self.client.post("/upload", files=files, headers=self.htmx)

    def ids(self):
        return list(app.FILES)

    # ── opening multiple files ─────────────────────────────────────────
    def test_batch_upload_opens_every_file(self):
        r = self.upload([("a.csv", csv_bytes("Alpha")), ("b.csv", csv_bytes("Gamma"))])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(app.open_files()), 2)
        self.assertEqual(app.S["filename"], "b.csv")  # newest is active

    def test_single_upload_adds_without_wiping_others(self):
        self.upload([("a.csv", csv_bytes("Alpha"))])
        self.upload([("b.csv", csv_bytes("Beta"))])
        self.assertEqual(len(app.open_files()), 2)
        self.assertEqual(app.S["filename"], "b.csv")

    def test_duplicate_filenames_are_separate_files(self):
        self.upload([("a.csv", csv_bytes("Alpha")), ("a.csv", csv_bytes("Beta"))])
        self.assertEqual(len(app.open_files()), 2)
        self.assertNotEqual(self.ids()[0], self.ids()[1])

    # ── switching ──────────────────────────────────────────────────────
    def test_switch_preserves_per_file_view_state(self):
        self.upload([("a.csv", csv_bytes("Alpha"))])
        a_id = self.ids()[0]
        app.S.update(search="note-Alpha", sel=0, tc="Note")
        self.upload([("b.csv", csv_bytes("Gamma"))])  # b gets fresh defaults
        r = self.client.post(f"/file/{a_id}", headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(app.S["filename"], "a.csv")
        self.assertEqual(app.S["search"], "note-Alpha")
        self.assertEqual(app.S["tc"], "Note")
        self.assertEqual(app.S["sel"], 0)
        # b's own state stays fresh (upload defaults), untouched by a's view
        b_id = self.ids()[1]
        self.assertEqual(app.FILES[b_id]["search"], "")
        self.assertIsNone(app.FILES[b_id]["sel"])

    def test_unknown_file_id_is_a_noop(self):
        self.upload([("a.csv", csv_bytes("Alpha"))])
        before = app.S["filename"]
        r = self.client.post("/file/nonexistent", headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(app.S["filename"], before)

    # ── closing individual files ───────────────────────────────────────
    def test_close_active_file_promotes_neighbour(self):
        self.upload([("a.csv", csv_bytes("Alpha")), ("b.csv", csv_bytes("Beta"))])
        ids = self.ids()
        self.client.post(f"/file/{ids[0]}", headers=self.htmx)  # make a active
        r = self.client.post(f"/file/{ids[0]}/close", headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(app.open_files()), 1)
        self.assertEqual(app.S["filename"], "b.csv")
        self.assertNotIn(ids[0], app.FILES)

    def test_close_last_open_file_clears_registry(self):
        self.upload([("a.csv", csv_bytes("Alpha"))])
        r = self.client.post(f"/file/{self.ids()[0]}/close", headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(app.FILES, {})
        self.assertIsNone(app.S["df"])
        self.assertIn('id="dropzone"', r.text)

    def test_close_all_closes_every_file(self):
        self.upload([("a.csv", csv_bytes("Alpha")), ("b.csv", csv_bytes("Beta"))])
        r = self.client.post("/close", headers=self.htmx)
        self.assertEqual(app.FILES, {})
        self.assertIsNone(app.S["df"])
        self.assertIn('id="dropzone"', r.text)

    # ── MAX_FILES cap ──────────────────────────────────────────────────
    def test_max_files_cap_rejects_extra_upload(self):
        orig = app.MAX_FILES
        app.MAX_FILES = 2
        try:
            self.upload([("a.csv", csv_bytes("Alpha")), ("b.csv", csv_bytes("Beta"))])
            r = self.upload([("c.csv", csv_bytes("Gamma"))])
            self.assertIn("files can be open at once", r.text)
            self.assertEqual(len(app.open_files()), 2)  # c was NOT opened
            self.assertEqual(app.S["filename"], "b.csv")
        finally:
            app.MAX_FILES = orig

    def test_cap_rejects_entire_batch_before_loading_any(self):
        orig = app.MAX_FILES
        app.MAX_FILES = 2
        try:
            self.upload([("a.csv", csv_bytes("Alpha"))])
            r = self.upload([("b.csv", csv_bytes("Beta")), ("c.csv", csv_bytes("Gamma"))])
            self.assertIn("files can be open at once", r.text)
            self.assertEqual(len(app.open_files()), 1)  # partial batch not opened
        finally:
            app.MAX_FILES = orig

    # ── inspector markup ───────────────────────────────────────────────
    def test_inspector_markup_and_active_item(self):
        self.upload([("a.csv", csv_bytes("Alpha")), ("b.csv", csv_bytes("Beta"))])
        html = to_xml(app.layout())
        self.assertIn('id="pnl-insp"', html)
        self.assertIn('id="file-items"', html)
        self.assertIn('id="rp-insp"', html)
        self.assertEqual(html.count('aria-current="true"'), 1)
        self.assertIn('data-inspector', app.CSS)
        self.assertIn("'xv-inspector'", app.HEAD_JS)

    def test_pane_toggles_are_data_pane_not_ids(self):
        """Each pane has exactly one toggle, in a pane that never collapses:
        the sidebar header's inspector button was dropped as redundant, and
        the sidebar itself is toggled from the row-cards bar. Buttons are
        keyed by data-pane, not id, so aria-expanded cannot desync."""
        self.upload([("a.csv", csv_bytes("Alpha"))])
        html = to_xml(app.layout())
        self.assertEqual(html.count('data-pane="inspector"'), 1)
        self.assertEqual(html.count('data-pane="left"'), 1)
        self.assertIn('aria-controls="pnl-left"', html)
        self.assertIn('html[data-left="collapsed"] #pnl-left', app.CSS)
        self.assertIn("'xv-leftbar'", app.HEAD_JS)

    def test_apply_refreshes_file_items_oob(self):
        self.upload([("a.csv", b"Name,Note\nAlpha,red apple\nBeta,blue\n")])
        r = self.client.post("/apply", data={"search": "red"}, headers=self.htmx)
        self.assertIn('id="file-items"', r.text)
        self.assertIn("search: red", r.text)

    # ── export and saved views follow the ACTIVE file ──────────────────
    def test_export_follows_active_file(self):
        self.upload([("a.csv", b"Name\nAlpha\nBeta\n"), ("b.csv", b"Name\nGamma\n")])
        r = self.client.get("/export/csv")
        self.assertIn("Gamma", r.text)
        self.assertNotIn("Alpha", r.text)
        a_id = self.ids()[0]
        self.client.post(f"/file/{a_id}", headers=self.htmx)
        r = self.client.get("/export/csv")
        self.assertIn("Alpha", r.text)
        self.assertNotIn("Gamma", r.text)

    def test_sheet_tab_targets_active_file_only(self):
        # single.csv has one sheet; test_data.xlsx has several.
        self.upload([("single.csv", csv_bytes("Alpha"))])
        single_id = self.ids()[0]
        with open("test_data.xlsx", "rb") as f:
            self.client.post(
                "/upload",
                files={"file": ("test_data.xlsx", f, "application/vnd.ms-excel")},
                headers=self.htmx,
            )
        xlsx_id = self.ids()[1]
        self.client.post(f"/file/{xlsx_id}", headers=self.htmx)
        other = next(s for s in app.S["sheets"] if s != app.S["sheet"])
        r = self.client.post("/sheet", data={"s": other}, headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(app.S["sheet"], other)
        # The other file's sheet is untouched by the switch.
        self.assertEqual(app.FILES[single_id]["sheet"], "Sheet1")


if __name__ == "__main__":
    unittest.main()
