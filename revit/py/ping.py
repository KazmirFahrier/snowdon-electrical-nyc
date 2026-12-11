# Smoke test for the runner: report Revit version and open documents.
RESULT["version"] = app.VersionBuild
RESULT["docs"] = [d.Title for d in app.Documents]
LOG("ping ok")
