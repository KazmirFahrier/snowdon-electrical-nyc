# Start Revit 2027 as "a" with the boot journal (run through a scheduled task as a, never as SYSTEM).
$exe = 'C:\Program Files\Autodesk\Revit 2027\Revit.exe'
Remove-Item -Force -ErrorAction SilentlyContinue C:\Users\Public\RVT\logs\runner.ready
$p = Start-Process -FilePath $exe -ArgumentList '/language','ENU','"C:\Users\Public\RVT\boot_journal.txt"' -PassThru
"started Revit pid $($p.Id) at $(Get-Date -Format s)" | Out-File C:\Users\Public\RVT\logs\start_revit.txt
