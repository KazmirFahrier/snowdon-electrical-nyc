# Exports: the combined PDF drawing set, DWG of E-401 and E-501, and PNG images of selected sheets and a 3D view
# for the README.  Output goes to C:\Users\Public\RVT\export.
import clr
clr.AddReference("RevitAPI")
import os
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, ViewSheet, PDFExportOptions,
                               DWGExportOptions, ImageExportOptions, ExportRange, ImageFileType, ImageResolution,
                               ZoomFitType, View3D, ViewFamilyType, ViewFamily, RevitLinkInstance, ViewDetailLevel,
                               DisplayStyle, OverrideGraphicSettings, BuiltInCategory, ColorDepthType, Category,
                               FillPatternElement, FillPatternTarget, Color, CategoryType)

OUT = r"C:\Users\Public\RVT\export"
if not os.path.isdir(OUT):
    os.makedirs(OUT)
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
sheets = sorted([s for s in FilteredElementCollector(d).OfClass(ViewSheet) if s.SheetNumber.startswith("E-")],
                key=lambda s: s.SheetNumber)
ids = List[ElementId]([s.Id for s in sheets])
what = ARGS.get("what") or ["pdf", "dwg", "png"]

if "pdf" in what:
    o = PDFExportOptions()
    o.FileName = "SNW-E Electrical Drawing Set"
    o.Combine = True
    o.HideCropBoundaries = True
    o.HideReferencePlane = True
    o.HideScopeBoxes = True
    o.HideUnreferencedViewTags = True
    try:
        o.ColorDepth = ColorDepthType.GrayScale
    except Exception:
        pass
    RESULT["pdf"] = d.Export(OUT, ids, o)

if "dwg" in what:
    for num in ("E-401", "E-501"):
        s = [x for x in sheets if x.SheetNumber == num]
        if s:
            o = DWGExportOptions()
            o.MergedViews = True
            RESULT["dwg_" + num] = d.Export(OUT, num, List[ElementId]([s[0].Id]), o)

if "png" in what:
    # 3D view of the electrical model inside the see-through architecture; the settings are applied on every run
    t = Transaction(d, "3D view")
    t.Start()
    v3 = [v for v in FilteredElementCollector(d).OfClass(View3D) if v.Name == "SNW 3D - Electrical"]
    if v3:
        v = v3[0]
    else:
        vft = [x for x in FilteredElementCollector(d).OfClass(ViewFamilyType) if x.ViewFamily == ViewFamily.ThreeDimensional][0]
        v = View3D.CreateIsometric(d, vft.Id)
        v.Name = "SNW 3D - Electrical"
    v.DetailLevel = ViewDetailLevel.Medium
    v.DisplayStyle = DisplayStyle.ShadingWithEdges
    for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
        if "Architectural" in li.Name:
            og = OverrideGraphicSettings()
            og.SetSurfaceTransparency(85)
            og.SetHalftone(True)
            v.SetElementOverrides(li.Id, og)
        elif not li.IsHidden(v):
            v.HideElements(List[ElementId]([li.Id]))
    # electrical categories in solid colors so they read through the architecture
    solid = [f for f in FilteredElementCollector(d).OfClass(FillPatternElement)
             if f.GetFillPattern().IsSolidFill and f.GetFillPattern().Target == FillPatternTarget.Drafting][0]
    COLORS = ((BuiltInCategory.OST_LightingFixtures, (255, 176, 0)), (BuiltInCategory.OST_ElectricalEquipment, (0, 92, 230)),
              (BuiltInCategory.OST_ElectricalFixtures, (0, 160, 80)), (BuiltInCategory.OST_FireAlarmDevices, (225, 30, 30)),
              (BuiltInCategory.OST_LightingDevices, (140, 70, 200)))
    for bic, rgb in COLORS:
        cat = Category.GetCategory(d, bic)
        if cat is None:
            continue
        og = OverrideGraphicSettings()
        og.SetSurfaceForegroundPatternId(solid.Id)
        og.SetSurfaceForegroundPatternColor(Color(rgb[0], rgb[1], rgb[2]))
        v.SetCategoryOverrides(cat.Id, og)
    # the link shows "by host view", so the host's category overrides reach the linked architecture: every other model
    # category see-through and halftone; site, planting, furniture, levels and grids hidden
    keep = set(b for b, _ in COLORS)
    hide = set(getattr(BuiltInCategory, n) for n in ("OST_Planting", "OST_Entourage", "OST_Furniture",
               "OST_FurnitureSystems", "OST_Topography", "OST_Toposolid", "OST_Site", "OST_Parking", "OST_Levels",
               "OST_Grids", "OST_Roads", "OST_Hardscape") if hasattr(BuiltInCategory, n))
    for c in d.Settings.Categories:
        try:
            b = c.BuiltInCategory
        except Exception:
            continue
        if b in keep:
            continue
        if b in hide:
            if v.CanCategoryBeHidden(c.Id):
                v.SetCategoryHidden(c.Id, True)
        elif c.CategoryType == CategoryType.Model and v.IsCategoryOverridable(c.Id):
            og = OverrideGraphicSettings()
            og.SetSurfaceTransparency(85)
            og.SetHalftone(True)
            v.SetCategoryOverrides(c.Id, og)
    t.Commit()
    v3 = [v for v in FilteredElementCollector(d).OfClass(View3D) if v.Name == "SNW 3D - Electrical"][0]
    pick = [s.Id for s in sheets if s.SheetNumber in ("E-001", "E-101", "E-104", "E-204", "E-301", "E-401", "E-501", "E-601")]
    o = ImageExportOptions()
    o.ExportRange = ExportRange.SetOfViews
    o.SetViewsAndSheets(List[ElementId](pick + [v3.Id]))
    o.FilePath = os.path.join(OUT, "img")
    o.ZoomType = ZoomFitType.FitToPage
    o.PixelSize = 2400
    o.HLRandWFViewsFileType = ImageFileType.PNG
    o.ShadowViewsFileType = ImageFileType.PNG
    o.ImageResolution = ImageResolution.DPI_150
    d.ExportImage(o)
    RESULT["png"] = len(pick) + 1
RESULT["files"] = sorted(os.listdir(OUT))
