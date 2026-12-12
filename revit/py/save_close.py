# Save the working model if it has changes and close it (with its links), so that the saved file can be copied for
# the backup (revit/vm/backup.sh). reopen.py opens it again.
import clr
clr.AddReference("RevitAPI")
closed = []
while True:  # closing a host also closes its links, so look again after each close
    x = next((x for x in app.Documents if not x.IsLinked and x.Title.startswith("SNW-E")), None)
    if x is None:
        break
    if x.IsModified:
        x.Save()
    closed.append(x.PathName)
    x.Close(False)
RESULT["closed"] = closed
RESULT["open"] = [x.Title for x in app.Documents]
