# Backup step 1: make a closed copy of the model portable. ARGS {"path": "<folder>\\SNW-E.rvt"}; the four linked
# models are copied beside it in <folder>\links\ first. Every Revit link of the copy is pointed at <folder>\links\
# with a relative path (TransmissionData, file closed), then the copy is opened once, so the links load from there,
# saved and closed: the saved model keeps relative link paths and opens with its links wherever the folder is
# restored. The working model is not touched.
import clr
clr.AddReference("RevitAPI")
import os
from Autodesk.Revit.DB import (ExternalFileReferenceType, FilteredElementCollector, ModelPathUtils, OpenOptions,
                               PathType, RevitLinkInstance, RevitLinkType, TransmissionData)

path = os.path.abspath(ARGS["path"])
root = os.path.dirname(path)
title = os.path.splitext(os.path.basename(path))[0]
# Revit keeps one open document per file name: close the working model (saved first) before opening its copy
# (closing a host also closes its links, so look again after each close)
while True:
    x = next((x for x in app.Documents if not x.IsLinked and (
        x.Title == title or os.path.normcase(x.PathName) == os.path.normcase(path))), None)
    if x is None:
        break
    if x.IsModified:
        raise Exception("save or close %s first" % x.PathName)
    RESULT.setdefault("closed", []).append(x.PathName)
    x.Close(False)
mp = ModelPathUtils.ConvertUserVisiblePathToModelPath(path)
td = TransmissionData.ReadTransmissionData(mp)
done = {}
for rid in td.GetAllExternalFileReferenceIds():
    ref = td.GetLastSavedReferenceData(rid)
    if ref.ExternalFileReferenceType != ExternalFileReferenceType.RevitLink:
        continue
    name = os.path.basename(ModelPathUtils.ConvertModelPathToUserVisiblePath(ref.GetAbsolutePath()))
    target = os.path.join(root, "links", name)
    if not os.path.exists(target):
        raise Exception("missing link file " + target)
    td.SetDesiredReferenceData(rid, ModelPathUtils.ConvertUserVisiblePathToModelPath(target), PathType.Relative, True)
    done[name] = target
# Revit applies the desired paths on the next open only to a file marked as transmitted (as eTransmit does)
td.IsTransmitted = True
TransmissionData.WriteTransmissionData(mp, td)
RESULT["relinked"] = done

d = app.OpenDocumentFile(mp, OpenOptions())
try:
    st = {}
    for lt in FilteredElementCollector(d).OfClass(RevitLinkType):
        r = lt.GetExternalFileReference()
        st[lt.Name] = [str(lt.GetLinkedFileStatus()), str(r.PathType),
                       ModelPathUtils.ConvertModelPathToUserVisiblePath(r.GetAbsolutePath())]
    for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
        ld = li.GetLinkDocument()
        if ld is None or os.path.normcase(os.path.dirname(ld.PathName)) != os.path.normcase(os.path.join(root, "links")):
            raise Exception("link not loaded from the copy's links folder: %s %s" % (li.Name, ld.PathName if ld else None))
    RESULT["links"] = st
    d.Save()
finally:
    d.Close(False)

# after the save the stored paths are the relative ones; clear the transmitted mark again
td = TransmissionData.ReadTransmissionData(mp)
saved = {}
for rid in td.GetAllExternalFileReferenceIds():
    ref = td.GetLastSavedReferenceData(rid)
    if ref.ExternalFileReferenceType == ExternalFileReferenceType.RevitLink:
        saved[os.path.basename(ModelPathUtils.ConvertModelPathToUserVisiblePath(ref.GetPath()))] = [
            ModelPathUtils.ConvertModelPathToUserVisiblePath(ref.GetPath()), str(ref.PathType)]
bad = [k for k, v in saved.items() if v[1] != "Relative"]
if bad:
    raise Exception("links not saved with relative paths: " + ", ".join(bad))
if td.IsTransmitted:
    td.IsTransmitted = False
    TransmissionData.WriteTransmissionData(mp, td)
RESULT["saved_links"] = saved
