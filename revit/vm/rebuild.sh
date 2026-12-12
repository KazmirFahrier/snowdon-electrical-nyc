#!/bin/zsh
# Rebuild the Revit model from data/*.json in the VM and export the PDF set (about 10 minutes).
#   revit/vm/rebuild.sh                 placement, circuits, type marks, views, sheets, PDF (b3_place to b5_sheets;
#                                       b1, b2, b5_underlay and b5_titleblock are one-time steps, see RVT-01)
#   STEPS="b5_sheets" revit/vm/rebuild.sh   only the listed steps, then the PDF
# Run the calcs/ pipeline first (README, Rebuilding). b2_families.py runs on its own when a family changes.
cd "${0:A:h}/../.."
OUT=${OUT:-build/tmp}
mkdir -p $OUT
# luminaires.json too: b4_typemarks.py reads each luminaire type's description and mounting (SNW_Mounting) from it
for f in place sheetset design luminaires; do revit/vm/rvt.sh push data/$f.json "C:\\Users\\Public\\RVT\\data\\$f.json" >/dev/null || echo "push $f failed"; done
summ() { python3 - "$1" <<'PY'
import json, sys
j = json.load(open("revit/logs/%s.json" % sys.argv[1]))
r = j.get("result", {})
keep = {k: (v[:6] if isinstance(v, list) else (list(v)[:6] if isinstance(v, dict) else v)) for k, v in r.items()
        if k not in ("sheets", "views", "snw_families", "distribution")}
print(sys.argv[1], j["status"], j.get("seconds"), json.dumps(keep)[:600], j.get("log_tail", [])[-2:] if j["status"] != "ok" else "")
PY
}
for s in ${=STEPS:-b3_place b4_circuits b4_typemarks b5_views b5_sheets}; do
  RVT_TIMEOUT=1800 RVT_SHOW=100 revit/vm/rvt.sh run $s.py "${ARGS_JSON:-{}}" >/dev/null 2>&1
  summ $s
done
RVT_TIMEOUT=1200 RVT_SHOW=100 revit/vm/rvt.sh run b6_export.py '{"what":["pdf"]}' >/dev/null 2>&1; summ b6_export
revit/vm/rvt.sh pull 'C:\Users\Public\RVT\export\SNW-E Electrical Drawing Set.pdf' "$OUT/set.pdf" >/dev/null && echo "PDF: $OUT/set.pdf"
