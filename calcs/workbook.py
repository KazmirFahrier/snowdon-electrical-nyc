"""CALC-01: calculation workbook (Excel, live formulas) built from calcs/design.py.

Every computed column is an Excel formula on the inputs in the same row and the code tables on the
"Tables" sheet, so a reviewer can change an input and watch the result move. design.py is the source
of the selections (breaker, conductor, conduit); the workbook re-derives the numbers behind them and
flags any row where its own result disagrees with the selection.

Run: python3 calcs/workbook.py   -> calcs/CALC-01.xlsx (then soffice converts it to PDF)
"""
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import nec  # noqa: E402

ROOT = D.ROOT
OUT = os.path.join(ROOT, "calcs", "CALC-01.xlsx")
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))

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
    return ws


def put(ws, r, values, inputs=()):
    for i, v in enumerate(values, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.border = BOX
        if i in inputs:
            c.fill = INFILL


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
    ("House: owner loads, elevators (620.14), motors (430.24), EV (220.57)", None),
    ("Service: building demand (220.84 + Part III), service size, DOB 1,000 kVA check", None),
    ("Feeders: conductor, EGC, conduit, voltage drop (C405.11: 5 % combined)", None),
    ("Fault: available fault current at each panel (point to point) and equipment ratings", None),
    ("EV_PV: LL55/2024 charging count, NYCECC C405.15.1 PV size and the 705.12 120 % rule", None),
    ("Coordination: main and feeder overcurrent devices checked (selectivity ratio and time-current overlay)", None),
    ("Lighting: space-by-space interior lighting power (C405.3.2) and exterior allowance (C405.5)", None),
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
tb.cell(row=r0, column=1, value="Table 220.84(B) demand factor (excerpt)").font = BOLD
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

# ------------------------------------------------------------------------------------------------
# Criteria
# ------------------------------------------------------------------------------------------------
cr = sheet("Criteria", "Design criteria and assumptions", ["#", "Item"], [5, 150])
for i, a in enumerate(D.ASSUMPTIONS, 1):
    put(cr, 4 + i, [i, a])
    cr.cell(row=4 + i, column=2).alignment = Alignment(wrap_text=True)
extra = [
    "Voltage drop design budget: branch circuits 2 %, service + feeders 3 % (C405.11 limit 5 % combined).",
    "Conductor selection: 240.4(B) next-size-up rule up to 800 A; 75 C column; parallel sets 1/0 and larger (310.10(G)).",
    "Equipment grounding conductors: Table 250.122, increased in proportion where phase conductors were "
    "upsized for voltage drop (250.122(B)).",
    "Fault current: Con Edison network, 200 kA assumed at the service termination (EO-2080 design value); "
    "infinite-bus point-to-point method, motor contribution neglected (conservative at 208 V networks it is small "
    "next to 200 kA).",
]
for j, a in enumerate(extra, len(D.ASSUMPTIONS) + 1):
    put(cr, 4 + j, [j, a])
    cr.cell(row=4 + j, column=2).alignment = Alignment(wrap_text=True)

# ------------------------------------------------------------------------------------------------
# Units: 220.82
# ------------------------------------------------------------------------------------------------
un = sheet("Units", "Dwelling units: NEC 220.82 optional calculation (each unit), 120/208 V 1-phase 3-wire",
           ["Unit", "Level", "Area ft2 (incl. loft)", "General ltg 3 VA/ft2 (220.14(J))", "Small appl. + laundry VA",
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

# ------------------------------------------------------------------------------------------------
# Tenants
# ------------------------------------------------------------------------------------------------
tn = sheet("Tenants", "Commercial tenants: NEC Part III (separately metered, Admin Code 28-311.2)",
           ["Panel", "Use", "Area ft2", "Ltg VA/ft2 (T220.12)", "Lighting VA", "Receptacles (180 VA)",
            "Receptacle VA (office: max with 1 VA/ft2, 220.14(K))", "Receptacle demand (T220.44)", "HVAC tons",
            "HVAC VA (1.75 kVA/ton)", "Kitchen demand VA (220.56)",
            "Other motors + 25 % of largest motor-compressor VA (430.24, 440.33)", "Sign/misc VA",
            "Demand VA", "Amps 3-ph 208 V", "OCPD A (selected)", "Check"],
           [8, 10, 9, 9, 10, 10, 14, 12, 8, 11, 12, 11, 9, 11, 9, 9, 8])
r = 5
for t in D.TENANT:
    rec = f"=MAX(F{r}*180,C{r}*1)" if t["use"] == "office" else f"=F{r}*180"
    put(tn, r, [t["panel"], t["use"], t["area"], nec.UNIT_LOAD[t["use"]], f"=C{r}*D{r}", t["receptacles"], rec,
                f"=MIN(G{r},10000)+0.5*MAX(0,G{r}-10000)", t["tons"], f"=I{r}*1750", t["kitchen_demand_va"],
                t["other_va"], t["misc_va"], f"=E{r}+H{r}+J{r}+K{r}+L{r}+M{r}", f"=N{r}/(SQRT(3)*208)",
                t["feeder_ocpd"], f'=IF(P{r}>=O{r},"OK","CHECK")'], inputs=(3, 4, 6, 9, 11, 12, 13, 16))
    r += 1
put(tn, r, ["Total", "", f"=SUM(C5:C{r - 1})", "", "", "", "", "", "", "", "", "", "", f"=SUM(N5:N{r - 1})"])
TEN_TOTAL_ROW = r
k0 = r + 3
tn.cell(row=k0, column=1, value="Restaurant kitchen (KP-101), 220.56").font = BOLD
put(tn, k0 + 1, ["Tag", "Equipment", "kW", "Poles", "Breaker A"])
for i, k in enumerate(D.KITCHEN):
    put(tn, k0 + 2 + i, [k[0], k[1], k[2] / 1000, k[3], k[4]], inputs=(3,))
ke = k0 + 1 + len(D.KITCHEN)
put(tn, ke + 1, ["", "Connected kW", f"=SUM(C{k0 + 2}:C{ke})"])
put(tn, ke + 2, ["", "Demand factor (T220.56, 7 units)", nec.t220_56(len(D.KITCHEN))])
put(tn, ke + 3, ["", "Two largest kW", f"=LARGE(C{k0 + 2}:C{ke},1)+LARGE(C{k0 + 2}:C{ke},2)"])
put(tn, ke + 4, ["", "Kitchen demand kW = max(connected x factor, two largest)", f"=MAX(C{ke + 1}*C{ke + 2},C{ke + 3})"])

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

# ------------------------------------------------------------------------------------------------
# Service
# ------------------------------------------------------------------------------------------------
sv = sheet("Service", "Building service: 220.84 (21 dwelling units) + Part III (tenants, house)",
           ["Item", "Value", "Basis"], [60, 16, 60])
rows = [
    ("Dwelling units connected load VA (220.84(C))", f"=Units!I{UNITS_TOTAL_ROW}+Units!H{UNITS_TOTAL_ROW}",
     "general loads + heat pump (larger of heat/cool: same unit)"),
    ("Number of units", len(D.UNITS), ""),
    ("Demand factor Table 220.84(B)", D.F_220_84, "21 units"),
    ("Dwelling demand VA", "=B5*B7", ""),
    ("Tenant demand VA", f"=Tenants!N{TEN_TOTAL_ROW}", "separately metered tenants"),
    ("House demand VA", f"=House!D{HOUSE_TOTAL_ROW}", "incl. EV 220.57 and 25 % largest motor"),
    ("Total demand VA", "=B8+B9+B10", ""),
    ("Total demand kVA", "=B11/1000", ""),
    ("Service amps 3-ph 208 V", "=B11/(SQRT(3)*208)", ""),
    ("Service OCPD A (selected)", D.SVC_OCPD, "main fused switch, Class L fuses"),
    ("Service conductors", f"{D.SVC_SETS} sets x 4 x {D.SVC_SIZE} kcmil Cu + EGC/GEC", ""),
    ("Service conductor ampacity A", f"={D.SVC_SETS}*VLOOKUP(\"{D.SVC_SIZE}\",{TRNG},2,FALSE)", "must be >= OCPD"),
    ("Check ampacity >= OCPD", '=IF(B16>=B14,"OK","CHECK")', ""),
    ("Grounding electrode conductor (250.66)", D.GEC, "equivalent area > 1,100 kcmil -> 3/0 Cu"),
    ("DOB Electrical Plan Review needed (>= 1,000 kVA)", '=IF(B12>=1000,"YES","NO")', "DOB trigger"),
    ("Margin under 1,000 kVA", "=1000-B12", "kVA"),
]
for i, (a, b, c) in enumerate(rows):
    put(sv, 5 + i, [a, b, c], inputs=(2,) if not str(b).startswith("=") else ())

# ------------------------------------------------------------------------------------------------
# Feeders
# ------------------------------------------------------------------------------------------------
fd = sheet("Feeders", "Feeders: conductors, EGC, conduit, voltage drop (Chapter 9 Table 9, pf 0.9)",
           ["Feeder", "From", "Phases", "Load VA", "Amps", "OCPD A", "Sets", "Phase cond.", "EGC", "Conduit (EMT)",
            "Length ft", "R ohm/kft", "X ohm/kft", "Ze = R pf + X sin", "VD %", "Upstream VD %", "Service+feeder VD %",
            "Branch budget %", "Total VD %", "Check <= 5 %", "Ampacity A", "Check ampacity (215.2(A)(1), 240.4(B))",
            "Load A for ampacity", "Note"],
           [9, 9, 6, 10, 8, 7, 5, 8, 6, 8, 8, 8, 8, 9, 7, 8, 9, 8, 8, 8, 9, 12, 10, 60])
r = 5
fidx = {}
for f in D.FEEDERS:
    fidx[f["name"]] = r
    k = "SQRT(3)" if f["phase"] == "3" else "2"
    up = fidx.get(f["from_"])
    if up:
        upstream = f"=Q{up}"
    elif f["from_"] == "MSB":
        upstream = round(D.SVC_VD, 3)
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
    r += 1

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
rows = [
    ("Garage parking spaces", len(D.ARCH["parking"]), "architectural model"),                                   # 5
    ("Level 2 stations required (>= 20 %)", "=ROUNDUP(B5*0.2,0)", "BC 406.4.10 (LL55/2024)"),                     # 6
    ("Spaces able to support EVSE required (>= 60 %, stations included)", "=ROUNDUP(B5*0.6,0)", "BC 406.4.10"),  # 7
    ("Level 2 stations provided", D.N_EVSE, "EVSE 32 A on 40 A 2-pole circuits"),                                  # 8
    ("EV-capable spaces provided (40 A circuit capacity, raceway, box)", D.N_EV_CAPABLE, "owner's brief"),         # 9
    ("Check stations", '=IF(B8>=B6,"OK","CHECK")', ""),                                                             # 10
    ("Check stations + EV-capable (share of spaces)", '=IF(B8+B9>=B7,"OK "&TEXT((B8+B9)/B5,"0%"),"CHECK")', ""),  # 11
    ("EVSE load per space VA", D.EVSE_VA, "220.57: max(7,200 VA, 32 A x 208 V)"),                                  # 12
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
]
for i, (a, b, c) in enumerate(rows):
    put(ep, 5 + i, [a, b, c], inputs=(2,) if b != "" and not str(b).startswith("=") else ())
ep.cell(row=25, column=2).number_format = "0.0%"
ep.cell(row=32, column=2).number_format = "#,##0"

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
pairs = [
    (_MAIN, _fuse("HDP", "L"), "fuse selectivity ratio table", f"={D.SVC_OCPD}/{_FB['HDP']['ocpd']}", 2.0),
    (_MAIN, _fuse("MC-R", "L"), "fuse selectivity ratio table", f"={D.SVC_OCPD}/{_FB['MC-R']['ocpd']}", 2.0),
    (_MAIN, _fuse("MC-C"), "fuse selectivity ratio table", f"={D.SVC_OCPD}/{_FB['MC-C']['ocpd']}", 2.0),
    (_fuse("HDP", "L"), _fuse("EVP"), "fuse selectivity ratio table (L to J)",
     f"={_FB['HDP']['ocpd']}/{_FB['EVP']['ocpd']}", 2.0),
    (_fuse("HDP", "L"), f"EL-1 / EL-2 {D.ELEV_FUSE} A Class J time-delay fuses",
     "620.62: two driving-machine disconnects on one source; ratio table (L to J)",
     f"={_FB['HDP']['ocpd']}/{D.ELEV_FUSE}", 2.0),
    ("ELI-1 output 30 A Class J fuse", "LP-EM branch 15 A Class J fuses",
     "700.32 emergency system; ratio table (J to J)", "=30/15", 2.0),
    (_fuse("HDP", "L"), f"ELI-1 input {_FB['ELI-1']['ocpd']} A Class J fuse", "700.32 (inverter input side)",
     f"={_FB['HDP']['ocpd']}/{_FB['ELI-1']['ocpd']}", 2.0),
]
for i, (a, b, m, rr, req) in enumerate(pairs):
    put(co, 5 + i, [a, b, m, rr, req, f'=IF(D{5 + i}>=E{5 + i},"OK","CHECK")'])
co.cell(row=6 + len(pairs), column=1, value=("Ratio requirement taken as 2:1 for Class L and Class J time-delay fuses (typical "
                                 "of manufacturers' published selectivity-ratio tables); confirm against the chosen "
                                 "manufacturer's table at submittal."))
co.cell(row=7 + len(pairs), column=1, value=("Time-current overlay (calcs/tcc.png): main 2500 A fuse and the HDP 1000 A feeder "
                                 "fuse, drawn from generic Class L curve shapes; replace with the manufacturer's "
                                 "published curves at submittal. Breakers downstream of the meter centers are not "
                                 "claimed selective."))

# ------------------------------------------------------------------------------------------------
# Lighting
# ------------------------------------------------------------------------------------------------
lg = sheet("Lighting", "Interior lighting power, space-by-space method (NYCECC Table C405.3.2(2))",
           ["Room", "Space type", "Luminaire", "Qty", "W each", "Watts", "Area ft2", "Allowance W/ft2",
            "Allowance W", "Design W/ft2", "Avg fc (calc)", "Min fc", "Target fc"],
           [7, 30, 8, 6, 7, 8, 9, 10, 10, 9, 9, 8, 8])
from photometry import TYPES  # noqa: E402
r = 5
for s in LT["spaces"] + LT["stairs"]:
    put(lg, r, [s["number"], s["space"], s["type"], s["count"], TYPES[s["type"]]["w"], f"=D{r}*E{r}", s["area"],
                s["lpd_allow"], f"=G{r}*H{r}", f"=F{r}/G{r}", s.get("avg_fc", ""), s.get("min_fc", ""),
                s.get("target_fc", "")], inputs=(4, 5, 7))
    r += 1
put(lg, r, ["Total", "", "", "", "", f"=SUM(F5:F{r - 1})", f"=SUM(G5:G{r - 1})", "", f"=SUM(I5:I{r - 1})",
            f"=F{r}/G{r}"])
put(lg, r + 1, ["Percent of allowance", "", "", "", "", f"=F{r}/I{r}"])
lg.cell(row=r + 1, column=6).number_format = "0.0%"
put(lg, r + 2, ["Compliance", "", "", "", "", f'=IF(F{r}<=I{r},"COMPLIES","DOES NOT COMPLY")'])
put(lg, r + 4, ["Retail accent", "display (C405.3.2.2.1)", "E", sum(a["count"] for a in LT["accent"]),
                TYPES["E"]["w"], f"=D{r + 4}*E{r + 4}", "", "", LT["retail_extra_allowance"]])
ex = LT["exterior"]
r2 = r + 7
lg.cell(row=r2, column=1, value="Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))").font = BOLD
put(lg, r2 + 1, ["Area", "Basis", "Luminaire", "Qty", "W each", "Watts", "", "", "Allowance W"])
for i, it in enumerate(ex["items"]):
    put(lg, r2 + 2 + i, [it["area"], it["basis"], it["type"], it["count"], TYPES[it["type"]]["w"],
                         f"=D{r2 + 2 + i}*E{r2 + 2 + i}", "", "", it["allowance"]])
e_last = r2 + 1 + len(ex["items"])
put(lg, e_last + 1, ["Base site allowance", "", "", "", "", "", "", "", ex["base_allowance"]])
put(lg, e_last + 2, ["Total", "", "", "", "", f"=SUM(F{r2 + 2}:F{e_last})", "", "", f"=SUM(I{r2 + 2}:I{e_last + 1})"])

for w in wb.worksheets:
    w.sheet_view.zoomScale = 90
    w.page_setup.orientation = "landscape"
    w.page_setup.fitToWidth = 1
    w.page_setup.fitToHeight = 0
    w.sheet_properties.pageSetUpPr.fitToPage = True
    w.oddFooter.center.text = "CALC-01  &A  page &P of &N   " + NOTE
wb.save(OUT)
print("wrote", OUT)
