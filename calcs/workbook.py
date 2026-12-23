"""CALC-01: calculation workbook (Excel, live formulas) built from calcs/design.py.

Every computed column is an Excel formula on the inputs in the same row and the code tables on the
"Tables" sheet, so a reviewer can change an input and watch the result move. design.py is the source
of the selections (breaker, conductor, conduit); the workbook re-derives the numbers behind them and
flags any row where its own result disagrees with the selection.

Run: python3 calcs/workbook.py   -> calcs/CALC-01.xlsx (then soffice converts it to PDF)
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import nec  # noqa: E402
import nycecc  # noqa: E402

ROOT = D.ROOT
OUT = os.path.join(ROOT, "calcs", "CALC-01.xlsx")
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
PAN = {p["name"]: p for p in json.load(open(os.path.join(ROOT, "data", "panels.json")))["panels"]}
PLC = json.load(open(os.path.join(ROOT, "data", "place.json")))["circuits"]      # the circuits Revit is built from

HDR = Font(bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="2F4F6F")
INFILL = PatternFill("solid", fgColor="FFF7D6")       # inputs
BOLD = Font(bold=True)
THIN = Side(style="thin", color="999999")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NOTE = "Portfolio study - not for construction"

wb = Workbook()


def sheet(name, title, cols, widths=None):
    ws = wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = f"Snowdon Towers, Brooklyn NY (assumed site). {NOTE}."
    ws["A2"].font = Font(italic=True, color="AA0000")
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=4, column=i, value=c)
        cell.font = HDR
        cell.fill = HFILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BOX
    ws.row_dimensions[4].height = 45
    for i, w in enumerate(widths or [14] * len(cols), 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    HEADS.append((ws, 4, 45))
    return ws


def put(ws, r, values, inputs=()):
    for i, v in enumerate(values, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.border = BOX
        if i in inputs:
            c.fill = INFILL


# ------------------------------------------------------------------------------------------------
# Print fit. LibreOffice prints a cell's text no wider than the cell and the empty cells to its right (a filled
# neighbour cuts it off, a number too wide prints as ###) and a wrapped cell no taller than its row; it sizes a row to
# its wrapped text only when the row has no height of its own and the cell is not merged. Text widths from the advance
# widths (1/1000 em, ASCII 32 to 126) of the fonts the PDF is printed in: Carlito (Calibri metrics) for plain cells,
# Caladea Bold (Cambria metrics) for the bold labels and headers (a Font(bold=True) names no font). A unit of column
# width is the digit width of 11 pt Calibri (507/1000 em). At 100 % within 1 % of the widths in CALC-01.pdf; on a page
# fitted to its width the font size is rounded and the text prints up to 2 % wider against its columns (ROOM).
# ------------------------------------------------------------------------------------------------
ADV = {False: [int(v) for v in """226 326 401 498 507 715 682 221 303 303 498 498 250 306 252 386 507 507 507 507 507
507 507 507 507 507 268 268 498 498 498 463 894 579 544 533 615 488 459 631 623 252 319 520 420 855 646 662 517 673 543
459 487 642 567 890 519 487 468 307 386 307 498 498 291 479 525 423 525 498 305 471 525 230 239 455 230 799 525 527 525
525 349 391 335 525 452 715 433 453 395 314 460 314 498""".split()],
       True: [int(v) for v in """220 335 422 618 543 976 740 251 408 408 453 592 232 337 232 505 592 592 592 592 592 592
592 592 592 592 280 280 592 592 592 452 921 652 651 573 705 578 551 646 722 350 341 682 551 846 679 695 614 695 662 513
639 676 634 961 619 604 566 368 505 368 592 371 285 535 591 469 597 531 326 520 597 314 302 592 308 890 604 569 597 591
461 459 365 597 531 798 525 531 479 393 320 393 592""".split()]}
PAD = 0.4               # the cell's margins, 1 pt each side, units of column width (5.6 pt)
ROOM = 1.025            # text against its columns on a page fitted to its width
HEADS = []              # header rows (sheet, row, lowest height pt), wrapped and sized by head() at the end


def text_w(s, bold=False, size=11):
    """Width s may take in print, units of column width (ROOM included)."""
    a = ADV[bool(bold)]
    return sum(a[ord(ch) - 32] if 32 <= ord(ch) < 127 else 600 for ch in str(s)) * (size or 11) / 11 / 507 * ROOM


def colw(ws, col):
    d = ws.column_dimensions.get(get_column_letter(col))
    return d.width if d is not None and d.width else 8.43       # 8.43: the default width of a column


def line_h(n, bold=False):
    """Row height in pt that shows n lines of wrapped 11 pt text (line pitch 12.8 pt bold, 11 pt plain)."""
    return 13 * n + 6 if bold else 11.5 * n + 3.5


def n_lines(s, width, bold=False):
    """Lines s takes wrapped in a cell width units wide: LibreOffice breaks at spaces and after a hyphen that is not
    followed by a digit (not after a slash)."""
    n = 0
    for para in str(s).split("\n"):
        n, line = n + 1, ""
        for word in para.split(" "):
            for j, p in enumerate(re.split(r"(?<=-)(?=\D)", word)):
                t = line + (" " if j == 0 and line else "") + p
                if line and text_w(t, bold) > width - PAD:
                    n, line = n + 1, p
                else:
                    line = t
    return n


def head(ws, row, low=45):
    """Header row: each header wrapped, its column at least as wide as its longest word (no word broken) and the row as
    tall as the most lines, low pt at least."""
    span_of = {(m.min_row, m.min_col): m.max_col for m in ws.merged_cells.ranges}
    most = 1
    for c in ws[row]:
        if not isinstance(c.value, str) or not c.value:
            continue
        bold = bool(c.font.b)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        last = span_of.get((row, c.column), c.column)
        width = sum(colw(ws, k) for k in range(c.column, last + 1))
        word = max(text_w(p, bold) for w in c.value.split() for p in re.split(r"(?<=-)(?=\D)", w)) + PAD
        if word > width:
            ws.column_dimensions[get_column_letter(last)].width = colw(ws, last) + math.ceil((word - width) * 10) / 10
            width = sum(colw(ws, k) for k in range(c.column, last + 1))
        most = max(most, n_lines(c.value, width, bold))
    ws.row_dimensions[row].height = max(ws.row_dimensions[row].height or 0, low, line_h(most, True))


def fit(ws, col, rows, cap=None):
    """Widen column col until each text of rows in it prints in full on one line, running on into the empty cells to
    its right as LibreOffice prints it; a text that would need more than cap units wraps instead (its row grows)."""
    last = ws.max_column
    need = {}
    for r in rows:
        c = ws.cell(row=r, column=col)
        if not isinstance(c.value, str) or not c.value or c.value.startswith("="):
            continue
        run, k = 0.0, col + 1
        while k <= last and ws.cell(row=r, column=k).value in (None, ""):
            run += colw(ws, k)
            k += 1
        if k <= last:                   # a filled cell to its right (else it runs on past the table)
            need[r] = text_w(c.value, c.font.b) + PAD - run
    width = max([colw(ws, col)] + [n for n in need.values() if cap is None or n <= cap])
    ws.column_dimensions[get_column_letter(col)].width = math.ceil(width * 10) / 10
    for r, n in need.items():
        if n > width:
            ws.cell(row=r, column=col).alignment = Alignment(wrap_text=True)


def span(ws, row, c0, c1, wrap=False):
    """Merge columns c0 to c1 of row into one cell; wrapped, the row is made as tall as its lines (LibreOffice sizes no
    row to a merged cell)."""
    ws.merge_cells(start_row=row, start_column=c0, end_row=row, end_column=c1)
    c = ws.cell(row=row, column=c0)
    if wrap and isinstance(c.value, str):
        c.alignment = Alignment(wrap_text=True)
        n = n_lines(c.value, sum(colw(ws, k) for k in range(c0, c1 + 1)), c.font.b)
        if n > 1:
            ws.row_dimensions[row].height = max(ws.row_dimensions[row].height or 15, line_h(n, c.font.b))


def widen(ws, c0, c1, need):
    """Columns c0 to c1 together at least need units wide (the last of them takes the rest)."""
    have = sum(colw(ws, k) for k in range(c0, c1 + 1))
    if need > have:
        ws.column_dimensions[get_column_letter(c1)].width = colw(ws, c1) + math.ceil((need - have) * 10) / 10


def shown(v, fmt):
    """The text LibreOffice prints for value v in number format fmt (near enough to measure)."""
    if isinstance(v, bool):
        return str(v).upper()
    if not isinstance(v, (int, float)):
        return str(v)
    if fmt == "General":
        return f"{v:.10g}"
    pct = fmt.endswith("%")
    dec = len(fmt.rstrip("%").split(".")[1]) if "." in fmt else 0
    return f"{v * 100 if pct else v:{',' if ',' in fmt else ''}.{dec}f}" + ("%" if pct else "")


def print_check(vals=None):
    """The cells of the workbook that would not print in full (the rules above). vals: the workbook with the formula
    results (LibreOffice's calculation); without it the formula cells are not checked."""
    cut = []
    for ws in wb.worksheets:
        span_of = {(m.min_row, m.min_col): m.max_col for m in ws.merged_cells.ranges}
        last = ws.max_column
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and v.startswith("="):
                    v = vals[ws.title][c.coordinate].value if vals is not None else None
                if v is None or v == "":
                    continue
                t = shown(v, c.number_format)
                bold, c1 = bool(c.font.b), span_of.get((c.row, c.column), c.column)
                width = sum(colw(ws, k) for k in range(c.column, c1 + 1))
                if c.alignment.wrap_text:
                    h = ws.row_dimensions[c.row].height
                    n = n_lines(t, width, bold)
                    if n > 1 and (h is not None or c1 > c.column) and (h or 15) + 0.5 < line_h(n, bold):
                        cut.append(f"{ws.title}!{c.coordinate} {n} lines in {h or 15:g} pt: {t[:50]!r}")
                    continue
                need = text_w(t, bold, c.font.sz) + PAD
                if isinstance(v, str) and c1 == c.column:
                    k = c1 + 1
                    while need > width and k <= last and ws.cell(row=c.row, column=k).value in (None, ""):
                        width += colw(ws, k)
                        k += 1
                    if k > last:
                        continue                # runs on past the table: the print range grows to take it
                if need > width:
                    cut.append(f"{ws.title}!{c.coordinate} {need:.1f} units in {width:.1f}: {t[:50]!r}")
    return cut


# ------------------------------------------------------------------------------------------------
# Cover
# ------------------------------------------------------------------------------------------------
ws = wb.active
ws.title = "Cover"
lines = [
    ("CALC-01  Electrical calculation workbook", Font(bold=True, size=16)),
    ("Snowdon Towers mixed-use building (Autodesk sample model), assumed relocated to Brooklyn, NY", BOLD),
    (NOTE, Font(bold=True, color="AA0000")),
    ("", None),
    ("Codes: 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments); 2025 NYC Energy Conservation Code; "
     "2022 NYC Building Code; NFPA 72.", None),
    ("Method: NEC Article 220 (220.82 per unit, 220.84 for the 21 units, Part III for the rest), Chapter 9 "
     "Table 9 effective-Z voltage drop, Bussmann point-to-point fault current.", None),
    ("Yellow cells are inputs. All other numbers are formulas. Column 'Check' compares the workbook's result "
     "with the selection in the drawings (from calcs/design.py).", None),
    ("", None),
    ("Sheets", BOLD),
    ("Criteria: assumptions and design criteria", None),
    ("Units: dwelling-unit loads, 220.82 optional method, unit feeder size", None),
    ("Tenants: retail, office and restaurant loads (Part III, 220.44, 220.56)", None),
    ("House: owner loads, elevators (620.14), motors (430.24), EV (220.14(A) and 220.40, 125 % per 625.42)", None),
    ("Service: building demand (220.84 + Part III), service size, DOB plan review on the service capacity "
     "(NYC EC 110.2(B)(1), (C))", None),
    ("Feeders: conductor, EGC, conduit, voltage drop (C405.11: 5 % combined)", None),
    ("Branch VD: roof heat-pump and LP-EM branch circuits, service + feeder + branch voltage drop (C405.11)", None),
    ("Fault: available fault current at each panel (point to point) and equipment ratings", None),
    ("EV_PV: LL55/2024 charging count, NYCECC C405.15.1 PV size, the 705.12 120 % rule and the PV output conductors",
     None),
    ("Coordination: main and feeder overcurrent devices checked (selectivity ratio and time-current overlay)", None),
    ("Lighting: space-by-space interior lighting power (C405.3.2), retail accent track (Eq 4-9, C405.3.2.2.1) "
     "and exterior allowance (C405.5)", None),
    ("Tables: NEC tables used by the formulas", None),
]
for i, (t, f) in enumerate(lines, 1):
    ws.cell(row=i, column=1, value=t)
    if f:
        ws.cell(row=i, column=1).font = f
ws.column_dimensions["A"].width = 120

# ------------------------------------------------------------------------------------------------
# Tables
# ------------------------------------------------------------------------------------------------
tb = sheet("Tables", "Code tables used by the formulas (copper, THHN/THWN-2)",
           ["Size", "Ampacity 75 C (310.16)", "Area cmil (Ch 9 T8)", "R ohm/kft steel (T9)", "X ohm/kft steel (T9)",
            "C value steel (PTP)", "THHN area in2 (T5)"], [10, 14, 14, 14, 14, 14, 14])
for i, s in enumerate(nec.SIZES):
    put(tb, 5 + i, [s, nec.AMP75[s], nec.CMIL[s], nec.R_STEEL[s], nec.X_STEEL[s], nec.C_STEEL[s], nec.AREA_THHN[s]])
TB_LAST = 4 + len(nec.SIZES)
TRNG = f"Tables!$A$5:$G${TB_LAST}"
tb.cell(row=4, column=9, value="Standard OCPD A (240.6(A))").font = BOLD
for i, a in enumerate(nec.STD_OCPD):
    tb.cell(row=5 + i, column=9, value=a)
STD = f"Tables!$I$5:$I${4 + len(nec.STD_OCPD)}"
r0 = TB_LAST + 3
tb.cell(row=r0, column=1, value="Table 220.84 demand factor (excerpt)").font = BOLD
for i, (n, f) in enumerate(nec.T220_84[:12]):
    put(tb, r0 + 1 + i, [f"<= {n} units", f])
r1 = r0 + 15
tb.cell(row=r1, column=1, value="Table 620.14 elevator demand factors").font = BOLD
for i, (n, f) in enumerate(nec.T620_14.items()):
    put(tb, r1 + 1 + i, [n, f])
r2 = r1 + 8
tb.cell(row=r2, column=1, value="Table 220.12 (2020) VA/ft2, 125 % included").font = BOLD
for i, (k, v) in enumerate(nec.UNIT_LOAD.items()):
    put(tb, r2 + 1 + i, [k, v])
fit(tb, 1, range(5, tb.max_row + 1))

# ------------------------------------------------------------------------------------------------
# Criteria
# ------------------------------------------------------------------------------------------------
cr = sheet("Criteria", "Design criteria and assumptions", ["#", "Item"], [5, 150])
for i, a in enumerate(D.ASSUMPTIONS, 1):
    put(cr, 4 + i, [i, a])
    cr.cell(row=4 + i, column=2).alignment = Alignment(wrap_text=True)
extra = [
    "Voltage drop design budget: branch circuits 2 %, service + feeders 3 % (limit 5 % combined: NYC EC "
    "210.19(A) and 215.2(A)(1); NYCECC C405.11).",
    "Conductor selection: 240.4(B) next-size-up rule up to 800 A; 75 C column; parallel sets 1/0 and larger (310.10(G)).",
    "Equipment grounding conductors: Table 250.122, increased in proportion where phase conductors were "
    "upsized for voltage drop (250.122(B)).",
    "Fault current: Con Edison network, 200 kA assumed at the service termination (EO-2080 design value); "
    "infinite-bus point-to-point method. Motor contribution is neglected: it would raise the values a little and is "
    "small next to 200 kA.",
]
for j, a in enumerate(extra, len(D.ASSUMPTIONS) + 1):
    put(cr, 4 + j, [j, a])
    cr.cell(row=4 + j, column=2).alignment = Alignment(wrap_text=True)

# ------------------------------------------------------------------------------------------------
# Units: 220.82
# ------------------------------------------------------------------------------------------------
un = sheet("Units", "Dwelling units: NEC 220.82 optional calculation (each unit), 120/208 V 1-phase 3-wire",
           ["Unit", "Level", "Area ft2 (220.11)", "General ltg 3 VA/ft2 (220.14(J))", "Small appl. + laundry VA",
            "Appliances VA (range, dryer, WH, DW, disp., MW, refrigerator, ERV)", "Heat pump tons", "Heat pump + AHU VA (220.82(C)(2))",
            "General load VA", "220.82(B) demand VA", "Unit demand VA", "Amps at 208 V", "Feeder OCPD A (selected)",
            "Check OCPD >= amps"],
           [7, 8, 11, 12, 11, 16, 9, 14, 12, 13, 12, 10, 11, 10])
r = 5
for u in D.UNITS:
    put(un, r, [u["number"], u["level"], u["area"], f"=3*C{r}", u["sa_laundry_va"], u["appliance_va"], u["tons"],
                f"=G{r}*{D.HP_KVA_PER_TON}*1000+{D.AHU_VA}", f"=D{r}+E{r}+F{r}",
                f"=MIN(I{r},10000)+0.4*MAX(0,I{r}-10000)", f"=J{r}+H{r}", f"=K{r}/208", u["feeder_ocpd"],
                f'=IF(M{r}>=L{r},"OK","CHECK")'], inputs=(3, 5, 6, 7, 13))
    r += 1
put(un, r, ["Total", "", f"=SUM(C5:C{r - 1})", "", "", "", "", f"=SUM(H5:H{r - 1})", f"=SUM(I5:I{r - 1})", "",
            f"=SUM(K5:K{r - 1})"])
for c in range(1, 15):
    un.cell(row=r, column=c).font = BOLD
UNITS_TOTAL_ROW = r
un.cell(row=r + 2, column=1, value="Appliance nameplates (assumed, all-electric per LL154):").font = BOLD
for i, a in enumerate(D.DU_APPL):
    un.cell(row=r + 3 + i, column=1, value=a[0])
    un.cell(row=r + 3 + i, column=2, value=a[1])
    un.cell(row=r + 3 + i, column=6, value=a[2])
fit(un, 2, range(r + 3, r + 3 + len(D.DU_APPL)))       # each name in full before its VA in column F
# the floor area basis beside the appliance list, in columns H to N: one row per line, no wider than those columns, so
# the notes neither widen the printed page (fitToWidth) nor run onto a page of their own (a unit and its area joined by
# a no-break space)
_basis = [ln for t in [
    "Column C: each floor of the unit from its outside dimensions (NEC 220.11, 220.82(B)(1)): to the outside face of "
    "exterior and corridor walls and the far face of party walls, lofts of units " + ", ".join(sorted(D.LOFTS)) +
    " included.",
    "Column G and the unit's branch circuits: the conditioned area inside the walls (room area plus the loft floor "
    "over the unit), ft2: " + ", ".join(f"{u['number']}\u00a0{u['area_cond']:,.0f}" for u in D.UNITS) + "."]
    for ln in textwrap.wrap(t, 76)]
un.cell(row=r + 2, column=8, value="Floor area basis:").font = BOLD
for i, ln in enumerate(_basis):
    un.cell(row=r + 3 + i, column=8, value=ln)

# ------------------------------------------------------------------------------------------------
# Tenants
# ------------------------------------------------------------------------------------------------
tn = sheet("Tenants", "Commercial tenants: NEC Part III (one Con Edison meter each; NYCECC C405.6.2: a meter or "
                      "sub-meter for each covered tenant space, terms per Admin Code 28-311.2; a dedicated meter "
                      "meets 28-311.3)",
           ["Panel", "Use", "Area ft2 (220.11)", "Ltg VA/ft2 (T220.12)", "Lighting VA",
            "Track VA at the current-limiter ratings (220.43(B) exc.)", "Show window ft along the base (220.43(A))",
            f"Show-window VA ({D.SHOW_WINDOW_VA_FT:.0f} VA/ft)", "Receptacles (180 VA)",
            "Receptacle VA (office: max with 1 VA/ft2, 220.14(K))", "Receptacle demand (T220.44)", "HVAC tons",
            "HVAC VA (1.75 kVA/ton)", "Kitchen demand VA (220.56)",
            "Other motors + 25 % of largest motor-compressor VA (430.24, 440.33)",
            "Sign (220.14(F)), controls and HCP VA",
            "Demand VA (track, show window, sign, controls and HCP x 1.25)",
            "Amps 3-ph 208 V", "OCPD A (selected)", "Check"],
           [8, 10, 9, 10, 10, 12, 12, 10, 12, 14, 12, 8, 11, 12, 14, 11, 13, 9, 10, 8])
r = 5
TEN_ROW = {}
for t in D.TENANT:
    TEN_ROW[t["panel"]] = r
    rec = f"=MAX(I{r}*180,C{r}*1)" if t["use"] == "office" else f"=I{r}*180"
    put(tn, r, [t["panel"], t["use"], t["area"], nec.UNIT_LOAD[t["use"]], f"=C{r}*D{r}", t["track_va"],
                t["show_window_ft"], f"=G{r}*{D.SHOW_WINDOW_VA_FT:g}",
                t["receptacles"], rec, f"=MIN(J{r},10000)+0.5*MAX(0,J{r}-10000)", t["tons"], f"=L{r}*1750",
                t["kitchen_demand_va"], t["other_va"], t["misc_va"],
                f"=ROUND(E{r}+1.25*(F{r}+H{r}+P{r})+K{r}+M{r}+N{r}+O{r},0)",
                f"=Q{r}/(SQRT(3)*208)", t["feeder_ocpd"], f'=IF(S{r}>=R{r},"OK","CHECK")'],
        inputs=(3, 4, 6, 7, 9, 12, 14, 15, 16, 19))
    r += 1
put(tn, r, ["Total", "", f"=SUM(C5:C{r - 1})", "", "", f"=SUM(F5:F{r - 1})", f"=SUM(G5:G{r - 1})",
            f"=SUM(H5:H{r - 1})", "", "", "", "", "", "", "", "", f"=SUM(Q5:Q{r - 1})"])
TEN_TOTAL_ROW = r
k0 = r + 3
tn.cell(row=k0, column=1, value="Restaurant kitchen (KP-101), 220.56").font = BOLD
# the list in columns A to G, beside the notes in H to T (one row per line, so no row of the list may grow): each name
# over columns B to E, which together are as wide as the longest name (column E takes the rest), its kW in F and its
# breaker in G ("50 A 3-pole", as devices.py writes it); the demand rows with their names over A to E
kitems = [(k[0], k[1], "", "", "", k[2] / 1000, f"{k[4]} A {k[3]}-pole") for k in D.KITCHEN]
ke = k0 + 1 + len(kitems)
ksum = [("Connected kW", f"=SUM(F{k0 + 2}:F{ke})"),
        (f"Demand factor (T220.56, {len(kitems)} units)", nec.t220_56(len(kitems))),
        ("Two largest kW", f"=LARGE(F{k0 + 2}:F{ke},1)+LARGE(F{k0 + 2}:F{ke},2)"),
        ("Kitchen demand kW = max(connected x factor, two largest)", f"=MAX(F{ke + 1}*F{ke + 2},F{ke + 3})")]
put(tn, k0 + 1, ["Tag", "Equipment", "", "", "", "kW", "Breaker"])
for i, k in enumerate(kitems):
    put(tn, k0 + 2 + i, k, inputs=(6,))
    tn.cell(row=k0 + 2 + i, column=7).alignment = Alignment(horizontal="center")     # clear of the kW and the notes
for i, (name, v) in enumerate(ksum):
    put(tn, ke + 1 + i, [name, "", "", "", "", v])
widen(tn, 2, 5, max(text_w(k[1]) for k in kitems) + PAD)
widen(tn, 1, 5, max(text_w(s[0]) for s in ksum) + PAD)
for rr in range(k0 + 1, ke + 1):
    span(tn, rr, 2, 5)
for rr in range(ke + 1, ke + 1 + len(ksum)):
    span(tn, rr, 1, 5)
# the floor area, show window, sign and track basis beside the kitchen list, in columns H to T: one row per line, no
# wider than those columns (as the Units notes), a name and its value joined by a no-break space
_pk = "; ".join(f"{t['panel']} " + ", ".join(f"{'/'.join(p_['doors'])} {p_['ft2']:,.0f}" for p_ in t["pockets"])
                for t in D.TENANT if t["pockets"])
_sw = [t for t in D.TENANT if t["show_window_ft"]]
_tb = [ln for t in [
    "Column C: each floor of the tenant space from its outside dimensions (NEC 220.11), as the dwelling units: its "
    "rooms and the rooms behind its own doors that have no room element in the model (its toilet rooms, closet "
    "101A and the room behind kitchen door 102A; door and ft2 inside the walls: " + _pk + "), to the outside "
    "face of exterior walls and the far face of demising walls (the feeder carries the whole space; a wall between two "
    "rooms of one tenant counts once), a storefront (a curtain wall, no thickness in the model) at its glass line, the "
    "KP-101 mezzanine 200 as a floor of its own. The recessed store entries and the 109 entry alcove (open to the "
    "street through 109OPN) are outside it. Table 220.12 and the 220.14(K) 1 VA/ft2 apply to it.",
    "Column L and the receptacle count: the conditioned area inside the walls (the room areas of the model), ft2: " +
    ", ".join(f"{t['panel']} {t['area_cond']:,.0f}" for t in D.TENANT) + ".",
    "Column F: the display track of each store (220.43(B)) at the ratings of the permanent current limiters on its "
    "runs (220.43(B) exception), the same ratings as the TRK of NYCECC Equation 4-9 on the Lighting sheet: " +
    "; ".join(f"{a['number']} " + " + ".join(f"{r_['limiter_w']:.0f}" for r_ in a.get("runs", [])) +
              " W" for a in LT["accent"]) +
    ". Display lighting is a continuous load: 125 % in column Q (215.2(A)(1)(a)).",
    "Columns G and H: the storefronts of the stores are show windows (Article 100: windows used or designed to be "
    f"used for the display of goods). 220.43(A): {D.SHOW_WINDOW_VA_FT:.0f} VA per linear foot of show window "
    "along its base, the glazed storefront of each store without its doors and the open bay of its recessed entry (no "
    "show-window glazing stands above them: the upper tier of glazing high over the 108 and 109 storefronts is "
    "clerestory glazing for daylight, not for the display of goods), ft: " +
    ", ".join(f"{t['panel']} {t['show_window_ft']:.2f}" for t in _sw) +
    ". 210.62: " + ", ".join(f"{t['panel']} {t['show_window_outlets']}" for t in _sw) + " receptacle outlets "
    "within 18 in of the top of the show window, on one circuit in each store. The cafe glazing faces its own covered "
    "dining 103: a dining-room window wall, not for the display of goods, so no show window. Show-window lighting is "
    "continuous: 125 % in column Q (Annex D Example D3).",
    f"Column P: the sign circuit of each tenant, {D.SIGN_VA:,.0f} VA (220.14(F); 600.5(A): an outlet at each "
    "entrance, the offices too, whose entrances open off the floor corridors that visitors use, not service "
    f"corridors), and the {D.CONTROLS_VA:.0f} VA lighting controls, EMS and fire/smoke damper circuit. Both are "
    "continuous (600.5(C) for the sign; the controls are always on): 125 % in column Q. KP-101 also the "
    f"{D.HOOD_CP[2]:,.0f} VA {D.HOOD_CP[0]} circuit of the kitchen hood control panel, HCP (hood lights and the "
    "controls that start the exhaust fan and the make-up air unit; not shunt-tripped; an allowance), continuous: "
    "125 % in column Q."]
    for ln in textwrap.wrap(t, 100)]
tn.cell(row=k0, column=8, value="Floor area, show window, sign and display track basis:").font = BOLD
for i, ln in enumerate(_tb):
    tn.cell(row=k0 + 1 + i, column=8, value=ln)

# ------------------------------------------------------------------------------------------------
# House
# ------------------------------------------------------------------------------------------------
hs = sheet("House", "House (owner) loads", ["Tag", "Load", "Connected VA", "Demand VA", "Basis"], [6, 60, 13, 13, 60])
r = 5
for h in D.HOUSE_ROWS:
    put(hs, r, [h["tag"], h["desc"], h["va"], h["demand_va"], h["note"]], inputs=(3,))
    r += 1
put(hs, r, ["Total", "", "", f"=SUM(D5:D{r - 1})"])
HOUSE_TOTAL_ROW = r
fit(hs, 2, range(5, r), cap=60)          # a load longer than the column wraps

# ------------------------------------------------------------------------------------------------
# Service
# ------------------------------------------------------------------------------------------------
sv = sheet("Service", "Building service: 220.84 (21 dwelling units) + Part III (tenants, house)",
           ["Item", "Value", "Basis"], [60, 16, 60])
rows = [
    ("Dwelling units connected load VA (220.84(C))", f"=Units!I{UNITS_TOTAL_ROW}+Units!H{UNITS_TOTAL_ROW}",
     "general loads + heat pump (larger of heat/cool: same unit)"),
    ("Number of units", len(D.UNITS), ""),
    ("Demand factor Table 220.84", D.F_220_84, "21 units"),
    ("Dwelling demand VA", "=B5*B7", ""),
    ("Tenant demand VA", f"=Tenants!Q{TEN_TOTAL_ROW}", "separately metered tenants"),
    ("House demand VA", f"=House!D{HOUSE_TOTAL_ROW}",
     "incl. EV at 125 % (220.14(A) rating via 220.40; 7,200 VA design allowance per space), 25 % of the largest "
     "motor, and the fire-alarm tap ahead of the main"),
    ("Total demand VA", "=B8+B9+B10", ""),
    ("Total demand kVA", "=B11/1000", ""),
    ("Service amps 3-ph 208 V", "=B11/(SQRT(3)*208)", ""),
    ("Service OCPD A (selected)", D.SVC_OCPD, "main fused switch, Class L fuses"),
    ("Service conductors", f"{D.SVC_SETS} sets x 4 x {D.SVC_SIZE} kcmil Cu + EGC/GEC", ""),
    ("Service conductor ampacity A", f"={D.SVC_SETS}*VLOOKUP(\"{D.SVC_SIZE}\",{TRNG},2,FALSE)", "must be >= OCPD"),
    ("Check ampacity >= OCPD", '=IF(B16>=B14,"OK","CHECK")', ""),
    ("Grounding electrode conductor (250.66)", D.GEC, "equivalent area > 1,100 kcmil -> 3/0 Cu"),
    # DOB Electrical Plan Review: NYC EC 110.2(B)(1), installation totaling 1000 kVA or larger, capacity per 110.2(C)
    ("Service capacity: main disconnect kVA = OCPD x 208 V x SQRT(3)", "=B14*208*SQRT(3)/1000",
     "NYC EC 110.2(C)(1): maximum ampere rating of each service disconnecting means at the operating voltage"),   # 19
    ("Fire-alarm service disconnect A (2-pole, 208 V, ahead of the main)", D.SVC_CAP["fa_a"],
     "230.82(5); a service disconnecting means on the common service entrance, so in the 110.2(C)(1) sum"),    # 20
    ("Service capacity: fire-alarm disconnect kVA = A x 208 V", "=B20*208/1000", "NYC EC 110.2(C)(1)"),         # 21
]
for s in D.SVC_CAP["sources"]:
    rows.append((f"{s['name']}: maximum output kVA", s["kva"],
                 "NYC EC 110.2(C)(2): a source other than the service at its maximum kVA output rating (110.2(B) "
                 "names UPS systems, photovoltaic systems and stationary batteries)"))
src_last = 4 + len(rows)
rows += [
    ("Installation total kVA (service capacity + sources)", f"=SUM(B19,B21:B{src_last})", "NYC EC 110.2(B)(1), (C)"),
    ("DOB Electrical Plan Review needed (total >= 1,000 kVA)", f'=IF(B{src_last + 1}>=1000,"YES","NO")',
     "NYC EC 110.2(B)(1), (C): set by the disconnect and source ratings; the demand (B12) does not enter the test"),
    ("Margin under 1,000 kVA", f"=1000-B{src_last + 1}", "kVA"),
    ("Main disconnect rating that would reach 1,000 kVA, A", f"=(1000-B{src_last + 1}+B19)*1000/(208*SQRT(3))",
     "a main switch at or above this rating brings the installation to 1,000 kVA, and so to plan review "
     "(110.2(B)(1)), whatever the demand"),
]
for i, (a, b, c) in enumerate(rows):
    put(sv, 5 + i, [a, b, c], inputs=(2,) if not str(b).startswith("=") else ())

# ------------------------------------------------------------------------------------------------
# Feeders
# ------------------------------------------------------------------------------------------------
fd = sheet("Feeders", "Feeders: conductors, EGC, conduit, voltage drop (Chapter 9 Table 9, pf 0.9)",
           ["Feeder", "From", "Phases", "Load VA", "Amps", "OCPD A", "Sets", "Phase cond.", "EGC", "Conduit (EMT)",
            "Length ft", "R ohm/kft", "X ohm/kft", "Ze = R pf + X sin", "VD %", "Upstream VD %",
            "Service + feeder VD %", "Branch budget %", "Total VD %", "Check <= 5 %", "Ampacity A",
            "Check ampacity (215.2(A)(1), 240.4(B))", "Load A for ampacity", "Note"],
           [9, 9, 6, 10, 8, 7, 5, 8, 6, 8, 8, 8, 8, 9, 7, 8, 9, 8, 8, 8, 9, 12, 10, 60])
r = 5
fidx = {}
for f in D.FEEDERS:
    fidx[f["name"]] = r
    k = "SQRT(3)" if f["phase"] == "3" else "2"
    up = fidx.get(f["from_"])
    if up:
        upstream = f"=Q{up}"
    elif f["from_"] in ("MSB", "Service (line side)"):
        # service-conductor drop, unrounded as design.py chains it (E-502 CUM VD); the fire-alarm tap is at the CT
        # cabinet, at the end of the service conductors, so it starts there too
        upstream = D.SVC_VD
    else:
        upstream = 0
    amps = f"=D{r}/(SQRT(3)*208)" if f["phase"] == "3" else f"=D{r}/208"
    load = amps
    if f["name"].startswith("EL-"):
        amps, load = 88.0, f"=1.25*E{r}"
    elif f["name"] == "EVP":
        amps, load = round(D.EVP_LINE_A, 1), f"=1.25*E{r}"          # heaviest line of the 6/5/5 two-pole layout
    amp_formula = f"=G{r}*VLOOKUP(H{r},{TRNG},2,FALSE)"
    # ampacity >= load, and the OCPD no larger than the ampacity or, up to 800 A, the next standard rating above it
    chk = (f'=IF(AND(U{r}>=W{r}-0.05,OR(F{r}<=U{r},AND(F{r}<=800,F{r}<=SMALL({STD},COUNTIF({STD},"<"&U{r})+1)))),'
           f'"OK","CHECK")'
           if not f["name"].startswith("EL-") else f'=IF(U{r}>=W{r},"OK (430.22)","CHECK")')
    put(fd, r, [f["name"], f["from_"], int(f["phase"]), f["load_va"], amps, f["ocpd"], f["sets"], f["size"], f["egc"],
                f["conduit"], f["length"], f"=VLOOKUP(H{r},{TRNG},4,FALSE)", f"=VLOOKUP(H{r},{TRNG},5,FALSE)",
                f"=L{r}*0.9+M{r}*SQRT(1-0.9^2)", f"={k}*E{r}*K{r}*N{r}/1000/G{r}/208*100", upstream,
                f"=O{r}+P{r}", D.BRANCH_VD, f"=Q{r}+R{r}", f'=IF(S{r}<=5,"OK","CHECK")', amp_formula, chk, load,
                f["note"]],
        inputs=(4, 6, 7, 8, 9, 10, 11))
    if isinstance(upstream, float):
        fd.cell(row=r, column=16).number_format = "0.000"       # the entered service drop, shown as 0.345
    r += 1
fit(fd, 2, range(5, r))

# ------------------------------------------------------------------------------------------------
# Branch-circuit voltage drop (C405.11: service + feeder + branch <= 5 %)
# ------------------------------------------------------------------------------------------------
ZE = "=I{0}*0.9+J{0}*SQRT(1-0.9^2)"
bv = sheet("Branch VD", "Roof heat-pump branch circuits (C405.11)",
           ["Unit", "Panel", "Heat pump tons", f"Load A = tons x {D.HP_KVA_PER_TON:g} kVA / 208 V",
            "MCA A (440.33)", "MOCP A (selected)", "Conductor Cu", "Run ft (one way)", "R ohm/kft", "X ohm/kft",
            "Ze = R pf + X sin", "Branch VD %", "Service + feeder VD % (Feeders col. Q)", "Total VD %",
            "Check branch <= 2 %", "Check total <= 5 %", "Ampacity A (75 C)", "Check ampacity >= MCA (440.32)"],
           [8, 8, 8, 10, 8, 8, 8, 8, 8, 8, 8, 8, 11, 8, 9, 9, 9, 10])
r = 5
for u in D.UNITS:
    c = next(c for c in D.unit_branch_circuits(u) if c["desc"].endswith("(roof)"))
    put(bv, r, [u["number"], u["panel"], u["tons"], f"=C{r}*{D.HP_KVA_PER_TON}*1000/208", f"=1.25*D{r}", c["a"],
                c["wire"], c["run_ft"], f"=VLOOKUP(G{r},{TRNG},4,FALSE)", f"=VLOOKUP(G{r},{TRNG},5,FALSE)",
                ZE.format(r), f"=2*D{r}*H{r}*K{r}/1000/208*100", f"=Feeders!Q{fidx[u['panel']]}", f"=L{r}+M{r}",
                f'=IF(L{r}<={D.BRANCH_VD},"OK","CHECK")', f'=IF(N{r}<=5,"OK","CHECK")',
                f"=VLOOKUP(G{r},{TRNG},2,FALSE)", f'=IF(Q{r}>=E{r},"OK","CHECK")'], inputs=(3, 6, 7, 8))
    r += 1
put(bv, r, ["Worst", "", "", "", "", "", "", "", "", "", "", f"=MAX(L5:L{r - 1})", "", f"=MAX(N5:N{r - 1})"])
for col in (1, 12, 14):
    bv.cell(row=r, column=col).font = BOLD
# LP-EM: branch circuits on the inverter output. Route lengths and conductors come from data/panels.json.
e0 = r + 3
bv.cell(row=e0, column=1, value="LP-EM branch circuits (C405.11)").font = Font(bold=True, size=12)
put(bv, e0 + 1, ["Circuit", "Panel", "VA", "Load A", "Amp-ft to the worst luminaire (sum of I x L on its path)",
                 "Fuse A", "Conductor Cu", "Run ft to the worst luminaire (one way)", "R ohm/kft",
                 "X ohm/kft", "Ze = R pf + X sin", "VD %", "Upstream VD %", "Total VD %",
                 "Check branch <= 2 % (feeder row: service + feeders <= 3 %)", "Check total <= 5 %",
                 "VD % in panels.json (LTG-01)", "Check VD % = panels.json"])
for col in range(1, 19):
    bv.cell(row=e0 + 1, column=col).font = BOLD
HEADS.append((bv, e0 + 1, 45))
eli_out = next(c for c in PAN["ELI-1"]["circuits"] if c["kind"] == "feeder")
fr = e0 + 2
put(bv, fr, ["ELI-1 output feeder to LP-EM, at the inverter's full output", "ELI-1", eli_out["va"],
             f"=C{fr}/(SQRT(3)*208)", "", eli_out["a"], eli_out.get("wire", "10"), eli_out.get("run_ft", ""),
             f"=VLOOKUP(G{fr},{TRNG},4,FALSE)", f"=VLOOKUP(G{fr},{TRNG},5,FALSE)", ZE.format(fr),
             f"=SQRT(3)*D{fr}*H{fr}*K{fr}/1000/208*100", f"=Feeders!Q{fidx['ELI-1']}", f"=L{fr}+M{fr}",
             f'=IF(N{fr}<={5 - D.BRANCH_VD},"OK","CHECK")', ""], inputs=(3, 6, 7, 8))
r = fr + 1
for c in PAN["LP-EM"]["circuits"]:
    if c["kind"] != "ltg":
        continue
    if c.get("run_ft") is None:
        put(bv, r, [c["desc"], "LP-EM", c["va"], f"=C{r}/120", "", c["a"], c.get("wire", ""), "no route length",
                    "", "", "", "", f"=N{fr}", "", "not checked", "not checked", ""])
    else:
        aft = c.get("amp_ft")
        put(bv, r, [c["desc"], "LP-EM", c["va"], f"=C{r}/120", aft if aft is not None else f"=D{r}*H{r}", c["a"],
                    c.get("wire", "12"), c["run_ft"], f"=VLOOKUP(G{r},{TRNG},4,FALSE)",
                    f"=VLOOKUP(G{r},{TRNG},5,FALSE)", ZE.format(r), f"=2*E{r}*K{r}/1000/120*100", f"=N{fr}",
                    f"=L{r}+M{r}", f'=IF(L{r}<={D.BRANCH_VD},"OK","CHECK")', f'=IF(N{r}<=5,"OK","CHECK")',
                    c.get("vd_pct", ""), f'=IF(ABS(L{r}-Q{r})<=0.02,"OK","CHECK")' if c.get("vd_pct") else ""],
            inputs=(3, 5, 7, 8))
    r += 1
put(bv, r, ["Worst", "", "", "", "", "", "", "", "", "", "", f"=MAX(L{fr + 1}:L{r - 1})", "",
            f"=MAX(N{fr + 1}:N{r - 1})"])
for col in (1, 12, 14):
    bv.cell(row=r, column=col).font = BOLD
fit(bv, 1, range(fr, r))                 # each circuit's name in full
for i, t in enumerate([
        "Method (all three tables): Chapter 9 Table 9 effective Z for copper in steel conduit at pf 0.9, Ze = R x 0.9 "
        "+ X x 0.436. Service and feeder drops from the Feeders sheet (column Q). C405.11 limit 5 % combined; design "
        f"budget {D.BRANCH_VD:g} % for the branch circuit.",
        "Roof heat-pump circuits: 2-wire 208 V, VD % = 2 x I x L x Ze / (1000 x 208) x 100, I at the assumed "
        f"outdoor-unit input ({D.HP_KVA_PER_TON:g} kVA per ton); run from the unit panel to the riser, up to the "
        "roof, 20 ft across the roof and both drops (design.py hp_branch_len).",
        "LP-EM circuits: 2-wire 120 V. Route (calcs/panels.py em_route): home run from LP-EM to the nearest "
        "luminaire, rectilinear plus the rise between levels, then a rectilinear minimum spanning tree through the "
        "luminaires; each segment carries the current of the luminaires beyond it. VD % = 2 x Ze x amp-ft / "
        "(1000 x 120) x 100, amp-ft being the sum of I x L over the segments on the path to the worst luminaire.",
        "LP-EM upstream: the service, HDP and ELI-1 input feeder drops plus the ELI-1 output feeder at the inverter's "
        "full rated output. Counting the supply drop through the inverter (bypass or line-interactive operation) is "
        "the worst case; on battery the inverter regulates its own output.",
        # the KP-101 table's method in two rows: a note runs on past the table and the widest sets the printed
        # page's width (fitToWidth), so neither is longer than the LP-EM route note above
        "KP-101 kitchen roof equipment (E-202 note): 208 V, VD % = 2 x I x L x Ze / (1000 x 208) x 100 for the "
        "1-phase circuit, SQRT(3) x I x L x Ze / (1000 x 208) x 100 for the 3-phase ones, I at the load's VA.",
        "KP-101 kitchen roof runs: from KP-101 to the circuits' own chase at the hood alcove, up it to the roof (R2), "
        "across the roof to the unit, and both 9 ft drops (design.py kitchen_roof_circuits); the conductor upsized "
        f"where the branch drop would pass {D.BRANCH_VD:g} %."]):
    bv.cell(row=r + 2 + i, column=1, value=t)
# KP-101: the kitchen equipment on the roof over Cafe Kitchen 102 (design.KITCHEN_ROOF), as the roof heat pumps above,
# its title two rows under the notes
k0 = bv.max_row + 3
bv.cell(row=k0, column=1, value="KP-101 kitchen roof equipment branch circuits (C405.11)").font = Font(bold=True,
                                                                                                    size=12)
put(bv, k0 + 1, ["Circuit", "Panel", "VA", "Load A", "Phases", "Breaker A", "Conductor Cu", "Run ft (one way)",
                 "R ohm/kft", "X ohm/kft", "Ze = R pf + X sin", "Branch VD %", "Service + feeder VD % (Feeders col. Q)",
                 "Total VD %", "Check branch <= 2 %", "Check total <= 5 %", "VD % in design.json",
                 "Check VD % = design.json", "Ampacity A (75 C)", "Check ampacity >= breaker"])
for col in range(1, 21):
    bv.cell(row=k0 + 1, column=col).font = BOLD
    bv.cell(row=k0 + 1, column=col).alignment = Alignment(wrap_text=True, vertical="center")
# the header row tall enough for five lines of bold 11 pt (13 pt a line and 6 pt), which the feeder drop's header in
# column M takes; columns S and T, which only this table uses, as wide as their longest word ("Ampacity")
bv.row_dimensions[k0 + 1].height = 71
for col in ("S", "T"):
    bv.column_dimensions[col].width = 11
r = k0 + 2
for c in D.kitchen_roof_circuits():
    ph = 3 if c["poles"] == 3 else 1
    put(bv, r, [f"{c['tag']} {c['desc']} (roof)", "KP-101", c["va"],
                f"=C{r}/(SQRT(3)*208)" if ph == 3 else f"=C{r}/208", ph, c["a"], c["wire"], c["run_ft"],
                f"=VLOOKUP(G{r},{TRNG},4,FALSE)", f"=VLOOKUP(G{r},{TRNG},5,FALSE)", ZE.format(r),
                (f"=SQRT(3)*D{r}*H{r}*K{r}/1000/208*100" if ph == 3 else f"=2*D{r}*H{r}*K{r}/1000/208*100"),
                f"=Feeders!Q{fidx['KP-101']}", f"=L{r}+M{r}", f'=IF(L{r}<={D.BRANCH_VD},"OK","CHECK")',
                f'=IF(N{r}<=5,"OK","CHECK")', c["vd_pct"], f'=IF(ABS(L{r}-Q{r})<=0.02,"OK","CHECK")',
                f"=VLOOKUP(G{r},{TRNG},2,FALSE)", f'=IF(S{r}>=F{r},"OK","CHECK")'], inputs=(3, 6, 7, 8))
    r += 1
put(bv, r, ["Worst", "", "", "", "", "", "", "", "", "", "", f"=MAX(L{k0 + 2}:L{r - 1})", "",
            f"=MAX(N{k0 + 2}:N{r - 1})"])
for col in (1, 12, 14):
    bv.cell(row=r, column=col).font = BOLD

# ------------------------------------------------------------------------------------------------
# Fault current
# ------------------------------------------------------------------------------------------------
ft = sheet("Fault", "Available fault current, Bussmann point-to-point (3-ph bolted; 1-ph L-L for unit feeders)",
           ["Location", "From", "I upstream A", "Phases", "Length ft", "Size", "Sets", "C (steel)", "f",
            "M = 1/(1+f)", "I fault A", "Equipment rating kA (selected)", "Check rating >= fault"],
           [12, 12, 12, 6, 8, 7, 5, 8, 8, 8, 11, 12, 10])
put(ft, 5, ["Utility (Con Ed)", "", D.UTIL_FAULT, 3, "", "", "", "", "", "", "=C5", "", ""], inputs=(3,))
put(ft, 6, ["MSB", "Utility", "=K5", 3, D.SERVICE_LEN, D.SVC_SIZE, D.SVC_SETS, f"=VLOOKUP(F6,{TRNG},6,FALSE)",
            "=SQRT(3)*E6*C6/(H6*G6*208)", "=1/(1+I6)", "=C6*J6", 200, '=IF(L6*1000>=K6,"OK","CHECK")'],
    inputs=(5,))
put(ft, 7, ["FA disconnect (tap ahead of the main)", "MSB", "=K6", 3, "", "", "", "", "", "", "=C7", 200,
            '=IF(L7*1000>=K7,"OK","CHECK")'])
frow = {"MSB": 6}
r = 8
for f in D.FEEDERS:
    if not f.get("isc_a"):
        continue
    src = f["from_"] if f["from_"] in frow else "MSB"
    ph3 = f["phase"] == "3"
    iup = f"=K{frow[src]}" if ph3 else f"=K{frow[src]}*0.866"
    k = "SQRT(3)" if ph3 else "2"
    rating = D.EQUIP_AIC[f["name"]] / 1000
    put(ft, r, [f["name"], src, iup, int(f["phase"]), f["length"], f["size"], f["sets"],
                f"=VLOOKUP(F{r},{TRNG},6,FALSE)", f"={k}*E{r}*C{r}/(H{r}*G{r}*208)", f"=1/(1+I{r})", f"=C{r}*J{r}",
                rating, f'=IF(L{r}*1000>=K{r},"OK","CHECK")'], inputs=(5, 12))
    frow[f["name"]] = r
    r += 1
fit(ft, 1, range(5, r))
ft.cell(row=r + 1, column=1, value=("Single-phase unit feeders: line-to-line fault taken as 0.866 x the 3-phase "
                                    "value at the meter center, then the 1-phase point-to-point factor (2 L I / C n V)."))
ft.cell(row=r + 2, column=1, value=("Ratings: MSB 200 kA; every other bus fully rated at the next standard rating "
                                    "above its fault current (minimum 10 kA): " + ", ".join(
                                        f"{n} {D.EQUIP_AIC[n] // 1000} kA" for n in ("MC-R", "MC-C", "HDP", "EVP"))
                                    + ". Breakers in MC-R and MC-C carry the meter-center rating (110.9)."))

# ------------------------------------------------------------------------------------------------
# EV and PV
# ------------------------------------------------------------------------------------------------
ep = sheet("EV_PV", "EV charging (BC 406.4.10, LL55/2024) and on-site PV (NYCECC C405.15.1)",
           ["Item", "Value", "Basis"], [60, 16, 70])
pv = D.summary()["pv"]
# the size that 125 % of the inverter current alone would give, where 240.4(D) keeps it off the PV breaker
_amp_only = nec.wire_for_ampacity(1.25 * D.PV_INV_A, "14")
PV_WHY = (f"(D) limits #{_amp_only} Cu to {nec.SMALL_OCPD[_amp_only]} A, so #{D.PV_WIRE} on the {D.PV_OCPD} A breaker"
          if _amp_only != D.PV_WIRE and D.PV_OCPD > nec.SMALL_OCPD.get(_amp_only, D.PV_OCPD) else "")
rows = [
    ("Garage parking spaces", len(D.ARCH["parking"]), "architectural model"),                                   # 5
    ("Level 2 stations required (>= 20 %)", "=ROUNDUP(B5*0.2,0)", "BC 406.4.10 (LL55/2024)"),                     # 6
    ("Spaces able to support EVSE required (>= 60 %, stations included)", "=ROUNDUP(B5*0.6,0)", "BC 406.4.10"),  # 7
    ("Level 2 stations provided", D.N_EVSE, "EVSE 32 A on 40 A 2-pole circuits"),                                  # 8
    ("EV-capable spaces provided (40 A circuit capacity, raceway, box)", D.N_EV_CAPABLE, "owner's brief"),         # 9
    ("Check stations", '=IF(B8>=B6,"OK","CHECK")', ""),                                                             # 10
    ("Check stations + EV-capable (share of spaces)", '=IF(B8+B9>=B7,"OK "&TEXT((B8+B9)/B5,"0%"),"CHECK")', ""),  # 11
    ("EVSE load per space VA", D.EVSE_VA,
     f"design allowance, above the 220.14(A) rating {D.EVSE_A} A x 208 V = {D.EVSE_A * 208:,} VA (via 220.40); "
     "7,200 VA is the NEC 2023 220.57 value, not adopted in NYC"),                                                # 12
    ("EV load VA (stations + capable, no load management)", "=(B8+B9)*B12", "625.42 EVEMS could reduce this"),     # 13
    ("EV demand at 125 % VA (continuous, 625.42)", "=B13*1.25", "House sheet"),                                    # 14
    (f"EVP heaviest line A x 1.25 ({'/'.join(map(str, D.EV_PAIRS))} two-pole circuits on A-B/B-C/C-A)",
     f"=B12/208*SQRT({D.EV_PAIRS[0]}^2+{D.EV_PAIRS[2]}^2+{D.EV_PAIRS[0]}*{D.EV_PAIRS[2]})*1.25",
     "line current of line-to-line loads 120 degrees apart"),                                                     # 15
    ("EVP feeder OCPD A", D.FEEDER_BY_NAME["EVP"]["ocpd"], "Feeders sheet"),                                       # 16
    ("Check EVP OCPD >= heaviest line load", '=IF(B16>=B15,"OK","CHECK")', "215.3, 408.30"),                       # 17
    ("Gross conditioned floor area, all floors ft2", f"={'+'.join(str(round(v, 1)) for v in pv['conditioned'].values())}",
     "Levels 1-5 gross areas (area scheme 'Gross Building')"),                                                     # 18
    ("Three largest floors ft2", pv["three_largest_ft2"], "C405.15.1 cap"),                                        # 19
    ("FLRA ft2 = min(all floors, three largest)", "=MIN(B18,B19)", "C405.15.1, Eq. 4-11"),                          # 20
    ("On-site PV required without an exception, kW DC = 0.75 W/ft2 x FLRA", "=0.75*B20/1000", "C405.15.1"),        # 21
    ("Roof: green roof at R2 ft2", D.ROOF_GREEN, "area 'Green Roof Gross'"),                                        # 22
    ("Roof: occupied terraces at L5 ft2", D.ROOF_TERRACE, "areas 'Outdoor Area' (green roof, private patio)"),      # 23
    ("Roof: upper (bulkhead) roofs ft2", D.ROOF_UPPER, "areas 'Roof 1-4 Gross'"),                                   # 24
    ("Share of the roof that is vegetated or occupied terrace", "=(B22+B23)/(B22+B23+B24)",
     "C405.15.1 exception 2: more than 80 %"),                                                                     # 25
    ("Exception 2 applies, so the building complies with C405.15.2", '=IF(B25>0.8,"YES","NO")', ""),               # 26
    ("Voluntary on-site array: modules on the upper roofs", D.PV_MODULES,
     f"about {D.PV_MODULES * D.PV_MODULE_FT2:,.0f} ft2 of panels on {D.ROOF_UPPER:,.0f} ft2 of upper roofs"),       # 27
    ("Module W (assumed)", D.PV_MODULE_W, ""),                                                                     # 28
    ("Array kW DC", "=B27*B28/1000", ""),                                                                          # 29
    ("Annual yield kWh per kW DC (assumed)", D.PV_YIELD, "fixed tilt, New York City"),                             # 30
    ("IREon: annual on-site generation kWh", "=B29*B30", "Eq. 4-11"),                                              # 31
    ("TREoff = (1.35 kWh/W x 0.75 W/ft2 x FLRA - IREon) x 15, kWh procured off-site",
     '=IF(B26="YES",MAX(0,(1.35*0.75*B20-B31)*15),0)', "C405.15.2, Eq. 4-11; owner's attestation"),                # 32
    ("Inverter kW AC (208 V 3-ph)", D.PV_INV_KW, "one string inverter"),                                           # 33
    ("Inverter output A", "=B33*1000/(SQRT(3)*208)", ""),                                                          # 34
    ("PV breaker A = 125 % (705.12)", D.PV_OCPD, "backfed breaker at the far end of the HDP bus"),               # 35
    ("HDP bus A", D.HDP_BUS, "load side of the house CT meter"),                                                   # 36
    ("HDP supply OCPD A (Class L fuses in the MSB)", D.HDP_OCPD, ""),                                              # 37
    ("120 % rule: 125 % of inverter current + supply OCPD <= 1.2 x bus", '=IF(1.25*B34+B37<=1.2*B36,"OK","CHECK")',
     "705.12(B)(3)(2)"),                                                                                          # 38
    # PV output circuit, breaker to inverter (design.py PV_WIRE, PV_EGC; E-501)
    ("PV output circuit conductors", f"#{D.PV_WIRE} Cu + #{D.PV_EGC} EGC", "EGC: Table 250.122 on the breaker"),  # 39
    ("PV output conductor ampacity A", f'=VLOOKUP("{D.PV_WIRE}",{TRNG},2,FALSE)', "Table 310.16, 75 C"),           # 40
    ("Check ampacity >= 125 % of inverter output A and >= breaker A", '=IF(AND(B40>=1.25*B34,B40>=B35),"OK","CHECK")',
     "705.28(B); 240.4" + PV_WHY),                                                                                # 41
]
for i, (a, b, c) in enumerate(rows):
    put(ep, 5 + i, [a, b, c], inputs=(2,) if b != "" and not str(b).startswith("=") else ())
ep.cell(row=25, column=2).number_format = "0.0%"
ep.cell(row=32, column=2).number_format = "#,##0"
fit(ep, 1, range(5, 5 + len(rows)))

# ------------------------------------------------------------------------------------------------
# Coordination
# ------------------------------------------------------------------------------------------------
co = sheet("Coordination", "Overcurrent coordination: devices checked (shown on E-501)",
           ["Upstream device", "Downstream device", "Method", "Ratio / result", "Required", "Check"],
           [30, 30, 40, 14, 14, 10])
_FB = D.FEEDER_BY_NAME


def _fuse(n, cls=None):
    cls = cls or ("L" if _FB[n]["ocpd"] > 600 else "J")          # Class J fuses stop at 600 A
    return f"{n} feeder {_FB[n]['ocpd']} A Class {cls} fuse"


_MAIN = f"MSB main {D.SVC_OCPD} A Class L fuse"
# LP-EM branch fuses as circuited in the model (data/place.json): the largest one sets the ratio
LPEM_A = max(c["a"] for c in PLC if c["panel"] == "LP-EM" and c["kind"] != "feeder")
ELI_OUT_A = next((c["a"] for c in PLC if c["panel"] == "ELI-1" and c["kind"] == "feeder"), 30)
_LPEM = f"LP-EM branch {LPEM_A} A Class J fuses (largest in the model circuits)"
# the service device (1200 A or more) and the next device below it, at 0.1 s and above
_SVC_COORD = "NYC EC 230.96; fuse selectivity ratio table"
_ELI_IN = f"HDP {_FB['ELI-1']['ocpd']} A Class J fuse (ELI-1 input)"
pairs = [
    (_MAIN, _fuse("HDP", "L"), _SVC_COORD, f"={D.SVC_OCPD}/{_FB['HDP']['ocpd']}", 2.0),
    (_MAIN, _fuse("MC-R", "L"), _SVC_COORD, f"={D.SVC_OCPD}/{_FB['MC-R']['ocpd']}", 2.0),
    (_MAIN, _fuse("MC-C"), _SVC_COORD, f"={D.SVC_OCPD}/{_FB['MC-C']['ocpd']}", 2.0),
    (_fuse("HDP", "L"), _fuse("EVP"), "fuse selectivity ratio table (L to J)",
     f"={_FB['HDP']['ocpd']}/{_FB['EVP']['ocpd']}", 2.0),
    (_fuse("HDP", "L"), f"EL-1 / EL-2 {D.ELEV_FUSE} A Class J time-delay fuses",
     "620.62: two driving-machine disconnects on one source; ratio table (L to J)",
     f"={_FB['HDP']['ocpd']}/{D.ELEV_FUSE}", 2.0),
    (f"ELI-1 output {ELI_OUT_A} A Class J fuse", _LPEM,
     "700.32 emergency system, inverter on battery; ratio table (J to J)", f"={ELI_OUT_A}/{LPEM_A}", 2.0),
    (_ELI_IN, _LPEM, "700.32 emergency system, normal operation through the inverter; ratio table (J to J)",
     f"={_FB['ELI-1']['ocpd']}/{LPEM_A}", 2.0),
    (_fuse("HDP", "L"), _ELI_IN, "700.32 (inverter input side); ratio table (L to J)",
     f"={_FB['HDP']['ocpd']}/{_FB['ELI-1']['ocpd']}", 2.0),
]
for i, (a, b, m, rr, req) in enumerate(pairs):
    put(co, 5 + i, [a, b, m, rr, req, f'=IF(D{5 + i}>=E{5 + i},"OK","CHECK")'])
for col in (1, 2, 3):
    fit(co, col, range(5, 5 + len(pairs)))
co.cell(row=6 + len(pairs), column=1, value=("Ratio requirement taken as 2:1 for Class L and Class J time-delay fuses (typical "
                                 "of manufacturers' published selectivity-ratio tables); confirm against the chosen "
                                 "manufacturer's table at submittal."))
co.cell(row=7 + len(pairs), column=1, value=("Time-current overlay (calcs/tcc.png): main 2500 A fuse and the HDP 1000 A feeder "
                                 "fuse, drawn from generic Class L curve shapes; replace with the manufacturer's "
                                 "published curves at submittal. Breakers downstream of the meter centers are not "
                                 "claimed selective."))
co.cell(row=8 + len(pairs), column=1, value=("ELI-1 has a non-automatic input switch, not a breaker: its input "
                                 "overcurrent device is the 30 A Class J fuse in HDP, so that fuse is checked against "
                                 "the LP-EM branch fuses as well as the inverter output fuse. LP-EM fuse rating read "
                                 "from the model circuits (data/place.json)."))

# ------------------------------------------------------------------------------------------------
# Lighting
# ------------------------------------------------------------------------------------------------
lg = sheet("Lighting", "Interior lighting power, space-by-space method (NYCECC Table C405.3.2(2))",
           ["Room", "Space type", "Luminaire", "Qty", "W each", "Watts", "Area ft2", "Allowance W/ft2",
            "Allowance W", "Design W/ft2", "Avg fc (calc)", "Min fc", "Target fc"],
           [7, 30, 8, 6, 7, 8, 9, 10, 10, 9, 9, 8, 8])
from photometry import TYPES  # noqa: E402
TRK_W_LF = 8.0          # C405.3.1, TRK: the luminaires' wattage, but not less than 8 W per linear foot of track
r = 5
row_of = {}
for s in LT["spaces"] + LT["stairs"]:
    row_of[s["number"]] = r
    put(lg, r, [s["number"], s["space"], s["type"], s["count"], TYPES[s["type"]]["w"], f"=D{r}*E{r}", s["area"],
                s["lpd_allow"], f"=G{r}*H{r}", f"=F{r}/G{r}", s.get("avg_fc", ""), s.get("min_fc", ""),
                s.get("target_fc", "")], inputs=(4, 5, 7))
    r += 1
GT = r                  # general lighting total
put(lg, GT, ["General lighting total", "", "", "", "", f"=SUM(F5:F{GT - 1})", f"=SUM(G5:G{GT - 1})", "",
             f"=SUM(I5:I{GT - 1})", f"=F{GT}/G{GT}"])
put(lg, GT + 1, ["General lighting, percent of the space-by-space allowance", "", "", "", "", f"=F{GT}/I{GT}"])
lg.cell(row=GT + 1, column=6).number_format = "0.0%"
# Retail accent track in the stores, C405.3.2.2.1 item 1: the extra allowance is the accent TRK (Eq 4-9) or Eq 4-10,
# whichever is less. TRK is the luminaires' wattage but not less than 8 W/lf of track, or a current limiter's rating.
A0 = GT + 3
put(lg, A0, ["Room", "Retail accent track (C405.3.2.2.1 item 1)", "Luminaire", "Heads", "W each", "TRK W (Eq 4-9)",
             "Track ft", "Heads W", "Allowance W", "8 W/lf x track", "Limiter W", "Check TRK"])
for col in range(1, 13):
    lg.cell(row=A0, column=col).font = BOLD
HEADS.append((lg, A0, 15))
ra = A0 + 1
ACC_ROW = {}
for a in LT["accent"]:
    put(lg, ra, [a["number"], "display, sales area", a["type"], a["count"], TYPES[a["type"]]["w"],
                 a.get("trk_w", a["watts"]), a.get("track_ft", 0), f"=D{ra}*E{ra}", "", f"={TRK_W_LF:g}*G{ra}",
                 a.get("limiter_w") or 0,
                 f'=IF(OR(F{ra}>=MAX(H{ra},J{ra})-0.5,AND(K{ra}>0,ABS(F{ra}-K{ra})<0.5)),"OK","CHECK")'],
        inputs=(4, 5, 6, 7, 11))
    ACC_ROW[a["number"]] = ra
    ra += 1
AT = ra                 # accent total
# a store's display track on the Tenants sheet (column F) is its limiter cell here: one set of current-limiter ratings
# for the feeder (NEC 220.43(B) exception) and for TRK (Eq 4-9)
for t in D.TENANT:
    refs = [f"Lighting!K{ACC_ROW[n]}" for n in t["rooms"] if n in ACC_ROW]
    if refs:
        tc = tn.cell(row=TEN_ROW[t["panel"]], column=6, value="=" + "+".join(refs))
        tc.fill = PatternFill(fill_type=None)
stores = [a["number"] for a in LT["accent"]]
put(lg, AT, ["Retail accent total", "", "", f"=SUM(D{A0 + 1}:D{AT - 1})", "", f"=SUM(F{A0 + 1}:F{AT - 1})",
             f"=SUM(G{A0 + 1}:G{AT - 1})", f"=SUM(H{A0 + 1}:H{AT - 1})"])
if all(n in row_of for n in stores):
    area = "+".join(f"G{row_of[n]}" for n in stores)
    put(lg, AT + 1, [f"Retail Area 1, sales floor of {', '.join(stores)}, ft2", "", "", "", "", "", f"={area}"])
    put(lg, AT + 2, [f"Eq 4-10: {nycecc.RETAIL_EXTRA_BASE_W:,.0f} W + {nycecc.RETAIL_EXTRA_W_FT2[1]:.2f} W/ft2 x "
                     "Retail Area 1", "", "", "", "", "", "", "",
                     f"={nycecc.RETAIL_EXTRA_BASE_W:g}+{nycecc.RETAIL_EXTRA_W_FT2[1]:g}*G{AT + 1}"])
else:
    put(lg, AT + 1, ["Retail Area 1 (stores not in the space table)"])
    put(lg, AT + 2, ["Eq 4-10 additional allowance (LTG-01)", "", "", "", "", "", "", "",
                     LT["retail_extra_allowance"]], inputs=(9,))
put(lg, AT + 3, ["Retail accent allowance used = MIN(TRK, Eq 4-10)", "", "", "", "", "", "", "",
                 f"=MIN(F{AT},I{AT + 2})"])
TC = AT + 5
put(lg, TC, ["TCLP = general + TRK (Eq 4-9)", "", "", "", "", f"=F{GT}+F{AT}"])
put(lg, TC + 1, ["Interior lighting power allowance = space-by-space + retail accent allowance used", "", "", "",
                 "", "", "", "", f"=I{GT}+I{AT + 3}"])
put(lg, TC + 2, ["Percent of allowance", "", "", "", "", f"=F{TC}/I{TC + 1}"])
lg.cell(row=TC + 2, column=6).number_format = "0.0%"
put(lg, TC + 3, ["Compliance (C405.3)", "", "", "", "", f'=IF(F{TC}<=I{TC + 1},"COMPLIES","DOES NOT COMPLY")'])
end = TC + 3
if "allowance_total_w" in LT:
    end = TC + 4
    put(lg, end, ["Cross-check: TCLP and allowance in LTG-01 (data/lighting.json)", "", "", "", "", LT["tclp_w"],
                  "", "", LT["allowance_total_w"], "", "",
                  f'=IF(AND(ABS(F{end}-F{TC})<=1,ABS(I{end}-I{TC + 1})<=1),"OK","CHECK")'])
    for col in (6, 9):
        lg.cell(row=end, column=col).number_format = "#,##0"        # as the TCLP and allowance it checks
ex = LT["exterior"]
r2 = end + 3
lg.cell(row=r2, column=1, value="Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))").font = BOLD
# each area over columns A and B (a long name wraps there), the basis of its allowance after the allowance (J to M)
put(lg, r2 + 1, ["Area", "", "Luminaire", "Qty", "W each", "Watts", "", "", "Allowance W", "Basis"])
for i, it in enumerate(ex["items"]):
    put(lg, r2 + 2 + i, [it["area"], "", it["type"], it["count"], TYPES[it["type"]]["w"],
                         f"=D{r2 + 2 + i}*E{r2 + 2 + i}", "", "", it["allowance"], it["basis"]])
e_last = r2 + 1 + len(ex["items"])
HEADS.append((lg, r2 + 1, 15))
for rr in range(r2 + 1, e_last + 1):
    span(lg, rr, 1, 2, wrap=True)
    span(lg, rr, 10, 13, wrap=True)
put(lg, e_last + 1, ["Base site allowance", "", "", "", "", "", "", "", ex["base_allowance"]])
put(lg, e_last + 2, ["Total", "", "", "", "", f"=SUM(F{r2 + 2}:F{e_last})", "", "", f"=SUM(I{r2 + 2}:I{e_last + 1})"])

for hw, hr, hl in HEADS:             # with the columns as wide as the sheets made them
    head(hw, hr, hl)
for w in wb.worksheets:
    w.sheet_view.zoomScale = 90
    w.page_setup.orientation = "landscape"
    w.page_setup.fitToWidth = 1
    w.page_setup.fitToHeight = 0
    w.sheet_properties.pageSetUpPr.fitToPage = True
    w.oddFooter.center.text = "CALC-01  &A  page &P of &N   " + NOTE
# the Fault sheet on one page, its notes under the table: its notes set the width of the page, and as the columns move
# against the end of the notes the width-fitted size moves by up to a column, enough to push the notes onto a page of
# their own; fitted to one page tall as well, the size is the smaller of the two
ft.page_setup.fitToHeight = 1
wb.save(OUT)
print("wrote", OUT)


# Display formats for the formula cells. openpyxl writes formulas without their results, so the size of a result is
# known only after a calculation: when LibreOffice is on the PATH, calculate a copy and give each formula cell still
# in General a number format by the size of its result (2,290 rather than 2290.2410446778). Values, formulas and the
# entered constants are unchanged.
def size_format(v):
    a = abs(v)
    if a == 0 or abs(v - round(v)) < 1e-9 or a >= 1000:
        return "#,##0"
    if a >= 100:
        return "#,##0.0"
    if a >= 1:
        return "0.00"
    if a >= 0.01:
        return "0.00#"
    return "0.0000#"


SOFFICE = shutil.which("soffice")
vals = None
if SOFFICE:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([SOFFICE, f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--calc", "--convert-to",
                        "xlsx", "--outdir", tmp, OUT], capture_output=True, timeout=600)
        calc = os.path.join(tmp, os.path.basename(OUT))
        if os.path.exists(calc):
            vals = load_workbook(calc, data_only=True)
            n = 0
            for w in wb.worksheets:
                vw = vals[w.title]
                for row in w.iter_rows():
                    for c in row:
                        if not (isinstance(c.value, str) and c.value.startswith("=")) or c.number_format != "General":
                            continue
                        v = vw[c.coordinate].value
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            c.number_format = size_format(v)
                            n += 1
            wb.save(OUT)
            print("number formats set on", n, "formula cells")

# every label and value of CALC-01.pdf in full (the formula results only when LibreOffice calculated them above)
cut = print_check(vals)
print(f"print check: {len(cut)} cells cut" + ("" if vals is not None else " (formula results not checked)"))
for c in cut:
    print("   cut:", c)
