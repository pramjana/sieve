"""Tests for date columns: auto-recognition, date-aware sorting and filtering,
the canonical date text shared by chips/Detail/search, and the sidebar Date
columns section that corrects the detection.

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


class DateTests(unittest.TestCase):
    def setUp(self):
        tmpdir = tempfile.mkdtemp(prefix="xv-dates-")
        self.addCleanup(shutil.rmtree, tmpdir, True)
        patcher = mock.patch.object(
            app, "VIEWS_FILE", Path(tmpdir) / "views.json")
        patcher.start()
        self.addCleanup(patcher.stop)

        # "When" is US-format text (sorts wrong lexically), "Iso" is ISO text
        # with one timed value, "Year" and "Id" must never read as dates,
        # "Junk" mixes a date with text so only a manual flag makes it a date.
        frame = pd.DataFrame({
            "Name": ["a", "b", "c", "d"],
            "When": ["1/2/2026", "10/1/2025", "2/3/2025", None],
            "Iso": ["2026-12-08", "2025-01-01", "2026-12-08 14:30", None],
            "Year": ["2024", "1001", "2024", "2024"],
            "Junk": ["2026-12-08", "0TBD", "2026-12-08", "2026-12-08"],
        }).reset_index(drop=True)
        app.S.update(
            df=frame, all_dfs={"Sheet1": frame}, sheets=["Sheet1"],
            sheet="Sheet1", filename="demo.csv", cols=list(frame.columns),
            tc="Name", sc="When", dc=list(frame.columns), fc=list(frame.columns),
            flt={}, ft={}, search="", sel=None, error=None, view_restored=False,
            sort="", sort_dir="asc", dc_az=False,
            dates=app.date_cols(frame),
        )
        self.client = TestClient(app.app)
        self.htmx = {"HX-Request": "true"}

    def titles(self):
        """Row-card titles in the order the middle pane renders them."""
        html = self.client.get("/", headers=self.htmx).text
        return re.findall(r'class="rtitle"[^>]*>([^<]*)<', html)

    def chips(self, idx):
        """Chip values in one lazily-loaded filter group."""
        html = self.client.get(f"/filter/{idx}", headers=self.htmx).text
        return re.findall(r'value="([^"]*)"', html)

    # ── recognition ────────────────────────────────────────────────────
    def test_detection_accepts_text_dates_and_rejects_numbers(self):
        self.assertEqual(app.S["dates"], ["When", "Iso"])

    def test_native_datetime_column_is_a_date(self):
        frame = pd.DataFrame({"D": pd.to_datetime(["2026-12-08", None])})
        self.assertEqual(app.date_cols(frame), ["D"])

    def test_native_datetime_column_detected_on_upload(self):
        tmp = Path(tempfile.mkdtemp(prefix="xv-xlsx-")) / "d.xlsx"
        frame = pd.DataFrame({"D": pd.to_datetime(["2026-12-08", "2025-06-01"])})
        frame.to_excel(tmp, index=False)
        with open(tmp, "rb") as f:
            self.client.post("/upload", files={"file": ("d.xlsx", f, app._XLSX_MIME)},
                             headers=self.htmx)
        self.assertEqual(app.S["dates"], ["D"])
        shutil.rmtree(tmp.parent, True)

    def test_mixed_date_and_text_column_is_rejected(self):
        self.assertNotIn("Junk", app.S["dates"])

    def test_looks_date_respects_the_cap(self):
        # Only the first `cap` values decide, so a column that goes bad later
        # still reads as a date — the Date columns section is the correction.
        s = pd.Series(["2026-01-01"] * 5 + ["nope"])
        self.assertTrue(app.looks_date(s, cap=5))
        self.assertFalse(app.looks_date(s, cap=6))

    # ── canonical text ─────────────────────────────────────────────────
    def test_date_text_formatting(self):
        s = pd.Series(["2026-12-08", "2026-12-08 14:30:00", "1/2/2026", "zzz", None])
        self.assertEqual([None if pd.isna(v) else v for v in app.date_text(s)],
                         ["2026-12-08", "2026-12-08 14:30:00", "2026-01-02", "zzz", None])
        self.assertEqual(app.date_fmt(pd.Timestamp("2026-12-08")), "2026-12-08")
        self.assertEqual(app.date_fmt(pd.Timestamp("2026-12-08 14:30")),
                         "2026-12-08 14:30:00")
        self.assertEqual(app.date_fmt("2026-12-08"), "2026-12-08")

    def test_detail_shows_canonical_date(self):
        """A midnight Timestamp must not print as 2026-12-08 00:00:00."""
        frame = pd.DataFrame({"N": ["x"], "D": pd.to_datetime(["2026-12-08"])})
        app.S.update(df=frame, all_dfs={"Sheet1": frame}, cols=list(frame.columns),
                     dc=list(frame.columns), tc="N", sc="", dates=["D"], sel=None)
        html = self.client.get("/row/0", headers=self.htmx).text
        self.assertIn('class="val">2026-12-08<', html)
        self.assertNotIn("00:00:00", html)

    # ── sorting ────────────────────────────────────────────────────────
    def test_date_sort_is_chronological_not_lexical(self):
        self.client.post("/cfg", data={"sort": "When"}, headers=self.htmx)
        # Lexically "1/2/2026" < "10/1/2025"; by date the order flips, and the
        # blank row stays last (it is NaT under the coerce key).
        self.assertEqual(self.titles(), ["c", "b", "a", "d"])
        self.client.post("/cfg", data={"sort_dir": "desc"}, headers=self.htmx)
        self.assertEqual(self.titles(), ["a", "b", "c", "d"])

    def test_unflagged_junk_column_sorts_lexically_with_text_last(self):
        """A manual flag makes a partly-junk column sort by date: the junk
        value parses to NaT and goes last, exactly where blanks already go."""
        self.client.post("/cfg/date-cols",
                         data={"dates_present": "1", "dates": ["Junk"]},
                         headers=self.htmx)
        self.client.post("/cfg", data={"sort": "Junk"}, headers=self.htmx)
        self.assertEqual(self.titles(), ["a", "c", "d", "b"])
        # Unflagged, the same column is a string: "0TBD" < "2026-12-08".
        self.client.post("/cfg/date-cols", data={"dates_present": "1"},
                         headers=self.htmx)
        self.client.post("/cfg", data={"sort": "Junk"}, headers=self.htmx)
        self.assertEqual(self.titles(), ["b", "a", "c", "d"])

    def test_text_columns_still_sort_lexically(self):
        self.client.post("/cfg", data={"sort": "Year"}, headers=self.htmx)
        self.assertEqual(self.titles(), ["b", "a", "c", "d"])

    def test_iso_column_sorts_as_date_with_times_last_value(self):
        self.client.post("/cfg", data={"sort": "Iso"}, headers=self.htmx)
        self.assertEqual(self.titles(), ["b", "a", "c", "d"])

    # ── filtering ──────────────────────────────────────────────────────
    def test_chips_use_canonical_text(self):
        # Column index of "Iso" in S["cols"].
        idx = app.S["cols"].index("Iso")
        self.assertIn("2026-12-08", self.chips(idx))
        self.assertIn("2026-12-08 14:30:00", self.chips(idx))
        self.assertNotIn("2026-12-08 00:00:00", self.chips(idx))

    def test_native_datetime_chips_actually_match(self):
        """The bug: chip labels were str(Timestamp) ("2026-12-08 00:00:00")
        while the filter compared astype(str) ("2026-12-08"), so picking a
        date chip returned nothing."""
        frame = pd.DataFrame({
            "N": ["x", "y", "z"],
            "D": pd.to_datetime(["2026-12-08", "2025-06-01", None]),
        }).reset_index(drop=True)
        app.S.update(df=frame, all_dfs={"Sheet1": frame}, cols=list(frame.columns),
                     tc="N", sc="", dc=list(frame.columns), fc=list(frame.columns),
                     flt={}, ft={}, search="", sel=None, dates=["D"])
        chips = self.chips(app.S["cols"].index("D"))
        self.assertIn("2026-12-08", chips)
        r = self.client.post("/apply", data={"cf_1": "2026-12-08", "cf_1_present": "1"},
                             headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertIn("1 of 3 rows", r.text)

    def test_blank_chip_matches_nat(self):
        r = self.client.post("/apply",
                             data={"cf_1": app.BLANK, "cf_1_present": "1"},
                             headers=self.htmx)
        self.assertIn("1 of 4 rows", r.text)

    def test_text_filter_matches_canonical_text(self):
        r = self.client.post("/apply", data={"ft_2": "2026-12"}, headers=self.htmx)
        self.assertIn("2 of 4 rows", r.text)

    def test_search_matches_canonical_text(self):
        r = self.client.post("/apply", data={"search": "14:30"}, headers=self.htmx)
        self.assertIn("1 of 4 rows", r.text)

    # ── manual override ────────────────────────────────────────────────
    def test_date_cols_endpoint_sets_and_clears(self):
        r = self.client.post("/cfg/date-cols",
                             data={"dates_present": "1", "dates": ["Year"]},
                             headers=self.htmx)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(app.S["dates"], ["Year"])
        self.assertIn('id="date-pick"', r.text)
        self.assertIn("hx-swap-oob", r.text)
        self.assertIn("1 of 5", r.text)
        # Untick everything: dates becomes empty, columns read as text again.
        self.client.post("/cfg/date-cols", data={"dates_present": "1"},
                         headers=self.htmx)
        self.assertEqual(app.S["dates"], [])

    def test_date_cols_drops_unknown_columns(self):
        self.client.post("/cfg/date-cols",
                        data={"dates_present": "1", "dates": ["Ghost", "Iso"]},
                        headers=self.htmx)
        self.assertEqual(app.S["dates"], ["Iso"])

    def test_flagging_a_column_changes_how_it_filters(self):
        app.S["flt"] = {"Junk": {"0TBD"}}
        self.client.post("/cfg/date-cols",
                         data={"dates_present": "1", "dates": ["Junk"]},
                         headers=self.htmx)
        # The stale text selection is gone rather than silently wrong.
        self.assertEqual(app.S["flt"], {})

    def test_detail_and_cards_follow_the_override(self):
        app.S["dates"] = []
        self.assertEqual(self.titles(), ["a", "b", "c", "d"])
        html = self.client.get("/row/2", headers=self.htmx).text
        self.assertIn('class="val">2026-12-08 14:30<', html)
        self.client.post("/cfg/date-cols",
                         data={"dates_present": "1", "dates": ["Iso"]},
                         headers=self.htmx)
        html = self.client.get("/row/2", headers=self.htmx).text
        self.assertIn('class="val">2026-12-08 14:30:00<', html)

    # ── saved views ────────────────────────────────────────────────────
    def test_saved_view_round_trips_dates(self):
        app.S["dates"] = ["Iso"]
        self.client.post("/view/save", headers=self.htmx)
        entry = json.loads(app.VIEWS_FILE.read_text(encoding="utf-8"))["demo.csv"]["Sheet1"]
        self.assertEqual(entry["dates"], ["Iso"])

        app.S["dates"] = ["When"]
        app.apply_view(entry)
        self.assertEqual(app.S["dates"], ["Iso"])

    def test_saved_view_without_dates_key_keeps_detection(self):
        detected = list(app.S["dates"])
        app.apply_view({"tc": "Name", "sc": "", "dc": ["Name"], "fc": ["Iso"],
                        "flt": {}, "ft": {}, "search": ""})
        self.assertEqual(app.S["dates"], detected)

    def test_saved_view_dates_drops_stale_columns(self):
        app.apply_view({"tc": "Name", "sc": "", "dc": ["Name"], "fc": ["Iso"],
                        "flt": {}, "ft": {}, "search": "",
                        "dates": ["Ghost", "Iso"]})
        self.assertEqual(app.S["dates"], ["Iso"])

    def test_dates_reset_on_sheet_switch(self):
        frame2 = pd.DataFrame({"Only": ["2024-01-01"]}).reset_index(drop=True)
        app.S.update(all_dfs={"Sheet1": app.S["df"], "Sheet2": frame2},
                     sheets=["Sheet1", "Sheet2"])
        self.client.post("/sheet", data={"s": "Sheet2"}, headers=self.htmx)
        self.assertEqual(app.S["dates"], ["Only"])


if __name__ == "__main__":
    unittest.main()
