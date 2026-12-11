# Install pyRevit 7.1 (per-user) for user "a", register the Snowdon extension folder and enable Routes.
# Run as "a" (scheduled task, LogonType Interactive). Log: C:\Users\Public\RVT\logs\setup_pyrevit.log
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\Public\RVT'
$log = "$root\logs\setup_pyrevit.log"
New-Item -ItemType Directory -Force "$root\logs", "$root\dl", "$root\extensions" | Out-Null
function L($m) { "$(Get-Date -Format s) $m" | Out-File -Append -Encoding utf8 $log }
"" | Out-File -Encoding utf8 $log
$url = 'https://github.com/pyrevitlabs/pyRevit/releases/download/v7.1.0.26319%2B1907/pyRevit_7.1.0.26319_signed.exe'
$exe = "$root\dl\pyRevit_7.1.0.26319_signed.exe"
if (-not (Test-Path $exe)) {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $exe
}
$sig = Get-AuthenticodeSignature $exe
L "signature: $($sig.Status) $($sig.SignerCertificate.Subject)"
L "sha256: $((Get-FileHash $exe -Algorithm SHA256).Hash) size $((Get-Item $exe).Length)"
if ($sig.Status -ne 'Valid') { L 'ABORT: signature not valid'; 'done' | Out-File "$root\logs\setup_pyrevit.done"; exit 1 }
$p = Start-Process -FilePath $exe -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=$root\logs\pyrevit_install.log" -Wait -PassThru
L "installer exit: $($p.ExitCode)"
$cli = Get-Command pyrevit -ErrorAction SilentlyContinue
if (-not $cli) {
  $cand = Get-ChildItem "$env:APPDATA\pyRevit-Master\bin\pyrevit.exe","$env:APPDATA\pyRevit\*\bin\pyrevit.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
  $cliPath = $cand.FullName
} else { $cliPath = $cli.Source }
L "cli: $cliPath"
if ($cliPath) {
  & $cliPath env 2>&1 | ForEach-Object { L "env> $_" }
  & $cliPath extensions paths add "$root\extensions" 2>&1 | ForEach-Object { L "ext> $_" }
  & $cliPath configs routes enable 2>&1 | ForEach-Object { L "routes> $_" }
  & $cliPath configs routes 2>&1 | ForEach-Object { L "routes> $_" }
  & $cliPath attached 2>&1 | ForEach-Object { L "attached> $_" }
}
'done' | Out-File "$root\logs\setup_pyrevit.done"
