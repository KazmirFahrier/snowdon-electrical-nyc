# Build step 5d: clean the 30x42 title block for this study. Removes the template's logo image, web address and
# consultant placeholders, sets the project/client/sheet name labels to 3/16 in so long names fit their boxes, and puts
# the study stamp and the model credit where the logo was. Reloads the family into SNW-E.
import clr
clr.AddReference("RevitAPI")
import sys
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, BuiltInCategory, TextElement, TextNote,
                               TextNoteType, TextNoteOptions, ImageInstance, BuiltInParameter, ViewSheet, XYZ,
                               IFamilyLoadOptions, FamilySource, HorizontalTextAlignment, ElementId)
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
IN = 1.0 / 12.0
sh = [s for s in FilteredElementCollector(d).OfClass(ViewSheet) if s.SheetNumber.startswith("E-")][0]
tbi = [x for x in FilteredElementCollector(d, sh.Id).OfCategory(BuiltInCategory.OST_TitleBlocks)][0]
fam = tbi.Symbol.Family
for od in list(app.Documents):
    if od.IsFamilyDocument and od.Title.startswith(fam.Name):
        od.Close(False)
fd = d.EditFamily(fam)
from Autodesk.Revit.DB import View
FV = [v for v in FilteredElementCollector(fd).OfClass(View) if not v.IsTemplate][0]
t = Transaction(fd, "clean title block")
t.Start()
gone = 0
for e in list(FilteredElementCollector(fd).OfClass(TextNote)):
    s = e.Text or ""
    tn = fd.GetElement(e.GetTypeId()).Name
    if "autodesk.com" in s or "Consultant" in s or tn.startswith("SNW"):
        fd.Delete(e.Id)
        gone += 1
for e in list(FilteredElementCollector(fd).OfClass(ImageInstance)):
    fd.Delete(e.Id)
    gone += 1
sized = []
for e in FilteredElementCollector(fd).OfClass(TextElement):
    if e.GetType().Name != "AnnotationLabel":
        continue
    ty = fd.GetElement(e.GetTypeId())
    p = ty.get_Parameter(BuiltInParameter.TEXT_SIZE)
    if abs(p.AsDouble() - 0.375 * IN) < 1e-6:
        p.Set(0.1875 * IN)
        sized.append(ty.Name)
base = [x for x in FilteredElementCollector(fd).OfClass(TextNoteType)][0]


def ttype(name, size, bold=False):
    for x in FilteredElementCollector(fd).OfClass(TextNoteType):
        if x.Name == name:
            return x
    x = base.Duplicate(name)
    x.get_Parameter(BuiltInParameter.TEXT_SIZE).Set(size * IN)
    x.get_Parameter(BuiltInParameter.TEXT_STYLE_BOLD).Set(1 if bold else 0)
    x.get_Parameter(BuiltInParameter.TEXT_FONT).Set("Arial")
    return x


def note(x, y, w, text, ty):
    o = TextNoteOptions(ty.Id)
    o.HorizontalAlignment = HorizontalTextAlignment.Center
    TextNote.Create(fd, FV.Id, XYZ(x * IN, y * IN, 0), w * IN, text, o)


big = ttype("SNW 1/4 bold", 0.25, True)
small = ttype("SNW 3/32", 0.09375)
mid = ttype("SNW 5/32", 0.15625)
note(38.1, 27.6, 4.8, "PORTFOLIO STUDY", big)
note(38.1, 26.9, 4.8, "NOT FOR CONSTRUCTION", big)
note(38.1, 25.9, 4.8, "SNOWDON TOWERS - ELECTRICAL", mid)
note(38.1, 25.35, 4.8, "BROOKLYN, NY (ASSUMED SITE)", mid)
note(38.1, 24.4, 4.8, "BUILDING MODELS: AUTODESK SNOWDON TOWERS SAMPLE (ARCHITECTURE, STRUCTURE, HVAC, PLUMBING), "
     "LINKED FOR THIS STUDY", small)
note(38.1, 23.0, 4.6, "ELECTRICAL DESIGN, FAMILIES AND CALCULATIONS ARE ORIGINAL TO THIS STUDY. CODES: 2025 NYC "
     "ELECTRICAL CODE (2020 NEC WITH NYC AMENDMENTS), 2025 NYCECC, 2022 NYC BUILDING CODE.", small)
t.Commit()
o = getattr(sys, "snw_tbload2", None)
if o is None:
    class SNWTitleBlockLoad2(IFamilyLoadOptions):
        __namespace__ = "SNWTitleBlockLoad2"

        def OnFamilyFound(self, familyInUse, overwriteParameterValues):
            return (True, True)

        def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
            return (True, FamilySource.Family, True)
    o = sys.snw_tbload2 = SNWTitleBlockLoad2()
fd.LoadFamily(d, o)
fd.Close(False)
d.Save()
RESULT["deleted"] = gone
RESULT["label_types_resized"] = sized
