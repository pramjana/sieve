"""
Sieve — slice and dice spreadsheets: FastHTML + HTMX, pandas.
Upload → filter → browse → inspect → export.
"""

from pathlib import Path
from io import BytesIO

import json
import re
import time
import uuid
from urllib.parse import quote

import pandas as pd
from fasthtml.svg import Circle, Path as SvgPath
from fasthtml.common import (
    FastHTML, Style, Script, StaticFiles, Request,
    A, Button, Details, Div, Form, H2, H4, Input,
    Label, Option, P, Select, Span, Summary, Svg,
)

# ═══════════════════════════════════════════════════════════════════════════
# CSS
# ═══════════════════════════════════════════════════════════════════════════

CSS = r"""
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
/* Four palettes, one design language: a ledger. "Ink" (dark, the CSS default)
   and "Paper" (light) are warm graphite with an antique-brass accent and an
   Iowan/Palatino ledger serif. "Frost" (Apple light) and "Midnight" (Apple
   dark) are the same structure in a cool grey with a blue accent and SF Pro.
   Selected via [data-theme="…"] on <html> (see HEAD_JS). Every surface color
   is a token — a theme is just a var block. Tokens are: 4px spacing steps,
   three text roles, one accent, hairline depth (no glow, no drop shadows on
   panes), one ease curve. */
:root{
  /* Surfaces: graphite, tinted warm. No shadow on panes — hairlines only. */
  --bg:#12110f;      /* page / behind the panes */
  --panel:#1a1917;   /* pane surface */
  --raised:#232120;  /* input, hover surface */
  --raised2:#2b2927; /* hover, one step up from raised */
  --border:rgba(239,233,222,.10);   /* hairline */
  --border2:rgba(239,233,222,.20);  /* hairline, for things that must read */
  /* Text: exactly three roles. */
  --txt2:#efe9de;    /* primary */
  --txt:#b3ac9f;     /* secondary */
  --muted:#8f887c;   /* meta, captions, icons */
  --accent:#c9a45c;  /* the one accent: primary action, selection, a key number */
  --accent2:#b8934a;
  --accent-ink:#191510;
  --sel:rgba(201,164,92,.14);       /* selection wash — same hue, low alpha */
  --danger:#e0705e;
  --overlay:rgba(18,17,15,.76);
  --r:10px;--rs:6px;
  --font-ui:'Helvetica Neue',Helvetica,'Segoe UI Variable Text','Segoe UI',system-ui,Arial,sans-serif;
  --font-serif:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,'Times New Roman',serif;
  --font-mono:'SF Mono','Cascadia Mono',Consolas,'Liberation Mono',Menlo,monospace;
  --ease:cubic-bezier(.22,1,.36,1);
}
[data-theme="light"]{
  /* Paper: the same warm graphite, inverted. */
  --bg:#f5f2ec;
  --panel:#fdfbf7;
  --raised:#f0ece3;
  --raised2:#e7e2d7;
  --border:rgba(31,27,22,.12);
  --border2:rgba(31,27,22,.22);
  --txt2:#1f1b16;
  --txt:#5e554a;
  --muted:#746b5f;
  --accent:#7d601c;
  --accent2:#6a5117;
  --accent-ink:#fdfcf8;
  --sel:rgba(138,106,31,.12);
  --danger:#b4402f;
  --overlay:rgba(245,242,236,.84);
  --r:10px;--rs:6px;
}
[data-theme="frost"]{
  /* Frost: cool grey ramp, blue accent, SF Pro. Same ledger structure. */
  --bg:#f2f3f5;
  --panel:#ffffff;
  --raised:#f2f3f5;
  --raised2:#e8eaee;
  --border:rgba(20,22,26,.10);
  --border2:rgba(20,22,26,.20);
  --txt2:#1b1d21;
  --txt:#5c6068;
  --muted:#6e737c;
  --accent:#0a57ae;
  --accent2:#094c98;
  --accent-ink:#ffffff;
  --sel:rgba(11,98,196,.10);
  --danger:#b4322b;
  --overlay:rgba(242,243,245,.84);
  --r:10px;--rs:6px;
  --font-ui:-apple-system,BlinkMacSystemFont,'SF Pro Text','Inter','Helvetica Neue',system-ui,sans-serif;
  --font-serif:-apple-system,BlinkMacSystemFont,'SF Pro Display','Inter','Helvetica Neue',system-ui,sans-serif;
}
[data-theme="midnight"]{
  /* Midnight: true black page, cool graphite panes, blue accent. */
  --bg:#000000;
  --panel:#161719;
  --raised:#222326;
  --raised2:#2c2e32;
  --border:rgba(245,247,250,.10);
  --border2:rgba(245,247,250,.20);
  --txt2:#f5f7fa;
  --txt:#a9adb4;
  --muted:#82878f;
  --accent:#4d93e2;
  --accent2:#63a3ea;
  --accent-ink:#06121f;
  --sel:rgba(77,147,226,.16);
  --danger:#e5705f;
  --overlay:rgba(0,0,0,.76);
  --r:10px;--rs:6px;
  --font-ui:-apple-system,BlinkMacSystemFont,'SF Pro Text','Inter','Helvetica Neue',system-ui,sans-serif;
  --font-serif:-apple-system,BlinkMacSystemFont,'SF Pro Display','Inter','Helvetica Neue',system-ui,sans-serif;
}
html,body{height:100%;width:100%;font-family:var(--font-ui);
  background:var(--bg);color:var(--txt);font-size:13px;line-height:1.5;
  font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}

/* Layout. Panes sit on the page with a 16px edge; the resize handles take the
   place of the gap between them. Depth is a hairline, never a drop shadow. */
.app{display:flex;height:100vh;padding:16px}
.pnl{display:flex;flex-direction:column;overflow:hidden;background:var(--panel);
  border:1px solid var(--border);border-radius:var(--r);min-width:240px}
.rh{width:12px;flex-shrink:0;cursor:col-resize;display:flex;align-items:center;
  justify-content:center}
.rh::after{content:"";width:2px;height:24px;border-radius:1px;background:var(--border2);
  transition:background 140ms var(--ease)}
.rh:hover::after,.rh.drag::after{background:var(--accent)}
.pnh{display:flex;align-items:center;justify-content:space-between;gap:8px;
  height:56px;padding:0 16px;border-bottom:1px solid var(--border);
  flex-shrink:0;position:relative}
.pnb{flex:1;overflow-y:auto;padding:16px}
.pnb::-webkit-scrollbar{width:8px}
.pnb::-webkit-scrollbar-track{background:0 0}
.pnb::-webkit-scrollbar-thumb{background:var(--border2);border-radius:4px}

/* Sidebar head */
.stitle{font-family:var(--font-serif);font-size:17px;font-weight:600;
  color:var(--txt2);line-height:1.2}
.ssub{font-family:var(--font-mono);font-size:11px;color:var(--muted);margin-top:2px}
.ptitle{font-size:13px;font-weight:500;color:var(--txt2)}
.theme-btn{width:32px;height:32px;display:inline-flex;align-items:center;
  justify-content:center;padding:0;border:1px solid var(--border);
  border-radius:var(--rs);background:transparent;color:var(--muted);
  cursor:pointer;transition:border-color 140ms var(--ease),color 140ms var(--ease)}
.theme-btn:hover,.theme-btn:focus-visible{border-color:var(--border2);color:var(--txt2)}
.tpop{position:absolute;top:48px;right:8px;z-index:60;display:none;min-width:176px;
  background:var(--panel);border:1px solid var(--border);border-radius:var(--r);
  padding:4px}
.tpop.open{display:block}
.tpop-h{font-size:11px;color:var(--muted);padding:8px 8px 4px}
.topt{display:flex;align-items:center;gap:8px;height:32px;padding:0 8px;
  border-radius:var(--rs);cursor:pointer;font-size:12px;color:var(--txt)}
.topt:hover{background:var(--raised2)}
.topt.on{color:var(--txt2)}
.topt:focus-visible{outline:1px solid var(--accent);outline-offset:-1px}
.tsw{width:14px;height:14px;border-radius:50%;border:1px solid var(--border2);flex-shrink:0}
.tck{margin-left:auto;visibility:hidden;color:var(--accent)}
.topt.on .tck{visibility:visible}

/* Sections. Each one is a disclosure: label + count + chevron on one row,
   block below. A label sits 8px above its own block, blocks 24px apart.
   Closed sections keep their count visible — the header is the state. */
.sect{margin-bottom:24px}
.sect>summary{list-style:none;cursor:pointer;display:flex;align-items:center;
  gap:8px;min-height:20px}
.sect>summary::-webkit-details-marker{display:none}
.sect>summary:hover .slbl,.sect>summary:hover .sect-chev{color:var(--txt2)}
.sect>summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.slbl{font-size:11px;font-weight:500;color:var(--muted)}
.sect-n{font-family:var(--font-mono);font-size:11px;color:var(--muted);
  margin-left:auto;white-space:nowrap}
.sect-chev{flex-shrink:0;color:var(--muted);transition:transform 140ms var(--ease)}
.sect[open] .sect-chev{transform:rotate(90deg)}
.sect-b{padding-top:8px}
/* Quiet actions in a row: secondary buttons only. The one filled button per
   screen is Upload, before a file is loaded. */
.sect-actions{display:flex;gap:4px;align-items:center;flex-wrap:wrap;
  margin-bottom:8px}
.sig-dim{font-family:var(--font-mono);font-size:11px;color:var(--muted)}
.mono-meta{font-family:var(--font-mono);font-size:11px;color:var(--muted);
  margin-top:8px;word-break:break-all;line-height:1.4}
.restored{font-size:11px;color:var(--accent);margin-bottom:4px}

/* Upload */
.dz{border:1px dashed var(--border2);border-radius:var(--r);padding:20px 12px;
  text-align:center;cursor:pointer;transition:border-color 140ms var(--ease),
  background-color 140ms var(--ease)}
.dz:hover,.dz.on{border-color:var(--accent);background:var(--raised2)}
/* Loaded and error states are informational — no pointer affordance. */
.dz.static{border-style:solid;cursor:default}
.dz.static:hover{border-color:var(--border2);background:transparent}
.dz-ic{color:var(--muted);display:flex;justify-content:center;margin-bottom:8px}
.dz-actions{display:flex;gap:4px;align-items:center;justify-content:center;margin-top:8px}
.err{color:var(--danger)}
.dz-t{font-size:12px;color:var(--txt);line-height:1.4}
.dz-f{font-size:12px;color:var(--txt2);margin-top:4px;word-break:break-all;
  font-family:var(--font-mono)}

/* Buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;
  height:32px;padding:0 12px;border:1px solid var(--border);border-radius:var(--rs);
  background:var(--raised);color:var(--txt2);font-size:12px;font-weight:500;
  cursor:pointer;text-decoration:none;font-family:inherit;
  transition:background-color 140ms var(--ease),border-color 140ms var(--ease),
  color 140ms var(--ease)}
.btn:hover{background:var(--raised2);border-color:var(--border2)}
.btn:active{transform:scale(.98)}
.btn:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.bp{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.bp:hover{background:var(--accent2);border-color:var(--accent2)}
.bxs{height:24px;padding:0 8px;font-size:11px}
/* Toggled-on state for buttons that are switches (Detail fields A-Z). Same
   surface step + hairline as the sheet tabs, so the accent stays on actions. */
.btn.on{background:var(--raised2);border-color:var(--border2);color:var(--txt2)}
.bc{background:transparent;border-color:var(--border);color:var(--danger)}
.bc:hover{background:var(--raised2);border-color:var(--danger)}

/* Inputs */
input[type="text"],input[type="search"],select{width:100%;height:32px;padding:0 12px;
  border:1px solid var(--border);border-radius:var(--rs);
  background:var(--raised);color:var(--txt2);font-size:12px;
  font-family:inherit;outline:none;transition:border-color 140ms var(--ease)}
input[type="text"]:focus,input[type="search"]:focus,select:focus{border-color:var(--accent)}
input::placeholder{color:var(--muted)}
select{cursor:pointer}
select option{background:var(--panel);color:var(--txt2)}

/* Sheet tabs. Selected = surface step + hairline, so the accent stays on the
   actions. */
.stabs{display:flex;flex-wrap:wrap;gap:4px}
.stab{height:28px;padding:0 12px;border-radius:var(--rs);border:1px solid var(--border);
  background:transparent;color:var(--txt);font-size:11px;font-family:inherit;
  cursor:pointer;transition:background-color 140ms var(--ease),
  border-color 140ms var(--ease),color 140ms var(--ease)}
.stab:hover{background:var(--raised2);color:var(--txt2)}
.stab.on{background:var(--raised2);border-color:var(--border2);color:var(--txt2)}
.stab:focus-visible{outline:2px solid var(--accent);outline-offset:1px}

/* Ledger rows. The signature: one mono record-number gutter, right-aligned,
   identical in every row. */
.rlist{display:flex;flex-direction:column;gap:4px}
.rcard{display:grid;grid-template-columns:32px minmax(0,1fr);column-gap:12px;
  align-items:baseline;padding:8px 12px;border-radius:var(--rs);
  border:1px solid transparent;cursor:pointer;
  transition:background-color 120ms var(--ease),border-color 120ms var(--ease);
  content-visibility:auto;contain-intrinsic-size:auto 52px}
.rcard:hover{background:var(--raised2)}
.rcard.sel{background:var(--sel);border-color:var(--accent)}
.rcard:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.rno{font-family:var(--font-mono);font-size:11px;color:var(--muted);
  text-align:right;grid-row:span 2;align-self:start}
.rtitle{font-family:var(--font-serif);font-size:14px;font-weight:600;color:var(--txt2);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.35}
.rsub{font-size:12px;color:var(--txt);white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;line-height:1.4}

/* Detail grid: the field ledger. The record number repeats here, in the same
   mono gutter, so a row stays identifiable once it is open. */
.dhead-row{display:flex;align-items:baseline;gap:12px;margin-bottom:16px}
.dno{font-family:var(--font-mono);font-size:12px;color:var(--muted);
  min-width:32px;text-align:right}
.dtitle{font-family:var(--font-serif);font-size:15px;font-weight:600;
  color:var(--txt2);line-height:1.3}
.dgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.dcell{padding:8px 12px;border-radius:var(--rs);background:transparent;
  border:1px solid var(--border)}
.dcell .lbl{font-size:11px;color:var(--muted);margin-bottom:4px;line-height:1.3;
  min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dcell .val{font-family:var(--font-mono);font-size:12px;word-break:break-word;
  color:var(--txt2);line-height:1.5;min-height:18px}
.dcell .val:empty::before{content:"\2014";color:var(--muted)}
.dhead{display:flex;align-items:center;justify-content:space-between;gap:8px}
.copy-btn{flex-shrink:0;height:20px;padding:0 6px;border:1px solid var(--border);border-radius:var(--rs);
  background:transparent;color:var(--muted);font-family:inherit;font-size:11px;
  cursor:pointer;transition:border-color 120ms var(--ease),color 120ms var(--ease)}
.copy-btn:hover,.copy-btn:focus-visible{border-color:var(--border2);color:var(--txt2)}
/* One Detail pane holds one Copy per field, so five identical buttons at rest
   make the grid read as repetition instead of values. Quiet until the cell is
   hovered or keyboard-focused — it stays in the DOM, so Tab still reaches it. */
.dcell .copy-btn{opacity:0;transition:opacity 120ms var(--ease),
  border-color 120ms var(--ease),color 120ms var(--ease)}
.dcell:hover .copy-btn,.dcell:focus-within .copy-btn{opacity:1}
@media (prefers-reduced-motion:reduce){.dcell .copy-btn{transition:none}}

/* Chips */
.fgrp{margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--border);
  content-visibility:auto;contain-intrinsic-size:auto 40px}
.fgrp summary{list-style:none;cursor:pointer;display:flex;align-items:center;
  justify-content:space-between;gap:8px;min-height:24px}
.fgrp summary::-webkit-details-marker{display:none}
.fgrp summary:hover .fgrp-t{color:var(--txt2)}
.fgrp summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.fgrp-on{color:var(--accent);font-size:11px;white-space:nowrap;font-family:var(--font-mono);
  flex-shrink:0}
.fgrp-body{padding-top:8px}
/* min-width:0 so the title can shrink below its text width: without it a long
   column name pushes the badge out of the rail instead of ellipsizing. */
.fgrp-t{font-size:12px;font-weight:500;color:var(--txt);line-height:1.3;
  min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* Chip scroll boxes (Detail/Filter Columns pickers, filter groups).
   .tall (many chips) gets a roomier default height and a JS drag handle
   (.fchips-h, see resize grip JS) — native resize grips are too fiddly. */
.fchips{display:flex;flex-wrap:wrap;gap:4px;overflow-y:auto;max-height:60vh}
.fchips.tall{height:180px;min-height:48px}
.fchips-h{height:12px;margin:2px 0 4px;cursor:row-resize;display:flex;
  align-items:center;justify-content:center;flex-shrink:0;border-radius:var(--rs)}
.fchips-h::after{content:"";width:24px;height:2px;border-radius:1px;background:var(--border2);
  transition:background 140ms var(--ease)}
.fchips-h:hover::after,.fchips-h.drag::after{background:var(--accent)}
/* inline-block (not inline-flex): text-overflow gives no ellipsis for a flex
   box's anonymous text, and the checkbox inside is clipped out of the flow
   anyway, so flex bought nothing. line-height 22px = 24px border-box - 2px
   border. position:relative anchors that clipped input's absolute box. */
.chip{position:relative;display:inline-block;height:24px;line-height:22px;padding:0 8px;
  max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  border-radius:var(--rs);border:1px solid var(--border);font-family:var(--font-mono);
  font-size:11px;cursor:pointer;background:transparent;color:var(--txt);
  user-select:none;transition:background-color 120ms var(--ease),
  border-color 120ms var(--ease),color 120ms var(--ease)}
.chip:hover{background:var(--raised2);color:var(--txt2)}
.chip.on{background:var(--sel);border-color:var(--accent);color:var(--txt2)}
/* The checkbox stays focusable (clip, not display:none) so keyboards can
   reach chips; the chip itself carries the focus ring. */
.chip input{position:absolute;width:1px;height:1px;padding:0;margin:-1px;
  overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.chip:focus-within{outline:2px solid var(--accent);outline-offset:1px}
.colf-more{font-size:11px;color:var(--muted);padding:8px 0 0;
  align-items:center;gap:8px;flex-wrap:wrap;display:none}
.colf-more.on{display:flex}
.cf-hide{display:none!important}

/* Result bar */
.rbar{display:flex;align-items:center;justify-content:space-between;gap:12px;
  font-family:var(--font-mono);font-size:11px;color:var(--muted);
  padding:0 16px;height:56px;
  border-bottom:1px solid var(--border);flex-shrink:0}
.rbar .count{color:var(--txt2)}
.rbar .rgroup{display:flex;align-items:center;gap:10px;min-width:0}
.rbar span{display:flex;align-items:center;gap:6px;min-width:0;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* Welcome / empty states */
.welcome{display:flex;flex-direction:column;align-items:center;justify-content:center;
  height:100%;text-align:center;color:var(--muted)}
.welcome .ic{color:var(--muted);margin-bottom:16px}
.welcome h2{font-family:var(--font-serif);font-size:16px;font-weight:600;
  color:var(--txt2);margin-bottom:4px}
.welcome p{font-size:12px;max-width:240px;line-height:1.5}
.empty{text-align:center;padding:24px 16px;color:var(--muted);font-size:12px;
  line-height:1.5}

/* File inspector. A rail on the right, 260px by default and resizable by
   dragging #rp-insp (a .rh handle). Collapsing it hands its width back to
   the detail pane (flex:1), so no width arithmetic is needed. */
.pnl-insp{flex:0 0 260px}
html[data-inspector="collapsed"] .pnl-insp,
html[data-inspector="collapsed"] #rp-insp{display:none}
/* Sidebar. Same trick: the pane and its handle (#rh1 — a handle for a
   hidden pane is a dead target) both go, and #pnl-right (flex:1) absorbs
   the width, so no arithmetic. The stored width in xv-panes is untouched,
   so the sidebar comes back at the width it was dragged to. */
html[data-left="collapsed"] #pnl-left,
html[data-left="collapsed"] #rh1{display:none}
.frow{display:grid;grid-template-columns:1fr 24px;gap:8px;align-items:center;
  margin-bottom:8px}
.fitem{display:grid;grid-template-columns:16px minmax(0,1fr);column-gap:8px;
  align-items:center;min-width:0;padding:8px 12px;
  border:1px solid var(--border);border-radius:var(--rs);background:transparent;
  color:var(--txt);font-family:inherit;font-size:12px;cursor:pointer;
  transition:background-color 120ms var(--ease),border-color 120ms var(--ease),
  color 120ms var(--ease)}
.fitem:hover{background:var(--raised2);border-color:var(--border2);color:var(--txt2)}
.fitem.on{background:var(--sel);border-color:var(--accent);color:var(--txt2)}
.fitem:focus-visible{outline:2px solid var(--accent);outline-offset:-1px}
.fitem svg{color:var(--muted)}
.fitem.on svg{color:var(--accent)}
.fitem-text{display:flex;flex-direction:column;gap:2px;min-width:0}
.fitem-name{font-family:var(--font-mono);font-size:12px;color:var(--txt2);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fitem-meta{font-family:var(--font-mono);font-size:11px;color:var(--muted);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fitem-badges{display:flex;gap:8px;flex-wrap:wrap;margin-top:4px}
.fitem-badge{font-family:var(--font-mono);font-size:11px;color:var(--muted)}
.fitem-close{width:24px;height:24px;display:inline-flex;align-items:center;
  justify-content:center;border:1px solid transparent;border-radius:var(--rs);
  background:transparent;color:var(--muted);cursor:pointer;
  transition:background-color 120ms var(--ease),border-color 120ms var(--ease),
  color 120ms var(--ease)}
.fitem-close:hover{background:var(--raised2);border-color:var(--border2);color:var(--txt2)}
.fitem-close:focus-visible{outline:2px solid var(--accent);outline-offset:-1px}

/* One entrance, for swapped-in content only. */
@keyframes rise{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@keyframes spin{to{transform:rotate(360deg)}}
.htmx-added{animation:rise 160ms var(--ease)}

/* Loading, for heavyweight requests only (upload, sheet switch, close). */
.loading-overlay{
  position:fixed;inset:0;background:var(--overlay);
  display:flex;align-items:center;justify-content:center;
  z-index:9999;opacity:0;visibility:hidden;
  transition:opacity 160ms var(--ease),visibility 160ms var(--ease);
  pointer-events:none;
}
.loading-overlay.active{opacity:1;visibility:visible;pointer-events:auto}
.loading-spinner{width:24px;height:24px;display:flex;align-items:center;justify-content:center}
.loading-spinner::after{
  content:"";width:20px;height:20px;border:2px solid var(--border2);
  border-top-color:var(--accent);border-radius:50%;
  animation:spin 700ms linear infinite;
}

/* Util */
.mt6{margin-top:6px}.mt8{margin-top:8px}
.wf{width:100%}
.mb4{margin-bottom:4px}

/* Respect the OS setting: no entrance, no spinner rotation. */
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:1ms!important;animation-iteration-count:1!important;
    transition-duration:1ms!important}
}
"""

# ═══════════════════════════════════════════════════════════════════════════
# JavaScript
# ═══════════════════════════════════════════════════════════════════════════

JS = r"""
document.addEventListener('DOMContentLoaded', () => {
  // Drag-and-drop. All handlers are DELEGATED to document: upload, sheet
  // switches, and close replace #app via outerHTML, which destroys the
  // dropzone element. Direct listeners would silently die with it.
  const dropForm = () => document.getElementById('upload-form');
  const inDropzone = ev => ev.target?.closest?.('#dropzone');
  ['dragenter','dragover'].forEach(e => document.addEventListener(e, ev => {
    const dz = inDropzone(ev); if (!dz) return;
    ev.preventDefault(); dz.classList.add('on');
  }));
  ['dragleave','drop'].forEach(e => document.addEventListener(e, ev => {
    const dz = inDropzone(ev); if (!dz) return;
    ev.preventDefault(); dz.classList.remove('on');
  }));
  document.addEventListener('drop', ev => {
    if (!inDropzone(ev)) return;
    const form = dropForm();
    if (ev.dataTransfer.files.length && form) {
      form.querySelector('input[type="file"]').files = ev.dataTransfer.files;
      form.requestSubmit();
    }
  });
  document.addEventListener('click', ev => {
    if (!inDropzone(ev)) return;
    dropForm()?.querySelector('input[type="file"]')?.click();
  });

  // Row selection highlighting
  document.addEventListener('click', ev => {
    const card = ev.target.closest('.rcard');
    if (!card) return;
    document.querySelectorAll('.rcard.sel').forEach(c => {
      c.classList.remove('sel');
      c.setAttribute('aria-pressed', 'false');
    });
    card.classList.add('sel');
    card.setAttribute('aria-pressed', 'true');
  });

  // Keep chip styling in sync with native checkbox changes. Filter groups
  // opt into auto-submit; detail columns are committed with Apply.
  document.addEventListener('change', ev => {
    const cb = ev.target.closest('.chip input[type="checkbox"]');
    if (!cb) return;
    const chip = cb.closest('.chip');
    chip?.classList.toggle('on', cb.checked);
    if (cb.form?.dataset.autosubmit === 'true') cb.form.requestSubmit();
  });

  // Select-all / Clear-all
  document.addEventListener('click', ev => {
    const btn = ev.target.closest('[data-sel], [data-clear]');
    if (!btn) return;
    const group = btn.closest('.fgrp, .sect');
    if (!group) return;
    const all = btn.hasAttribute('data-sel');
    group.querySelectorAll('.chip').forEach(c => {
      const cb = c.querySelector('input[type="checkbox"]');
      if (cb) { cb.checked = all; c.classList.toggle('on', all); }
    });
    const form = group.matches('form') ? group : group.querySelector('form');
    // Detail columns commit explicitly via Apply; their All/Clear buttons are
    // pure client-side bulk toggles and must not auto-submit.
    if (form && !form.closest('#detail-pick, #filter-pick')) form.requestSubmit();
  });

  // ── Filter chip search + filter-group cap ─────────────────────────
  // #fc-search narrows the Filter Columns picker chips client-side.
  // The group list shows at most CF_CAP stubs (plus stubs with an active
  // filter, which always stay visible); capping is pure client-side.
  const CF_CAP = 30, CF_STEP = 50;
  let cfShown = CF_CAP;
  const applyColFilterView = () => {
    const list = document.getElementById('col-filters');
    const foot = document.getElementById('colf-more');
    if (!list || !foot) return;
    const stubs = [...list.querySelectorAll('.fgrp')];
    const isActive = el => !!el.querySelector('.fgrp-on');
    let rest = 0;
    stubs.forEach(el => {
      let vis;
      if (isActive(el)) vis = true;
      else { rest += 1; vis = rest <= cfShown; }
      // Class-based (not inline style): htmx 2's settle pass re-clones
      // style attributes from stale nodes after afterSwap, which clobbers
      // any JS-set inline display. !important + afterSettle survives it.
      el.classList.toggle('cf-hide', !vis);
    });
    const total = stubs.length;
    const shown = stubs.filter(el => !el.classList.contains('cf-hide')).length;
    foot.innerHTML = '';
    foot.classList.toggle('on', shown < total);
    if (shown >= total) return;
    foot.append(`${shown} of ${total} filters shown`);
    const b = document.createElement('button');
    b.className = 'btn bxs'; b.type = 'button';
    b.dataset.cfmore = '';
    b.textContent = 'Show more';
    foot.append(b);
  };
  document.addEventListener('input', ev => {
    if (ev.target?.id !== 'fc-search') return;
    const q = ev.target.value.trim().toLowerCase();
    document.querySelectorAll('#fc-chips .chip').forEach(ch =>
      ch.classList.toggle('cf-hide', !!q && !ch.textContent.toLowerCase().includes(q)));
  });
  document.addEventListener('click', ev => {
    if (!ev.target?.closest?.('[data-cfmore]')) return;
    cfShown += CF_STEP;
    applyColFilterView();
  });
  // Re-apply after swaps (stubs may have been rebuilt). afterSettle is the
  // one that actually sticks: it fires after htmx finishes cloning/attr
  // fixups that would otherwise overwrite our visibility classes.
  const cfReswap = ev => {
    const id = ev.detail.target?.id;
    if (id === 'app' || id === 'col-filters') cfShown = CF_CAP;
    applyColFilterView();
  };
  document.body.addEventListener('htmx:afterSwap', cfReswap);
  document.body.addEventListener('htmx:afterSettle', cfReswap);
  applyColFilterView();

  // The loaded-state Change control opens the existing hidden file input.
  document.addEventListener('click', ev => {
    const opener = ev.target.closest('[data-open-file]');
    if (!opener) return;
    opener.closest('form')?.querySelector('input[type="file"]')?.click();
  });
  document.addEventListener('change', ev => {
    if (ev.target.matches('#fi') && ev.target.files.length) ev.target.form?.requestSubmit();
  });

  // Theme picker — state lives on <html> (see HEAD_JS), persisted in
  // localStorage; popover opens from the gear button. All handlers are
  // delegated so they survive full #app swaps. Open/close is class-based
  // (htmx re-clones inline styles after swaps).
  const closePop = () => {
    const p = document.getElementById('theme-pop');
    if (p) p.classList.remove('open');
    document.getElementById('settings-btn')?.setAttribute('aria-expanded', 'false');
  };
  const syncThemeOpts = () => {
    const t = document.documentElement.dataset.theme;
    document.querySelectorAll('[data-theme-opt]').forEach(o => {
      const on = o.dataset.themeOpt === t;
      o.classList.toggle('on', on);
      o.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  };
  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem('xv-theme', t); } catch (_) {}
    syncThemeOpts();
  }
  document.addEventListener('click', ev => {
    if (ev.target.closest('#settings-btn')) {
      const p = document.getElementById('theme-pop');
      if (p) {
        const was = p.classList.contains('open');
        closePop(); syncThemeOpts();
        if (!was) {
          p.classList.add('open');
          document.getElementById('settings-btn')?.setAttribute('aria-expanded', 'true');
        }
      }
      return;
    }
    const o = ev.target.closest('[data-theme-opt]');
    if (o) { setTheme(o.dataset.themeOpt); closePop(); return; }
    if (!ev.target.closest('#theme-pop')) closePop();
  });
  document.addEventListener('keydown', ev => {
    if (ev.key === 'Escape') { closePop(); return; }
    // The popover rows are focusable; Enter/Space picks one.
    if (ev.key !== 'Enter' && ev.key !== ' ') return;
    const o = ev.target.closest?.('[data-theme-opt]');
    if (!o) return;
    ev.preventDefault();
    setTheme(o.dataset.themeOpt);
    closePop();
  });
  document.body.addEventListener('htmx:afterSwap', syncThemeOpts);
  syncThemeOpts();

  // ── Section accordions ─────────────────────────────────────────────
  // Only deviations from the server's defaults are stored, so the key
  // stays small and a new section gets its default without migration.
  // `toggle` does not bubble → capture phase. Restoring sets `open`
  // programmatically, which fires `toggle` too, hence the flag.
  let sectRestoring = false;
  const readSects = () => {
    try { return JSON.parse(localStorage.getItem('xv-sects') || '{}'); }
    catch (_) { return {}; }
  };
  function syncSects() {
    const saved = readSects();
    sectRestoring = true;
    document.querySelectorAll('.sect[data-sect]').forEach(d => {
      const def = d.dataset.def === '1';
      const want = saved[d.dataset.sect];
      d.open = want === undefined ? def : want === '1';
    });
    sectRestoring = false;
  }
  document.addEventListener('toggle', ev => {
    if (sectRestoring) return;
    // NOT closest(): a nested .fgrp group toggling would otherwise resolve to
    // its ancestor section and store that section's state as a deviation.
    const d = ev.target?.matches?.('.sect[data-sect]') ? ev.target : null;
    if (!d) return;
    const saved = readSects();
    const def = d.dataset.def === '1';
    // Write only the deviation; an equal-to-default value is dropped.
    if (d.open === def) delete saved[d.dataset.sect];
    else saved[d.dataset.sect] = d.open ? '1' : '0';
    try { localStorage.setItem('xv-sects', JSON.stringify(saved)); } catch (_) {}
  }, true);
  // #app swaps and the in-place #saved-view re-render both rebuild
  // sections at their server defaults; afterSettle is the one that sticks.
  syncSects();
  document.body.addEventListener('htmx:afterSettle', syncSects);

  // ── Collapsible panes ──────────────────────────────────────────────
  // The Files rail and the sidebar collapse the same way: state on <html>
  // (see HEAD_JS) and in localStorage, outside #app, so full #app swaps
  // never touch it. Handlers are delegated, like everything else, because
  // #app swaps replace the toggle buttons. Every pane has its toggle in a
  // pane that is always visible, so a collapsed pane is never stuck.
  const PANES = {};
  PANE_KEYS.forEach(p => { PANES[p[0]] = p; });
  const paneOpen = n => document.documentElement.dataset[PANES[n][0]] !== 'collapsed';
  function syncPaneBtns() {
    // [data-pane] buttons live in swapped panes: re-sync aria-expanded after
    // every swap so both inspector toggles tell the truth.
    document.querySelectorAll('[data-pane]').forEach(b => {
      if (PANES[b.dataset.pane])
        b.setAttribute('aria-expanded', paneOpen(b.dataset.pane) ? 'true' : 'false');
    });
  }
  function setPane(n, open) {
    document.documentElement.dataset[PANES[n][0]] = open ? 'open' : 'collapsed';
    try { localStorage.setItem(PANES[n][1], open ? 'open' : 'collapsed'); } catch (_) {}
    syncPaneBtns();
  }
  syncPaneBtns();
  document.body.addEventListener('htmx:afterSwap', syncPaneBtns);
  document.addEventListener('click', ev => {
    const b = ev.target.closest?.('[data-pane]');
    if (!b || !PANES[b.dataset.pane]) return;
    const n = b.dataset.pane;
    setPane(n, !paneOpen(n));
  });
  document.addEventListener('keydown', ev => {
    // ⌘I / Ctrl+I toggles the rail, macOS-style. [ ] cycle open files.
    if (ev.metaKey || ev.ctrlKey) {
      if (ev.key.toLowerCase() !== 'i') return;
      if (ev.target?.matches?.('input,textarea,select')) return;
      ev.preventDefault();
      setPane('inspector', !paneOpen('inspector'));
      return;
    }
    if (ev.key !== '[' && ev.key !== ']') return;
    if (ev.target?.matches?.('input,textarea,select') || !paneOpen('inspector')) return;
    const items = [...document.querySelectorAll('#file-items .fitem')];
    if (!items.length) return;
    const cur = items.findIndex(el => el.classList.contains('on'));
    const next = cur < 0 ? 0 : Math.max(0, Math.min(items.length - 1, cur + (ev.key === ']' ? 1 : -1)));
    ev.preventDefault();
    items[next].click();
  });
  // Arrow navigation through the file list, like the row cards.
  document.addEventListener('keydown', ev => {
    const it = ev.target.closest?.('#file-items .fitem');
    if (!it || (ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown')) return;
    const items = [...document.querySelectorAll('#file-items .fitem')];
    const j = items.indexOf(it) + (ev.key === 'ArrowDown' ? 1 : -1);
    if (j >= 0 && j < items.length) { ev.preventDefault(); items[j].focus(); }
  });

  // Row cards behave like a small keyboard-navigable list.
  document.addEventListener('keydown', ev => {
    const card = ev.target.closest('.rcard');
    if (!card) return;
    if (ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault();
      card.click();
      return;
    }
    if (ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown') return;
    const cards = [...document.querySelectorAll('#main-wrap .rcard')];
    const current = cards.indexOf(card);
    const next = current + (ev.key === 'ArrowDown' ? 1 : -1);
    if (next >= 0 && next < cards.length) {
      ev.preventDefault();
      cards[next].focus();
    }
  });

  // Detail swaps should always start at the top of the pane.
  document.body.addEventListener('htmx:afterSwap', ev => {
    if (ev.detail.target?.id === 'detail') ev.detail.target.scrollTop = 0;
  });

  // Keep copying a value a deliberate, keyboard-accessible action.
  document.addEventListener('click', async ev => {
    const btn = ev.target.closest('[data-copy-value]');
    if (!btn) return;
    ev.preventDefault();
    ev.stopPropagation();
    try {
      await navigator.clipboard.writeText(btn.dataset.copyValue || '');
      const original = btn.textContent;
      btn.textContent = 'Copied';
      setTimeout(() => { btn.textContent = original; }, 900);
    } catch (_) {
      btn.textContent = 'Copy failed';
    }
  });

  // Loading indicator
  const overlay = document.createElement('div');
  overlay.className = 'loading-overlay';
  overlay.innerHTML = '<div class="loading-spinner" role="status" aria-label="Loading"></div>';
  document.body.appendChild(overlay);
  
  // Only heavyweight requests (upload, sheet switch, close) deserve a modal
  // overlay; debounced search/filter requests would make it strobe and block
  // typing.
  const isHeavy = elt => !!elt?.closest?.('#upload-form, .stabs, [hx-post="/close"], .fitem, .fitem-close');
  // The afterRequest cleanup must hang off the REQUESTING ELEMENT, not body:
  // these requests outerHTML-swap #app, so by the time htmx fires afterRequest
  // the element is detached and its event never bubbles to document. A
  // body-level listener misses it and the click-blocking overlay sticks
  // forever — the classic "app became non-responsive after upload" freeze.
  document.body.addEventListener('htmx:beforeRequest', ev => {
    const elt = ev.detail.elt;
    if (!isHeavy(elt)) return;
    overlay.classList.add('active');
    elt.addEventListener('htmx:afterRequest',
      () => overlay.classList.remove('active'), { once: true });
  });

  // ── Panel resize ─────────────────────────────────────────────────────
  // Delegated like everything else, and panels are looked up FRESH at drag
  // time — full #app swaps replace them, so cached references go stale.
  // Only the panes on the handle's LEFT get an explicit flex-basis; the
  // detail pane (#pnl-right, flex:1) always absorbs the difference, so its
  // width is never stored and stays right after a window resize.
  let drag = null;
  const panels = () => ({
    left: document.getElementById('pnl-left'),
    mid: document.getElementById('pnl-mid'),
    right: document.getElementById('pnl-right'),
    rail: document.getElementById('pnl-insp'),
  });
  const MINW = 240;  // .pnl{min-width}

  // #app re-renders the server's default widths, so the user's widths are
  // re-applied after every settle.
  const readPanes = () => {
    try { return JSON.parse(localStorage.getItem('xv-panes') || '{}'); }
    catch (_) { return {}; }
  };
  function syncPanes() {
    const w = readPanes();
    const p = panels();
    for (const k of ['left', 'mid', 'rail']) {
      if (p[k] && w[k]) p[k].style.flex = `0 0 ${w[k]}px`;
    }
  }
  document.body.addEventListener('htmx:afterSettle', syncPanes);
  syncPanes();

  document.addEventListener('mousedown', ev => {
    const h = ev.target?.closest?.('#rh1, #rh2, #rp-insp');
    if (!h) return;
    const p = panels();
    if (!p.left || !p.mid || !p.right) return;
    if (h.id === 'rp-insp' && !p.rail) return;
    drag = { h, x: ev.clientX,
      lw: p.left.offsetWidth, mw: p.mid.offsetWidth, rw: p.right.offsetWidth,
      iw: p.rail ? p.rail.offsetWidth : 0 };
    h.classList.add('drag');
    document.body.style.cursor = 'col-resize';
    ev.preventDefault();
  });

  document.addEventListener('mousemove', ev => {
    if (!drag) return;
    const p = panels();
    const dx = ev.clientX - drag.x;
    if (drag.h.id === 'rh1') {
      // Drag right → left wider; the middle pane absorbs the delta so the
      // total width stays constant.
      const nw = Math.max(MINW, Math.min(drag.lw + drag.mw - MINW, drag.lw + dx));
      p.left.style.flex = `0 0 ${nw}px`;
      p.mid.style.flex = `0 0 ${drag.lw + drag.mw - nw}px`;
    } else if (drag.h.id === 'rh2') {
      // rh2 sits at the middle pane's right edge: dragging right widens the
      // middle pane and the detail pane (flex:1) gives up the same amount.
      const nw = Math.max(MINW, Math.min(drag.mw + drag.rw - MINW, drag.mw + dx));
      p.mid.style.flex = `0 0 ${nw}px`;
    } else {
      // rp-insp sits at the rail's LEFT edge: dragging right must SHRINK the
      // rail, and the detail pane absorbs it.
      const nw = Math.max(MINW, Math.min(drag.iw + drag.rw - MINW, drag.iw - dx));
      p.rail.style.flex = `0 0 ${nw}px`;
    }
  });

  document.addEventListener('mouseup', () => {
    if (!drag) return;
    drag.h.classList.remove('drag');
    document.body.style.cursor = '';
    drag = null;
    const p = panels();
    const w = {
      left: p.left?.offsetWidth, mid: p.mid?.offsetWidth,
      // A collapsed rail has offsetWidth 0 — keep the real stored width
      // instead of overwriting it with a number no drag produced.
      rail: p.rail?.offsetWidth || readPanes().rail,
    };
    try { localStorage.setItem('xv-panes', JSON.stringify(w)); } catch (_) {}
  });

  // ── Chip-box vertical resize ───────────────────────────────────────
  // Drag handle under tall .fchips scroll boxes; sets an inline height
  // (survives until the section re-renders; the tall default returns).
  let vdrag = null;
  document.addEventListener('mousedown', ev => {
    const h = ev.target?.closest?.('.fchips-h');
    if (!h) return;
    const box = h.previousElementSibling;
    if (!box?.classList.contains('fchips')) return;
    vdrag = { box, h, y: ev.clientY, h0: box.offsetHeight };
    h.classList.add('drag');
    document.body.style.cursor = 'row-resize';
    ev.preventDefault();
  });
  // shortcut: the height is inline style on the chips box, so a re-render of a
  // picker (Apply, Fields A-Z) resets a dragged box to its 180px default.
  // Upgrade by storing it in localStorage like the other pane/section state.
  document.addEventListener('mousemove', ev => {
    if (!vdrag) return;
    const max = Math.round(window.innerHeight * 0.6);
    vdrag.box.style.height =
      `${Math.max(48, Math.min(max, vdrag.h0 + ev.clientY - vdrag.y))}px`;
  });
  document.addEventListener('mouseup', () => {
    if (vdrag) {
      vdrag.h.classList.remove('drag');
      document.body.style.cursor = '';
      vdrag = null;
    }
  });
});
"""

# ═══════════════════════════════════════════════════════════════════════════
# App + State
# ═══════════════════════════════════════════════════════════════════════════

# Runs before first paint so the stored theme and the stored collapsed panes
# never flash the wrong layout. PANE_KEYS (attribute, localStorage key) is the
# one pane table; the body script below reads the same global.
HEAD_JS = ("var PANE_KEYS=[['inspector','xv-inspector'],['left','xv-leftbar']];"
           "try{var ok=['dark','light','frost','midnight'];"
           "var t=localStorage.getItem('xv-theme');"
           # No stored choice: follow the OS, so the first paint is the
           # product's own palette for that setting (Ink/Paper), not a theme
           # nobody picked. A choice in the popover always wins.
           "if(ok.indexOf(t)<0)t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';"
           "document.documentElement.setAttribute('data-theme',t);"
           "PANE_KEYS.forEach(function(p){"
           "document.documentElement.setAttribute('data-'+p[0],"
           "localStorage.getItem(p[1])==='collapsed'?'collapsed':'open');});}catch(e){"
           # matchMedia or storage unavailable: :root is already Ink.
           "document.documentElement.setAttribute('data-theme','dark');"
           "PANE_KEYS.forEach(function(p){"
           "document.documentElement.setAttribute('data-'+p[0],'open');})}")

# htmx vendored (was fasthtml's htmxsrc → jsdelivr CDN): no runtime
# third-party script fetch; version pinned to 2.0.7 in static/htmx.min.js.
app = FastHTML(
    hdrs=(Script(HEAD_JS), Style(CSS), Script(src="/vendor/htmx.min.js"), Script(JS)),
    default_hdrs=False,
)
app.mount("/vendor", StaticFiles(directory=Path(__file__).resolve().parent / "static"))
rt = app.route

from urllib.parse import urlsplit  # noqa: E402
from starlette.datastructures import Headers, MutableHeaders  # noqa: E402
from starlette.responses import RedirectResponse, Response  # noqa: E402

# ── Local-tool hardening ──────────────────────────────────────────────────
# The app has no auth by design (personal tool on 127.0.0.1). These two
# middlewares close the realistic holes for that deployment: a random web
# page CSRF-ing the state-changing POSTs, and DNS rebinding turning a
# same-origin-looking attacker into a reader of the open spreadsheet.
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

def _host_name(h):
    """Strip port from a Host header value; handles [::1]:8766."""
    if h.startswith("["):
        return h[1:h.index("]")] if "]" in h else h[1:]
    return h.rsplit(":", 1)[0] if ":" in h else h

def _host_ok(h):
    name = _host_name(h or "")
    # Loopback names always fine; test doubles like starlette's "testserver"
    # (dotless) fine; ONLY dotted external names (rebinding candidates) fail.
    return name in _LOOPBACK_HOSTS or "." not in name

class HostCsrfGuard:
    """Pure ASGI middleware (FastHTML exposes add_middleware, not the
    Starlette decorator). Rejects dotted external Host headers — the DNS
    rebinding candidate — and state-changing requests carrying a foreign
    Origin. Origin-less requests (curl, tests) pass: only browsers send
    Origin, and a browser WITH a foreign Origin is proof of cross-site."""

    def __init__(self, inner_app):
        self.inner = inner_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        if not _host_ok(host):
            return await Response("Forbidden", status_code=403)(scope, receive, send)
        if scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            origin = headers.get("origin")
            if origin:
                netloc = urlsplit(origin).netloc
                if netloc and netloc != host:
                    return await Response("Forbidden", status_code=403)(scope, receive, send)
        return await self.inner(scope, receive, send)

_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
        "connect-src 'self'; form-action 'self'; base-uri 'self'; "
        "object-src 'none'; frame-ancestors 'none'")

_SECURITY_HEADERS = {
    "Content-Security-Policy": _CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}

class SecurityHeaders:
    """Pure ASGI middleware adding security headers to every response."""

    def __init__(self, inner_app):
        self.inner = inner_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(raw=message["headers"])
                for k, v in _SECURITY_HEADERS.items():
                    h[k] = v
                message = {**message, "headers": h.raw}
            await send(message)

        return await self.inner(scope, receive, send_wrapper)

# Added first ⇒ innermost, so even 403s get security headers (headers wrap).
app.add_middleware(HostCsrfGuard)
app.add_middleware(SecurityHeaders)

# Multiple files can be open at once. FILES is an ordered registry of
# per-file states; S is an ALIAS to the ACTIVE file's state, so every
# existing S[...] site keeps working untouched. Only activate/reset_state
# rebind S — routes never write S = ... inline.
MAX_FILES = 8  # in-memory cap: 8 pandas DataFrames at a time

def new_state(**kw):
    st = dict(
        id=uuid.uuid4().hex[:8],
        df=None, all_dfs={}, sheets=[], sheet="",
        filename="", cols=[], tc="", sc="",
        dc=[], fc=[], flt={}, ft={}, search="", sel=None, error=None,
        view_restored=False, sort="", sort_dir="asc", dc_az=False, dates=[],
    )
    st.update(kw)
    return st

FILES = {}   # id -> state, insertion-ordered
ACTIVE = ""  # id of the file the workspace is showing
S = new_state()

def open_files():
    return [st for st in FILES.values() if st["df"] is not None]

def ensure_registered():
    """Surface a directly-seeded state (e.g. in tests) in the registry so
    the inspector and per-file close know about it."""
    global ACTIVE
    if S["df"] is not None and S["id"] not in FILES:
        FILES[S["id"]] = S
        ACTIVE = S["id"]

def activate(fid):
    global S, ACTIVE
    st = FILES.get(fid)
    if st is None:
        return False
    S, ACTIVE = st, fid
    return True

def reset_state():
    global S, ACTIVE
    FILES.clear()
    ACTIVE = ""
    S = new_state()

TH = 50  # unique values <= this → multi-select chips
MAX_ROWS = 500  # cap rows rendered to browser (DOM weight)
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
DC_DEFAULT = 10  # detail columns auto-selected on load; user can add more
# Shared by layout() and every #col-filters rebuild (OOB/swap), or the
# rebuilt pane loses its flex sizing.
FILTERS_STYLE = "overflow-y:auto;flex:1;"
FC_DEFAULT = 10  # filterable columns auto-selected on load; user picks via picker
# Per-file/sheet saved views (explicit Save, auto-restore on upload/sheet).
# Module constant so tests can redirect it. Structure:
#   { filename: { sheet: {tc,sc,dc,fc,flt,ft,search,sort,sort_dir,dc_az,dates,saved_at} } }
# Filename is only ever a JSON dict key, never a filesystem path.
VIEWS_FILE = Path(__file__).resolve().parent / "saved_views.json"


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════

def load_views():
    try:
        with open(VIEWS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def save_views(views):  # atomic: tmp + rename
    tmp = VIEWS_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(views, f, ensure_ascii=False, indent=1)
    tmp.replace(VIEWS_FILE)

def saved_view_for(fn, sheet):
    return load_views().get(fn, {}).get(sheet)

def current_view():
    return {"tc": S["tc"], "sc": S["sc"], "dc": list(S["dc"]), "fc": list(S["fc"]),
            "flt": {c: sorted(v) for c, v in S["flt"].items()},
            "ft": dict(S["ft"]), "search": S["search"],
            "sort": S["sort"], "sort_dir": S["sort_dir"], "dc_az": S["dc_az"],
            "dates": list(S["dates"]),
            "saved_at": time.strftime("%Y-%m-%d %H:%M")}

def apply_view(view, st=None):
    """Restore a saved view into a state (the active one by default),
    validated against the sheet's real columns: stale column names are
    dropped, bad tc/sc fall back."""
    st = S if st is None else st
    cols = st["cols"]
    st["tc"] = view.get("tc") if view.get("tc") in cols else (cols[0] if cols else "")
    sc = view.get("sc", "")
    st["sc"] = sc if (not sc or sc in cols) else ""
    # "in view" distinguishes an intentionally emptied dc/fc from no key.
    st["dc"] = [c for c in view.get("dc", cols) if c in cols] if "dc" in view else cols[:DC_DEFAULT]
    st["fc"] = [c for c in view.get("fc", cols) if c in cols] if "fc" in view else cols[:FC_DEFAULT]
    st["flt"] = {c: {unmangle(v) for v in vals}
                 for c, vals in (view.get("flt") or {}).items() if c in st["fc"]}
    st["ft"] = {c: str(t) for c, t in (view.get("ft") or {}).items() if c in st["fc"] and t}
    st["search"] = str(view.get("search") or "")
    # Views saved before sorting existed have no sort/dc_az keys: fall back to
    # the defaults, and a sort naming a column this sheet lacks is dropped.
    s = view.get("sort")
    st["sort"] = s if s and s in cols else ""
    st["sort_dir"] = view.get("sort_dir") if view.get("sort_dir") in ("asc", "desc") else "asc"
    st["dc_az"] = bool(view.get("dc_az", False))
    # Views saved before dates existed have no dates key: keep what this sheet
    # detected. An explicit key means the user's own correction, so it wins.
    if "dates" in view:
        st["dates"] = [c for c in (view.get("dates") or []) if c in cols]
    st["sel"] = None

_XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

def export_cols():
    """Column order for export: title, sub, then detail columns (deduped)."""
    out = []
    for c in (S["tc"], S["sc"], *S["dc"]):
        if c in S["cols"] and c not in out:
            out.append(c)
    return out or S["cols"]

def export_filename(fmt):
    stem = Path(S["filename"]).stem
    base = f"{stem}_{S['sheet']}" if S["sheet"] else stem
    base = re.sub(r"[^\w. -]+", "_", base).strip() or "export"
    return f"{base}.{fmt}"

def export_response(fmt):
    """Current view (filtered rows, view columns) as a downloadable CSV/XLSX."""
    f = filt()[export_cols()]
    if fmt == "csv":
        # utf-8-sig BOM so Excel opens UTF-8 CSVs directly.
        body, media = f.to_csv(index=False).encode("utf-8-sig"), "text/csv"
    else:
        buf = BytesIO()
        f.to_excel(buf, index=False, engine="openpyxl")
        body, media = buf.getvalue(), _XLSX_MIME
    cd = f"attachment; filename*=UTF-8''{quote(export_filename(fmt))}"
    return Response(body, media_type=media, headers={"Content-Disposition": cd})

def sv(v, date=False):
    """Cell text. `date` renders the value through the same formatter the
    filter chips and search use, so what you read is what you can match."""
    if pd.isna(v):
        return ""
    return date_fmt(v) if date else str(v)

def unmangle(v):
    """Undo the newline rewrite every browser applies to submitted form data.
    The urlencoded serializer normalizes LF to CRLF in entry NAMES and VALUES
    alike, so a real multi-line column name ("Legacy\\nSCF #") or a multi-line
    cell value arrives as CRLF and must be normalized back."""
    return str(v).replace("\r\n", "\n")

def form_cols(form, key):
    """Checkbox values for column pickers, matched back to S["cols"]."""
    out = []
    for v in form.getlist(key):
        v = unmangle(v)
        if v in S["cols"] and v not in out:
            out.append(v)
    return out

def normalize_df(df):
    """Give every loaded sheet a stable, unique row id for the session."""
    return df.reset_index(drop=True)

# Three date components with a dash or a slash, optional time: "2026-12-08",
# "3/1/2026", "2026-12-08 14:30". One component ("2024", "1001") is never a
# date, and the day part rules out "2024-13" too. Every alternative is
# anchored at both ends, so Series.str.match is a full match.
_DATE_RE = re.compile(r"^\d{1,4}[-/]\d{1,2}[-/]\d{1,4}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$|"
                      r"^\d{1,4}[-/]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$")

def looks_date(series, cap=200):
    """A column is a date column when Excel already made it one, or when every
    non-blank value in the first `cap` rows looks like a date and parses as
    one. `cap` keeps a 400-column sheet cheap: recognition is a hint, and the
    Date columns section is where the user corrects it."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return False
    vals = series.dropna().head(cap).astype(str)
    if vals.empty or not all(_DATE_RE.match(v) for v in vals):
        return False
    # format="mixed" is required: a column holding both "2026-12-08" and
    # "2026-12-08 14:30" raises "unconverted data remains" without it.
    return not pd.to_datetime(vals, format="mixed", errors="coerce").isna().any()

def date_cols(df):
    return [c for c in df.columns if looks_date(df[c])]

def date_text(series):
    """One column as canonical date text: YYYY-MM-DD, or YYYY-MM-DD HH:MM:SS
    when the value carries a time. Values that do not look like a date keep
    their own text, so a manual Date-columns flag can never mangle a column.

    This is the single rendering shared by the filter chips, filt()'s
    comparisons, search and the Detail pane — chips and comparison used to
    disagree ("2026-12-08 00:00:00" vs "2026-12-08"), so a date column's chips
    matched nothing."""
    s = series.astype(str)
    d = pd.to_datetime(s.where(s.str.match(_DATE_RE.pattern)),
                       format="mixed", errors="coerce")
    day = d.dt.strftime("%Y-%m-%d")
    stamp = d.dt.strftime("%Y-%m-%d %H:%M:%S")
    v = day.where(d.dt.normalize() == d, stamp)
    return s.where(d.isna(), v)

def date_fmt(v):
    """date_text for a single cell (Detail pane, card title/subtitle)."""
    if pd.isna(v):
        return ""
    s = str(v)
    d = (pd.to_datetime(s, format="mixed", errors="coerce")
         if _DATE_RE.match(s) else pd.NaT)
    if pd.isna(d):
        return s
    return d.strftime("%Y-%m-%d" if d.normalize() == d else "%Y-%m-%d %H:%M:%S")

def load_state(filename, data):
    """Parse one upload into a fresh file state. Returns (state, None) or
    (None, error_message) — it never touches FILES/S, so a rejected batch
    can never half-load. Saved view for filename+sheet is applied if one
    exists."""
    ext = Path(filename).suffix.lower()
    if ext not in (".csv", ".xls", ".xlsx"):
        return None, "Unsupported file type — upload .xlsx, .xls, or .csv"
    if len(data) > MAX_FILE_SIZE:
        return None, f"File too large — the limit is {MAX_FILE_SIZE // (1024 * 1024)} MB"
    try:
        if ext == ".csv":
            all_dfs = {"Sheet1": normalize_df(pd.read_csv(BytesIO(data)))}
        else:
            # sheet_name=None parses the workbook ONCE and returns every
            # sheet — twice as fast as ExcelFile + per-sheet read_excel.
            all_dfs = {s: normalize_df(d)
                      for s, d in pd.read_excel(BytesIO(data), sheet_name=None).items()}
    except Exception as e:
        return None, f"Could not read the file — {e}"
    if not all_dfs:
        return None, "The file has no sheets to read"
    st = new_state(filename=filename, all_dfs=all_dfs, sheets=list(all_dfs))
    st["sheet"] = st["sheets"][0]
    st["df"] = st["all_dfs"][st["sheet"]]
    st["cols"] = list(st["df"].columns)
    st["dates"] = date_cols(st["df"])
    st["tc"] = st["cols"][0] if st["cols"] else ""
    st["sc"] = st["cols"][1] if len(st["cols"]) > 1 else ""
    st["dc"] = st["cols"][:DC_DEFAULT]
    st["fc"] = st["cols"][:FC_DEFAULT]
    v = saved_view_for(st["filename"], st["sheet"])
    if v:
        apply_view(v, st)
        st["view_restored"] = True
    return st, None

def sync_selection(frame):
    if S["sel"] is not None and S["sel"] not in frame.index:
        S["sel"] = None

def filt():
    if S["df"] is None:
        return pd.DataFrame()
    r = S["df"]

    # A date column is compared through its canonical text, so the chips, the
    # text filter and search all match what the user sees. Memoized, and only
    # for columns a condition actually reads, so an unfiltered view pays
    # nothing for recognition.
    texts = {}

    def shown(col):
        t = texts.get(col)
        if t is None:
            t = texts[col] = (date_text(r[col]) if col in S["dates"]
                              else r[col].astype(str))
        return t

    mask = pd.Series(True, index=r.index)
    q = S["search"].strip().lower()
    if q:
        search_mask = pd.Series(False, index=r.index)
        for c in r.columns:
            search_mask |= shown(c).str.lower().str.contains(q, na=False, regex=False)
        mask &= search_mask
    for col, vals in S["flt"].items():
        if col in r.columns and vals:
            sel = {unmangle(v) for v in vals}
            hit = shown(col).isin(sel)
            # Blank rows are unmatchable through astype(str) (NaN → "nan"
            # only exists after the mask is built), so the sentinel chip has
            # to test the real thing. isna() covers NaT for dates too.
            if BLANK in sel:
                hit |= r[col].isna()
            mask &= hit
    for col, txt in S["ft"].items():
        if col in r.columns and txt:
            mask &= shown(col).str.lower().str.contains(txt.lower(), na=False, regex=False)
    r = r.loc[mask]
    # Sort the filtered rows, not the cards: one change here reaches the card
    # list, both counts and the exports. kind="stable" keeps sheet order for
    # ties; na_position stays "last" in both directions so blanks never jump
    # to the top under Z → A.
    if S["sort"] in r.columns:
        # A date column sorts by date, not by string, so "1/2/2026" comes
        # after "10/1/2025". Unparseable values become NaT under the key and
        # land last, which is where blanks already go.
        key = ((lambda s: pd.to_datetime(s, format="mixed", errors="coerce"))
               if S["sort"] in S["dates"] else None)
        r = r.sort_values(by=S["sort"], ascending=S["sort_dir"] != "desc",
                          kind="stable", na_position="last", key=key)
    return r


# ═══════════════════════════════════════════════════════════════════════════
# Components
# ═══════════════════════════════════════════════════════════════════════════

# Sections open by default. The four that are pure configuration — which
# sheet, which columns, which filters — start shut so the sidebar fits;
# the user's own toggles are remembered in localStorage['xv-sects'].
OPEN_BY_DEFAULT = {"File", "Title column", "Subtitle column", "Search", "Sort",
                   "Saved view", "Export"}


def sect(lbl, *ch, n=None):
    """A sidebar section as a disclosure. `data-sect` is the label, unique
    across the sidebar, and doubles as the localStorage key for open state.
    `n` is the quiet right-aligned count that keeps the header informative
    while the section is shut."""
    return Details(
        Summary(Span(lbl, cls="slbl"),
                *( [Span(n, cls="sect-n")] if n else [] ),
                icon("chev", 16, cls="sect-chev")),
        Div(*ch, cls="sect-b"),
        cls="sect", data_sect=lbl,
        **({"data_def": "1"} if lbl in OPEN_BY_DEFAULT else {}),
        **({"open": True} if lbl in OPEN_BY_DEFAULT else {}))


# ── Icons ─────────────────────────────────────────────────────────────────
# lucide (MIT), built from the same SVG elements the old gear icon used:
# one box (20px), one stroke (1.5), colour from the text role.
def _svg(*children, size):
    return Svg(*children, viewBox="0 0 24 24", width=str(size), height=str(size),
               fill="none", stroke="currentColor", stroke_width="1.5",
               stroke_linecap="round", stroke_linejoin="round", aria_hidden="true")

def _file(size):
    # lucide "file"
    return _svg(SvgPath(d="M14 3v4a1 1 0 0 0 1 1h4"),
                SvgPath(d="M17 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v11a2 2 0 0 1-2 2Z"),
                size=size)

def _upload(size):
    # lucide "upload"
    return _svg(SvgPath(d="M12 15V4"), SvgPath(d="m7 9 5-5 5 5"),
                SvgPath(d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"), size=size)

def _alert(size):
    # lucide "alert-triangle"
    return _svg(SvgPath(d="M10.3 3.9 2.4 17a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3"
                        "L13.7 3.9a2 2 0 0 0-3.4 0Z"),
                SvgPath(d="M12 9v4"), SvgPath(d="M12 17h.01"), size=size)

def _table(size):
    # lucide "table"
    return _svg(SvgPath(d="M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6"
                        "a2 2 0 0 1 2-2Z"),
                SvgPath(d="M3 10h18"), SvgPath(d="M9 10v10"), size=size)

def _x(size):
    # lucide "x"
    return _svg(SvgPath(d="M18 6 6 18"), SvgPath(d="m6 6 12 12"), size=size)

def _panel(size):
    # lucide "panel-right"
    return _svg(SvgPath(d="M14 3v18"),
                SvgPath(d="M2 3h20v18H2z"), size=size)

def _settings(size):
    # lucide "settings"
    return _svg(
        Circle(cx="12", cy="12", r="3"),
        SvgPath(d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0"
                  "l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2"
                  " 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06"
                  "a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65"
                  " 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9"
                  "a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06"
                  "a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2"
                  " 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83"
                  " 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1"
                  "H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1Z"),
        size=size)

def _chev(size):
    # lucide "chevron-right" — rotates 90deg when its section is open
    return _svg(SvgPath(d="m9 6 6 6-6 6"), size=size)

_ICONS = {"file": _file, "upload": _upload, "alert": _alert,
          "table": _table, "settings": _settings, "x": _x, "panel": _panel,
          "chev": _chev}

def icon(name, size=20, cls=""):
    el = _ICONS[name](size)
    if cls: el.attrs["class"] = cls
    return el

def upload():
    loaded = S["filename"] != ""
    error = S.get("error", "")
    if error:
        buttons = [Button("Upload another", hx_post="/close", hx_target="#app", hx_swap="outerHTML",
                          cls="btn bxs bp")]
        if S["df"] is not None:
            # A good file is still loaded — let the user dismiss the error
            # without wiping it.
            buttons.insert(0, Button("Keep current file", hx_post="/clear-error", hx_target="#app",
                                     hx_swap="outerHTML", cls="btn bxs"))
        return sect("File", Div(
            Div(icon("alert"), cls="dz-ic err"),
            P(error, cls="dz-f err"),
            Div(*buttons, cls="dz-actions"),
            cls="dz static",
        ))
    if loaded:
        return sect("File", Div(
            Div(icon("file"), cls="dz-ic"),
            P(S["filename"], cls="dz-f"),
            Form(
                Input(type="file", name="file", accept=".xlsx,.xls,.csv", id="fi", hidden=True, multiple=True),
                Div(
                    Button("Open another", type="button", data_open_file="true", cls="btn bxs"),
                    Button("Close all" if len(open_files()) > 1 else "Close",
                           hx_post="/close", hx_target="#app", hx_swap="outerHTML", cls="btn bxs bc"),
                    cls="dz-actions",
                ),
                hx_post="/upload", hx_target="#app", hx_swap="outerHTML", hx_include="#fi",
                hx_encoding="multipart/form-data", id="upload-form",
            ),
            cls="dz static",
        ))
    return sect("File",
        Div(Div(icon("upload", 20), cls="dz-ic"),
            P("Drop an Excel or CSV file, or click to choose", cls="dz-t"),
            cls="dz", id="dropzone"),
        Form(
            Input(type="file", name="file", accept=".xlsx,.xls,.csv", id="fi", hidden=True, multiple=True),
            Button("Upload", type="submit", cls="btn bp wf mt8"),
            hx_post="/upload", hx_target="#app", hx_swap="outerHTML", hx_include="#fi",
            hx_encoding="multipart/form-data", id="upload-form",
        ),
    )

def sheets():
    if not S["sheets"]: return Div()
    return sect("Sheet", Div(
        *(Button(n, cls=f"stab{' on' if n==S['sheet'] else ''}",
                 hx_post="/sheet", hx_target="#app", hx_swap="outerHTML",
                 name="s", value=n) for n in S["sheets"]),
        cls="stabs"
    ))

def file_items():
    """Inspector rows: one per open file — switch, close, meta."""
    ensure_registered()
    items = []
    for st in list(FILES.values()):
        if st["df"] is None:
            continue
        n = len(st["df"])
        badges = []
        if st["search"]:
            badges.append(Span(f"search: {st['search']}", cls="fitem-badge"))
        nf = len(st["flt"]) + len(st["ft"])
        if nf:
            badges.append(Span(f"{nf} filter{'s' if nf != 1 else ''}", cls="fitem-badge"))
        on = st["id"] == ACTIVE
        meta = f"{st['sheet']} · {n} row{'s' if n != 1 else ''}"
        # Two sibling buttons: nesting the close inside the switch button
        # would make one click fire both htmx actions.
        items.append(Div(
            Button(icon("file", 16),
                   Div(Span(st["filename"], cls="fitem-name"),
                       Span(meta, cls="fitem-meta"),
                       *( [Div(*badges, cls="fitem-badges")] if badges else [] ),
                       cls="fitem-text"),
                   cls=f"fitem{' on' if on else ''}",
                   hx_post=f"/file/{st['id']}", hx_target="#app", hx_swap="outerHTML",
                   aria_current="true" if on else "false",
                   aria_label=f"Open {st['filename']} — {st['sheet']}, {n} rows"),
            Button(icon("x", 16), type="button", cls="fitem-close",
                   hx_post=f"/file/{st['id']}/close", hx_target="#app", hx_swap="outerHTML",
                   aria_label=f"Close {st['filename']}"),
            cls="frow"))
    if not items:
        items.append(Div("No files open", cls="empty"))
    return items

def title_pick():
    if not S["cols"]: return Div()
    return sect("Title column",
        Select(*(Option(c, value=c, selected=(c==S["tc"])) for c in S["cols"]),
               name="tc", hx_post="/cfg", hx_target="#main-wrap", hx_swap="outerHTML", hx_trigger="change"))

def sub_pick():
    if not S["cols"]: return Div()
    return sect("Subtitle column",
        Select(Option("\u2014 none \u2014", value=""),
               *(Option(c, value=c, selected=(c==S["sc"])) for c in S["cols"]),
               name="sc", hx_post="/cfg", hx_target="#main-wrap", hx_swap="outerHTML", hx_trigger="change"))

def sort_pick():
    """Order the row cards by one column. Applies to the whole filtered list
    before the MAX_ROWS cap, so the 500 cards shown are the sorted head."""
    if not S["cols"]: return Div()
    picks = dict(hx_post="/cfg", hx_target="#main-wrap", hx_swap="outerHTML",
                 hx_trigger="change")
    return sect("Sort",
        Select(Option("— none —", value=""),
               *(Option(c, value=c, selected=(c == S["sort"])) for c in S["cols"]),
               name="sort", **picks),
        Select(Option("A → Z", value="asc", selected=(S["sort_dir"] != "desc")),
               Option("Z → A", value="desc", selected=(S["sort_dir"] == "desc")),
               name="sort_dir", **picks))

def search_box():
    if S["df"] is None:
        return Div()
    return Form(
        sect("Search", Input(type="search", name="search",
            placeholder="Search all columns", value=S["search"],
            hx_post="/apply", hx_target="#main-wrap", hx_swap="outerHTML",
            hx_trigger="input changed delay:200ms")),
        id="filter-form", hx_post="/apply", hx_target="#main-wrap", hx_swap="outerHTML",
    )

def _chip_picker(title, key, box_id, hx_post, hx_target, swap=None, with_search=False,
                 oob=False, az_toggle=False):
    """Detail/Filter columns picker: chips + All/Clear + Apply. One
    implementation, two call sites — they only differ in target and search.
    `oob` marks the box as an out-of-band fragment, so an endpoint that only
    swaps the pane or the filter groups can still refresh this section's
    header count. `az_toggle` adds the Detail-fields A-Z button (detail
    picker only)."""
    chosen = S.get(key, [])
    chips = [Label(Input(type="checkbox", name=key, value=c, checked=(c in chosen)),
                   c, cls=f"chip{' on' if c in chosen else ''}", title=c) for c in S["cols"]]
    tall = len(S["cols"]) > 12
    search = [Input(type="search", id="fc-search", placeholder="Search columns",
                    autocomplete="off", aria_label="Search columns", cls="mb4")] \
        if with_search else []
    az = [Button("Fields A-Z", cls=f"btn bxs{' on' if S['dc_az'] else ''}",
                 type="button", hx_post="/cfg/detail-az", hx_target="#detail",
                 aria_pressed="true" if S["dc_az"] else "false")] \
        if az_toggle else []
    # Header count survives the section being shut: it is the state.
    return Div(sect(title,
        *search,
        Form(
            Div(
                Button("All", cls="btn bxs", data_sel="", type="button"),
                Button("Clear", cls="btn bxs", data_clear="", type="button"),
                *az,
                cls="sect-actions",
            ),
            Div(*chips, cls=f"fchips{' tall' if tall else ''}", id=f"{key}-chips"),
            *( [Div(cls="fchips-h")] if tall else [] ),
            Input(type="hidden", name=f"{key}_present", value="1"),
            Button("Apply", cls="btn wf mt6"),
            hx_post=hx_post, hx_target=hx_target,
            **({"hx_swap": swap} if swap else {}),
        ),
        n=f"{len(chosen)} of {len(S['cols'])}",
    ), id=box_id, **({"hx_swap_oob": "true"} if oob else {}))

def detail_pick(oob=False):
    if not S["cols"]: return Div(id="detail-pick", **({"hx_swap_oob": "true"} if oob else {}))
    # No swap given: htmx defaults to innerHTML, as the detail endpoint
    # expects (its response is the pane's contents).
    return _chip_picker("Detail columns", "dc", "detail-pick",
                        "/cfg/detail-cols", "#detail", oob=oob, az_toggle=True)

def filter_pick(oob=False):
    """Filter columns picker; #fc-search narrows its chips client-side."""
    if S["df"] is None or not S["cols"]:
        return Div(id="filter-pick", **({"hx_swap_oob": "true"} if oob else {}))
    return _chip_picker("Filter columns", "fc", "filter-pick",
                        "/cfg/filter-cols", "#col-filters",
                        swap="outerHTML", with_search=True, oob=oob)

def date_pick(oob=False):
    """Which columns count as dates. Auto-detected on load; this is where the
    user corrects it. Only read paths change — the DataFrame keeps its values,
    so exports stay exactly as the file had them."""
    if S["df"] is None or not S["cols"]:
        return Div(id="date-pick", **({"hx_swap_oob": "true"} if oob else {}))
    return _chip_picker("Date columns", "dates", "date-pick",
                        "/cfg/date-cols", "#main-wrap", swap="outerHTML", oob=oob)

def saved_view_section():
    """Save/Update/Forget the view for the CURRENT file+sheet; the endpoints
    re-render this section in place (outerHTML swap on #saved-view)."""
    if S["df"] is None: return Div(id="saved-view")
    saved = (load_views().get(S["filename"]) or {}).get(S["sheet"])
    if saved:
        content = [
            Span(f"Saved {saved.get('saved_at', '')}", cls="sig-dim"),
            Button("Update", hx_post="/view/save", hx_target="#saved-view",
                   hx_swap="outerHTML", cls="btn bxs"),
            Button("Forget", hx_post="/view/forget", hx_target="#saved-view",
                   hx_swap="outerHTML", cls="btn bxs bc"),
        ]
    else:
        content = [Button("Save view", hx_post="/view/save", hx_target="#saved-view",
                          hx_swap="outerHTML", cls="btn bxs")]
    if S.get("view_restored"):
        content.insert(0, Div("Saved view restored", cls="restored"))
    return Div(sect("Saved view",
        Div(*content, cls="sect-actions"),
        P(S["filename"] + (f" · {S['sheet']}" if S["sheet"] else ""), cls="mono-meta"),
    ), id="saved-view")

def export_section():
    """Download the current view (filtered rows, view columns) as CSV/Excel."""
    if S["df"] is None: return Div(id="export-sec")
    n = len(filt())
    return Div(sect("Export",
        Div(A("CSV", href="/export/csv", cls="btn bxs"),
            A("Excel", href="/export/xlsx", cls="btn bxs"),
            cls="sect-actions"),
        P(f"{n} filtered row{'s' if n != 1 else ''}", id="export-count", cls="mono-meta"),
    ), id="export-sec")

# ═══════════════════════════════════════════════════════════════════════════
# Filter groups (sidebar)
# Wide sheets made the sidebar non-responsive: eagerly rendering a group per
# column meant 400+ groups and thousands of checkboxes shipped in every #app
# swap. Sidebar now renders cheap collapsed stubs (no pandas access at all);
# the real chip/text controls are fetched by GET /filter/{idx} on first
# expand. Column identity travels as an index into S["cols"], never a raw
# name in the URL.
# ═══════════════════════════════════════════════════════════════════════════

def col_filters():
    if S["df"] is None or not S["cols"]: return Div()
    gs = []
    for i, col in enumerate(S["cols"]):
        # Only columns explicitly picked in the Filter Columns picker get a
        # group; explicit selection overrides the old tc/sc skip.
        if col not in S.get("fc", []): continue
        nsel = len(S["flt"].get(col) or ())
        badge = Span(f"{nsel} selected", cls="fgrp-on") if nsel else (
            Span("text", cls="fgrp-on") if S["ft"].get(col) else None)
        # title= keeps the full name reachable once the label ellipsizes.
        summary = Summary(Span(col, cls="fgrp-t", title=col),
                          *( [badge] if badge else [] ))
        # <summary> stays outside the swap target: swapping the <details>'s
        # own innerHTML would destroy the disclosure element.
        gs.append(Details(
            summary,
            Div(id=f"fgb-{i}", cls="fgrp-body"),
            cls="fgrp", hx_get=f"/filter/{i}", hx_trigger="toggle once",
            hx_target=f"#fgb-{i}", hx_swap="innerHTML",
        ))
    if not gs:
        gs.append(Div("No filter columns selected", cls="empty"))
    # Caption content ("Showing X of Y" + show-more button) is managed by the
    # sidebar cap JS; the server only ships the placeholder.
    gs.append(Div(id="colf-more", cls="colf-more"))
    return Div(*gs)

BLANK = "__blank__"  # sentinel chip value for empty cells; see filt()

def filter_group_body(idx, col):
    """The expandable body of one filter group: chip form (low cardinality)
    or text input (high cardinality). Loaded lazily into #fgb-{idx}.

    Field names carry idx (the position in S["cols"]), never the column name:
    browsers rewrite newlines in submitted field names, so a multi-line header
    like "NIST CSF\\nFunction Grouping" would never match the key /apply looks
    for. idx is exactly how the lazy GET /filter/{idx} already identifies a
    column."""
    n = int(S["df"][col].dropna().nunique())
    cv = S["flt"].get(col, set())
    ct = S["ft"].get(col, "")
    if n <= TH:
        if col in S["dates"]:
            # Chips carry the canonical date text, which is exactly what filt()
            # compares against, and they order by date rather than by string.
            vals = sorted(date_text(S["df"][col].dropna()).unique(),
                          key=lambda t: pd.to_datetime(t, format="mixed", errors="coerce"))
        else:
            vals = sorted(S["df"][col].dropna().unique()[:100], key=lambda x: str(x))
        labels = [(str(v), str(v)) for v in vals]
        # dropna() above means empty cells get no chip at all, so blank rows
        # can never be filtered — offer one explicitly.
        if S["df"][col].isna().any():
            labels.append((BLANK, "(blank)"))
        chips = [Label(
            Input(type="checkbox", name=f"cf_{idx}", value=val, checked=(val in cv)),
            label, cls=f"chip{' on' if val in cv else ''}", title=label
        ) for val, label in labels]
        return Form(
            Div(Button("All", cls="btn bxs", data_sel="", type="button"),
                Button("Clear", cls="btn bxs", data_clear="", type="button"),
                cls="sect-actions"),
            Div(*chips, cls=f"fchips{' tall' if len(chips) > 12 else ''}"),
            *( [Div(cls="fchips-h")] if len(chips) > 12 else [] ),
            Input(type="hidden", name=f"cf_{idx}_present", value="1"),
            Button("Apply", cls="btn wf mt6"),
            hx_post="/apply", hx_target="#main-wrap", hx_swap="outerHTML",
            hx_include="#filter-form", data_autosubmit="true",
        )
    return Input(type="text", name=f"ft_{idx}", placeholder=f"Filter {col}",
                 value=ct, hx_post="/apply", hx_target="#main-wrap",
                 hx_swap="outerHTML", hx_trigger="input changed delay:250ms",
                 hx_include="#filter-form")

def row_cards(df):
    if S["df"] is None:
        return [Div("Upload a file to see its rows", cls="empty")]
    if df.empty: return [Div("No matching rows", cls="empty")]
    cap = min(len(df), MAX_ROWS)
    cards = []
    for row_id, row in df.head(cap).iterrows():
        t = sv(row.get(S["tc"], ""), S["tc"] in S["dates"]) or f"Row {row_id + 1}"
        sub = sv(row.get(S["sc"], ""), S["sc"] in S["dates"]) if S["sc"] else ""
        sub_el = Div(sub, cls="rsub") if sub else Div()
        sel = " sel" if S["sel"] == row_id else ""
        # The record number sits in its own gutter, like a ledger line.
        cards.append(Div(
            Div(str(row_id + 1), cls="rno"),
            Div(t, cls="rtitle"), sub_el,
            cls=f"rcard{sel}", tabindex="0", role="button",
            aria_pressed="true" if sel else "false",
            aria_label=f"Row {row_id + 1}: {t}",
            hx_get=f"/row/{row_id}", hx_target="#detail", hx_trigger="click",
        ))
    if len(df) > MAX_ROWS:
        cards.append(Div(f"Showing the first {MAX_ROWS} of {len(df)} rows \u2014 narrow the search",
                         cls="empty"))
    return cards

def row_list(df):
    return Div(Div(*row_cards(df), cls="rlist"), cls="pnb", id="main-wrap")

def row_refresh(frame=None):
    if frame is None:
        frame = filt()
    sync_selection(frame)
    total = len(S["df"]) if S["df"] is not None else 0
    return (
        row_list(frame),
        Span(f"{len(frame)} of {total} rows", id="row-count", hx_swap_oob="true"),
        # Keep the sidebar Export section's count in step with the swap.
        P(f"{len(frame)} filtered row{'s' if len(frame) != 1 else ''}",
          id="export-count", hx_swap_oob="true", cls="mono-meta"),
        # The selected row may have been filtered out (sync_selection cleared
        # it) — reset the detail pane in lockstep so it never shows a row
        # that is no longer in the list.
        Div(detail_view(S["sel"]), cls="pnb", id="detail", hx_swap_oob="true"),
        # Keep the inspector's per-file badges (search, filter counts) in
        # step with the new view — innerHTML swap, pane chrome stays put.
        Div(*file_items(), cls="pnb", id="file-items", hx_swap_oob="true"),
    )

def detail_view(row_i):
    if row_i is None or S["df"] is None:
        return Div(Div(icon("table", 20), cls="ic"), H2("No row selected"),
                   P("Pick a row from the list to read its fields"), cls="welcome")
    if row_i not in S["df"].index:
        return Div(Div(icon("table", 20), cls="ic"), H2("No row selected"),
                   P("That row is no longer in the filtered list"), cls="welcome")
    row = S["df"].loc[row_i]
    cells = []
    for c in sorted(S["dc"], key=str.casefold) if S["dc_az"] else S["dc"]:
        value = sv(row.get(c, ""), c in S["dates"])
        cells.append(Div(
            Div(Div(c, cls="lbl", title=c), Button("Copy", type="button", cls="copy-btn",
                                           data_copy_value=value, title=f"Copy {c}"), cls="dhead"),
            Div(value, cls="val"), cls="dcell"))
    if not cells:
        cells = [P("No detail columns selected", cls="empty")]
    # Same gutter number as the row list, then the record's own title — the
    # "Row N" text would just repeat the number.
    title = sv(row.get(S["tc"], ""), S["tc"] in S["dates"]) or f"Row {row_i + 1}"
    return Div(
        Div(Span(str(row_i + 1), cls="dno"), H4(title, cls="dtitle"),
            cls="dhead-row"),
        Div(*cells, cls="dgrid"),
    )

# ═══════════════════════════════════════════════════════════════════════════
# Layout
# ═══════════════════════════════════════════════════════════════════════════

THEMES = {  # data-theme key: (display name, popover swatch panel bg, swatch accent)
    # The two swatch colors are the theme's actual --panel and --accent tokens,
    # so the picker shows what the theme really paints.
    "dark":     ("Ink",       "#1a1917", "#c9a45c"),
    "light":    ("Paper",     "#fdfbf7", "#7d601c"),
    "frost":    ("Frost",     "#ffffff", "#0a57ae"),
    "midnight": ("Midnight",  "#161719", "#4d93e2"),
}

def settings_pop():
    rows = [Div(Span(cls="tsw", style=f"background:{bg};box-shadow:inset 0 0 0 2px {ac}"),
                name, Span("\u2713", cls="tck"), data_theme_opt=key, cls="topt",
                tabindex="0", role="menuitemradio")
            for key, (name, bg, ac) in THEMES.items()]
    return Button(icon("settings"), id="settings-btn", type="button", cls="theme-btn",
                  aria_label="Choose theme", aria_expanded="false", title="Theme"), \
           Div(Div("Theme", cls="tpop-h"), *rows, cls="tpop", id="theme-pop",
               role="menu")

def pane_btn(pane, label, title, extra=""):
    """One of the collapsible-pane toggles. Every pane's toggle lives in a
    pane that is always visible, and the JS keys off data-pane, so a
    collapsed pane can never hide its own way back."""
    target = "pnl-insp" if pane == "inspector" else "pnl-left"
    return Button(icon("panel", 20), type="button", cls="theme-btn", data_pane=pane,
                  aria_label=label, aria_expanded="true", aria_controls=target,
                  title=title, **({"aria_keyshortcuts": extra} if extra else {}))


def layout(f=None):
    if f is None: f = filt()
    sync_selection(f)
    total = len(S["df"]) if S["df"] is not None else 0
    cnt = len(f)
    return Div(
        # ── Left: Sidebar ─────────────────────────────────────────────
        Div(
            Div(Span("Sieve", cls="stitle"),
                P(S["sheet"], cls="ssub") if S["sheet"] else Div(),
                # No inspector toggle here: this header is inside the sidebar
                # that the middle bar already collapses, so a second one would
                # hide itself. Details' header owns the Files rail.
                *settings_pop(),
                cls="pnh"),
            Div(
                upload(), sheets(), title_pick(), sub_pick(), search_box(),
                sort_pick(), date_pick(), detail_pick(), filter_pick(),
                saved_view_section(), export_section(),
                # Filters is the one section not built by sect(): its body
                # #col-filters is re-rendered on its own by /cfg (OOB) and
                # /cfg/filter-cols, so the disclosure wrapper stays OUTSIDE
                # the swap target — same reason <summary> stays out of a
                # .fgrp's swapped innerHTML.
                Details(
                    Summary(Span("Filters", cls="slbl"),
                            *( [Span(f"{len(S['flt']) + len(S['ft'])} on",
                                     cls="sect-n")]
                               if S["flt"] or S["ft"] else [] ),
                            icon("chev", 16, cls="sect-chev")),
                    Div(Div(col_filters(), id="col-filters", style=FILTERS_STYLE),
                        cls="sect-b"),
                    cls="sect", data_sect="Filters"),
                cls="pnb", id="sidebar"),
            cls="pnl", style="flex:0 0 260px;", id="pnl-left"),
        # ── Resize handle ──────────────────────────────────────────────
        Div(cls="rh", id="rh1", role="separator", aria_orientation="vertical"),
        # ── Middle: Row list ──────────────────────────────────────────
        Div(
            Div(
                # The toggle sits at the bar's left edge, next to the count:
                # it names the pane to the left, and this bar (middle pane)
                # never collapses, so it is always the way back.
                Div(pane_btn("left", "Toggle sidebar", "Sidebar"),
                    Span(f"{cnt} of {total} rows", cls="count", id="row-count"),
                    cls="rgroup"),
                Span(S["sheet"]) if S["sheet"] else Span(""),
                cls="rbar"),
            row_list(f),
            cls="pnl", style="flex:0 0 380px;", id="pnl-mid"),
        # ── Resize handle ──────────────────────────────────────────────
        Div(cls="rh", id="rh2", role="separator", aria_orientation="vertical"),
        # ── Right: Detail ─────────────────────────────────────────────
        Div(
            Div(Span("Details", cls="ptitle"),
                pane_btn("inspector", "Toggle file inspector",
                         "Files inspector (Ctrl/⌘ + I)", "Ctrl+I"),
                cls="pnh"),
            Div(detail_view(S["sel"]), cls="pnb", id="detail"),
            cls="pnl", style="flex:1;", id="pnl-right"),
        # ── Inspector: open files (resizable rail on the right) ────────
        Div(cls="rh", id="rp-insp", role="separator", aria_orientation="vertical"),
        Div(
            Div(Span("Files", cls="ptitle"),
                Span(f"{len(open_files())} of {MAX_FILES}", cls="sig-dim"),
                cls="pnh"),
            Div(*file_items(), cls="pnb", id="file-items"),
            cls="pnl pnl-insp", id="pnl-insp"),
        cls="app", id="app")


# ═══════════════════════════════════════════════════════════════════════════
# Routes
# ═══════════════════════════════════════════════════════════════════════════

@rt("/")
def get():
    return layout()

_MULTIPART_SLACK = 64 * 1024  # framing overhead around the file part

@rt("/upload", methods=["POST"])
async def post(req: Request):
    # Reject on declared size BEFORE buffering, then cap each read itself —
    # an oversized body must never land fully in memory. The coarse check
    # scales with the batch size so a multi-file drop isn't falsely rejected.
    ensure_registered()
    form = await req.form()
    parts = [f for f in form.getlist("file") if getattr(f, "filename", "")]
    cl = req.headers.get("content-length", "")
    if parts and cl.isdigit() and int(cl) > MAX_FILE_SIZE * len(parts) + _MULTIPART_SLACK:
        S["error"] = f"File too large — the limit is {MAX_FILE_SIZE//(1024*1024)} MB"
        return layout()
    if not parts:
        S["error"] = "No file was chosen"
        return layout()
    if len(open_files()) + len(parts) > MAX_FILES:
        S["error"] = f"Only {MAX_FILES} files can be open at once — close one first"
        return layout()
    opened, errs = [], []
    for f in parts:
        data = f.file.read(MAX_FILE_SIZE + 1)
        f.file.close()  # release the spooled temp file promptly
        st, err = load_state(f.filename, data)
        if err:
            errs.append(err)
        else:
            opened.append(st)
    if not opened:
        S["error"] = errs[0] if errs else "Could not read the file"
        return layout()
    for st in opened:
        FILES[st["id"]] = st
    activate(opened[-1]["id"])  # newest opened is the active file
    S["error"] = "; ".join(errs) if errs else None
    return layout()

@rt("/close", methods=["POST"])
def post():
    """Close every open file — the sidebar's reset button."""
    reset_state()
    return layout()

@rt("/file/{fid}", methods=["POST"])
def post(fid: str):
    """Make one open file the active one (full #app swap rebuilds panes)."""
    activate(fid)  # unknown id → no-op
    return layout()

@rt("/file/{fid}/close", methods=["POST"])
def post(fid: str):
    """Close one file from the inspector; promote its neighbour."""
    if fid not in FILES:
        return layout()
    ids = list(FILES)
    idx = ids.index(fid)
    del FILES[fid]
    survivors = [i for i in ids if i != fid and FILES[i]["df"] is not None]
    if survivors:
        # Neighbour in list order: closing the middle file shouldn't jump
        # to the top of the list.
        activate(survivors[min(idx, len(survivors) - 1)])
    else:
        reset_state()
    return layout()

@rt("/clear-error", methods=["POST"])
def post():
    """Dismiss an upload error while keeping the currently loaded file."""
    S["error"] = None
    return layout()

@rt("/view/save", methods=["POST"])
def post():
    """Persist the current view state for this file+sheet as JSON."""
    if S["df"] is None:
        return saved_view_section()
    views = load_views()
    views.setdefault(S["filename"], {})[S["sheet"]] = current_view()
    save_views(views)
    return saved_view_section()

@rt("/view/forget", methods=["POST"])
def post():
    """Delete the saved view for this file+sheet."""
    views = load_views()
    if S["sheet"] in views.get(S["filename"], {}):
        del views[S["filename"]][S["sheet"]]
        if not views[S["filename"]]:
            del views[S["filename"]]
        save_views(views)
    return saved_view_section()

@rt("/export/{fmt}")
def get(fmt: str):
    """Download the current view (filtered rows, view columns) as CSV/Excel."""
    if S["df"] is None:
        return RedirectResponse("/", status_code=303)
    if fmt not in ("csv", "xlsx"):
        return Response("Not found", status_code=404)
    return export_response(fmt)

@rt("/sheet", methods=["POST"])
def post(s: str):
    if s not in S["all_dfs"]: return Div("That sheet is no longer available", cls="empty", id="main-wrap")
    S["sheet"] = s
    S["df"] = S["all_dfs"][s]
    S["cols"] = list(S["df"].columns)
    S["dates"] = date_cols(S["df"])
    S["tc"] = S["cols"][0] if S["cols"] else ""
    S["sc"] = S["cols"][1] if len(S["cols"]) > 1 else ""
    S["dc"] = S["cols"][:DC_DEFAULT]
    S["fc"] = S["cols"][:FC_DEFAULT]
    S["flt"] = {}; S["ft"] = {}; S["search"] = ""; S["sel"] = None
    # A column name from the old sheet would sort nothing at all, so the sort
    # and the field order reset with the column config.
    S["sort"] = ""; S["sort_dir"] = "asc"; S["dc_az"] = False
    S["view_restored"] = False
    v = saved_view_for(S["filename"], s)
    if v:
        apply_view(v)
        S["view_restored"] = True
    return layout()

@rt("/cfg", methods=["POST"])
async def post(req: Request):
    form = await req.form()
    if "tc" in form and form.get("tc") in S["cols"]:
        S["tc"] = form.get("tc")
    if "sc" in form:
        S["sc"] = form.get("sc") if form.get("sc") in S["cols"] else ""
    if "sort" in form:
        s = form.get("sort")
        S["sort"] = s if (not s or s in S["cols"]) else ""
    if form.get("sort_dir") in ("asc", "desc"):
        S["sort_dir"] = form.get("sort_dir")
    # col_filters() skips the title/subtitle columns at render time, so a
    # tc/sc change must rebuild the sidebar filter groups out-of-band —
    # otherwise the new title keeps a redundant filter and the demoted
    # column never gets one.
    return (*row_refresh(),
            Div(col_filters(), id="col-filters", style=FILTERS_STYLE,
                hx_swap_oob="true"))

@rt("/cfg/detail-cols", methods=["POST"])
async def post(req: Request):
    """Update detail columns without replacing entire app."""
    form = await req.form()
    dc_present = form.get("dc_present")
    if dc_present is not None:
        S["dc"] = form_cols(form, "dc")  # ALL checked, matched back to S["cols"]
    return (detail_view(S["sel"]), detail_pick(oob=True))

@rt("/cfg/detail-az", methods=["POST"])
def post():
    """Order the Detail pane's fields A-Z, or back to column order. View-only:
    S["dc"] and the export column order are untouched."""
    S["dc_az"] = not S["dc_az"]
    return (detail_view(S["sel"]), detail_pick(oob=True))

@rt("/cfg/filter-cols", methods=["POST"])
async def post(req: Request):
    """Update filterable columns; rebuild the filter group list in place."""
    form = await req.form()
    if form.get("fc_present") is not None:
        chosen = set(form_cols(form, "fc"))
        # Deselecting a column also drops its active filter values, so a
        # hidden column never silently keeps filtering rows.
        for c in set(S["fc"]) - chosen:
            S["flt"].pop(c, None); S["ft"].pop(c, None)
        S["fc"] = [c for c in S["cols"] if c in chosen]  # stable column order
    return (Div(col_filters(), id="col-filters", style=FILTERS_STYLE),
            filter_pick(oob=True))

@rt("/cfg/date-cols", methods=["POST"])
async def post(req: Request):
    """Correct which columns are dates. Re-renders rows, the Detail pane and
    the filter groups, because a column's canonical text is what chips and
    text filters compare against."""
    form = await req.form()
    if form.get("dates_present") is not None:
        chosen = set(form_cols(form, "dates"))
        # A filter value saved as plain text cannot match once the column is
        # read as dates (and the other way round), so a column whose date-ness
        # just changed loses its stale selection instead of silently matching
        # the wrong rows — same rule as /cfg/filter-cols.
        for c in set(S["dates"]) ^ chosen:
            S["flt"].pop(c, None); S["ft"].pop(c, None)
        S["dates"] = [c for c in S["cols"] if c in chosen]
    return (*row_refresh(),
            Div(col_filters(), id="col-filters", style=FILTERS_STYLE,
                hx_swap_oob="true"),
            date_pick(oob=True))

@rt("/apply", methods=["POST"])
async def post(req: Request):
    form = await req.form()
    if "search" in form:
        S["search"] = str(form.get("search") or "")
    for i, col in enumerate(S["cols"]):
        # Field names are cf_{idx}/ft_{idx} — see filter_group_body: a column
        # name in a field name gets its newlines rewritten by the browser.
        filter_key = f"cf_{i}"
        if f"{filter_key}_present" in form:
            vals = form.getlist(filter_key)
            if vals:
                S["flt"][col] = {unmangle(v) for v in vals}
            else:
                S["flt"].pop(col, None)
        text_key = f"ft_{i}"
        if text_key in form:
            value = str(form.get(text_key) or "")
            if value:
                S["ft"][col] = value
            else:
                S["ft"].pop(col, None)
    return row_refresh()


@rt("/row/{idx}")
def get(idx: int):
    if S["df"] is None or idx < 0 or idx not in S["df"].index:
        return detail_view(None)
    S["sel"] = idx
    return detail_view(idx)

@rt("/filter/{idx}")
def get(idx: int):
    """Lazy body of one sidebar filter group (idx into S["cols"])."""
    if S["df"] is None or idx < 0 or idx >= len(S["cols"]):
        return Div()
    return filter_group_body(idx, S["cols"][idx])


# ═══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8766)