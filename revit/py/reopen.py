# Close SNW-E without saving and open the last saved copy (recovers from a stuck transaction).
import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import ModelPathUtils, OpenOptions, Transaction
p = r"C:\Users\Public\RVT\model\SNW-E.rvt"
d = [x for x in app.Documents if x.Title.startswith("SNW-E")]
if d and ARGS.get("close"):
    RESULT["closed"] = d[0].Close(False)
    d = []
nd = d[0] if d else app.OpenDocumentFile(ModelPathUtils.ConvertUserVisiblePathToModelPath(p), OpenOptions())
t = Transaction(nd, "probe")
t.Start()
t.RollBack()
RESULT["reopened"] = nd.Title
