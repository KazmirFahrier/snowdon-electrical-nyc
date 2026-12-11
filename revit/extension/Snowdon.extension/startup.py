# -*- coding: utf-8 -*-
"""Snowdon build runner: a pyRevit Routes endpoint that runs one build script in Revit's API context.

POST http://127.0.0.1:48884/snowdon/run/  with JSON {"script": "x.py", "args": {...}}  (relative names resolve to C:\\Users\\Public\\RVT\\py)

The script is executed with these names defined: doc (active document or None), uidoc, uiapp, app, ARGS,
LOG (a function that appends a line to the run log), and RESULT (a dict the script fills; returned as JSON).
Each run writes C:\\Users\\Public\\RVT\\logs\\<script>.log and <script>.json, so a caller that times out can
still read the outcome. Scripts are written for IronPython 2.7 (no f-strings).
"""
import io
import json
import os
import time
import traceback

from pyrevit import routes

ROOT = r"C:\Users\Public\RVT"
LOGS = os.path.join(ROOT, "logs")

api = routes.API("snowdon")


def _write(path, text):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(text)


@api.route("/ping/", methods=["GET"])
def ping():
    return routes.make_response(data={"ok": True, "t": time.time()})


@api.route("/run/", methods=["POST"])
def run(request, uiapp):
    data = request.data or {}
    if isinstance(data, (str, bytes)):
        data = json.loads(data)
    script = data.get("script")
    if not os.path.isabs(script):
        script = os.path.join(ROOT, "py", script)
    name = os.path.splitext(os.path.basename(script))[0]
    if not os.path.isdir(LOGS):
        os.makedirs(LOGS)
    log_path = os.path.join(LOGS, name + ".log")
    res_path = os.path.join(LOGS, name + ".json")
    lines = []

    def LOG(*parts):
        line = " ".join([u"%s" % (p,) for p in parts])
        lines.append(line)
        with io.open(log_path, "a", encoding="utf-8") as f:
            f.write(line + u"\n")

    _write(log_path, u"")
    if os.path.exists(res_path):
        os.remove(res_path)
    uidoc = uiapp.ActiveUIDocument
    ns = {
        "__name__": "__snowdon__",
        "__file__": script,
        "uiapp": uiapp,
        "app": uiapp.Application,
        "uidoc": uidoc,
        "doc": uidoc.Document if uidoc else None,
        "ARGS": data.get("args") or {},
        "LOG": LOG,
        "RESULT": {},
    }
    t0 = time.time()
    status = "ok"
    try:
        with io.open(script, "r", encoding="utf-8") as f:
            code = compile(f.read(), script, "exec")
        exec(code, ns)
    except Exception:
        status = "error"
        LOG(traceback.format_exc())
    out = {"status": status, "script": script, "seconds": round(time.time() - t0, 2),
           "result": ns.get("RESULT"), "log_tail": lines[-40:]}
    try:
        _write(res_path, json.dumps(out, indent=1, default=str))
    except Exception:
        _write(res_path, json.dumps({"status": status, "note": "result not serializable"}))
    return routes.make_response(data=out)
