# Sieve

Spreadsheet viewing without opening Excel. Upload a file, narrow it down with
search and filters, look at the rows you care about, and export just those
rows as CSV or Excel. One Python file, FastHTML + HTMX + pandas.

![Sieve in the Frost and Midnight themes](screenshot.png)

## What it does

- Upload `.xlsx`, `.xls`, or `.csv` — browse every sheet
- Keep up to 8 files open at once and switch between them in the Files
  inspector on the right — drag its divider to resize, `Ctrl`/`⌘` + `I` to
  collapse it, `[` / `]` to cycle
- Sidebar sections collapse; pane widths and which sections you leave open
  are remembered in your browser
- Search across the whole sheet, filter columns with checkboxes or text
- Pick which columns show in the detail pane
- Save a view per file and sheet; it comes back when you open the file again
- Export the filtered rows as CSV or Excel
- Four themes — Ink, Paper, Frost, Midnight — remembered in your browser

## Run it

```bash
uv venv .venv --python 3.11
uv pip install -p .venv/bin/python -r requirements.txt
.venv/bin/python app.py
```

Then open http://localhost:8766.

## Good to know

- Single process, in-memory state — run it with one worker.
- Nothing leaves your machine; saved views live in a local `saved_views.json`.
- Files up to 100 MB; the row list renders 500 cards at a time.
- Each open file keeps its own search, filters and column choices. Saved
  views are keyed by filename + sheet, so two files with the same name share
  one saved view.
