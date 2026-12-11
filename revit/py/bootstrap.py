# -*- coding: utf-8 -*-
"""Snowdon build runner for Revit 2027, started once from a Dynamo graph (PythonNet3 engine).

No add-in is installed: Revit is launched with a journal that opens a document and runs
C:\\Users\\Public\\RVT\\boot.dyn, whose single Python node runs this file. It registers an ExternalEvent
and a .NET timer. Every 2 s the timer looks for C:\\Users\\Public\\RVT\\queue\\*.json; for each request
{"script": "x.py", "args": {...}} it raises the event, and the handler executes revit\\py\\x.py in Revit's
API context with the names doc (active document or None), uidoc, uiapp, app, ARGS, LOG and RESULT.
Results go to C:\\Users\\Public\\RVT\\logs\\<script>.log and <script>.json; the request file is deleted.
The handler objects are kept in sys so they live after the Dynamo node returns.
"""
import io
import json
import os
import sys
import time
import traceback

import clr
clr.AddReference("RevitAPI")
clr.AddReference("RevitAPIUI")
clr.AddReference("RevitServices")
clr.AddReference("System")
from Autodesk.Revit.UI import IExternalEventHandler, ExternalEvent  # noqa: E402
from RevitServices.Persistence import DocumentManager  # noqa: E402
import System  # noqa: E402

ROOT = r"C:\Users\Public\RVT"
QUEUE = os.path.join(ROOT, "queue")
LOGS = os.path.join(ROOT, "logs")
for _d in (QUEUE, LOGS):
    if not os.path.isdir(_d):
        os.makedirs(_d)
BOOTLOG = os.path.join(LOGS, "bootstrap.log")


def _blog(msg):
    with io.open(BOOTLOG, "a", encoding="utf-8") as f:
        f.write(u"%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def run_request(uiapp, req_path):
    with io.open(req_path, "r", encoding="utf-8-sig") as f:
        data = json.loads(f.read())
    os.remove(req_path)
    script = data.get("script")
    if not os.path.isabs(script):
        script = os.path.join(ROOT, "py", script)
    name = os.path.splitext(os.path.basename(script))[0]
    log_path = os.path.join(LOGS, name + ".log")
    res_path = os.path.join(LOGS, name + ".json")
    lines = []

    def LOG(*parts):
        line = u" ".join([u"%s" % (p,) for p in parts])
        lines.append(line)
        with io.open(log_path, "a", encoding="utf-8") as f:
            f.write(line + u"\n")

    with io.open(log_path, "w", encoding="utf-8") as f:
        f.write(u"")
    if os.path.exists(res_path):
        os.remove(res_path)
    uidoc = uiapp.ActiveUIDocument
    ns = {"__name__": "__snowdon__", "__file__": script, "uiapp": uiapp, "app": uiapp.Application,
          "uidoc": uidoc, "doc": uidoc.Document if uidoc else None, "ARGS": data.get("args") or {},
          "LOG": LOG, "RESULT": {}}
    t0 = time.time()
    status = "ok"
    try:
        with io.open(script, "r", encoding="utf-8") as f:
            code = compile(f.read(), script, "exec")
        exec(code, ns)
    except Exception:
        status = "error"
        LOG(traceback.format_exc())
        # a script that fails inside a transaction leaves the document locked: roll back what it left open
        try:
            from Autodesk.Revit.DB import Transaction, TransactionStatus
            for v in list(ns.values()):
                if isinstance(v, Transaction) and v.GetStatus() == TransactionStatus.Started:
                    v.RollBack()
                    LOG("rolled back open transaction: " + v.GetName())
        except Exception:
            LOG("rollback check failed: " + traceback.format_exc())
    out = {"status": status, "script": script, "seconds": round(time.time() - t0, 2),
           "result": ns.get("RESULT"), "log_tail": lines[-40:]}
    try:
        txt = json.dumps(out, indent=1, default=str)
    except Exception:
        txt = json.dumps({"status": status, "note": "result not serializable", "log_tail": lines[-40:]})
    with io.open(res_path + ".tmp", "w", encoding="utf-8") as f:
        f.write(txt)
    if os.path.exists(res_path):
        os.remove(res_path)
    os.rename(res_path + ".tmp", res_path)
    _blog("ran %s: %s in %.1f s" % (name, status, time.time() - t0))


class SnowdonHandler(IExternalEventHandler):
    __namespace__ = "SnowdonRunner"

    def Execute(self, uiapp):
        try:
            reqs = sorted(p for p in os.listdir(QUEUE) if p.endswith(".json"))
            for p in reqs:
                run_request(uiapp, os.path.join(QUEUE, p))
        except Exception:
            _blog("handler error: " + traceback.format_exc())
        finally:
            sys.snowdon_busy = False

    def GetName(self):
        return "Snowdon build runner"


def _tick(sender, e):
    try:
        if getattr(sys, "snowdon_busy", False):
            return
        if any(p.endswith(".json") for p in os.listdir(QUEUE)):
            sys.snowdon_busy = True
            sys.snowdon_event.Raise()
    except Exception:
        _blog("tick error: " + traceback.format_exc())


if getattr(sys, "snowdon_event", None) is None:
    sys.snowdon_handler = SnowdonHandler()
    sys.snowdon_event = ExternalEvent.Create(sys.snowdon_handler)
    sys.snowdon_busy = False
    t = System.Timers.Timer(2000.0)
    t.Elapsed += _tick
    t.AutoReset = True
    t.Start()
    sys.snowdon_timer = t
    _blog("runner started in process %d" % System.Diagnostics.Process.GetCurrentProcess().Id)
    with io.open(os.path.join(LOGS, "runner.ready"), "w", encoding="utf-8") as f:
        f.write(u"ready\n")
    OUT = "started"
else:
    OUT = "already running"
