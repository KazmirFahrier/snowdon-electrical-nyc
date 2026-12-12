#!/bin/zsh
# Portable backup of the finished model with its links. Run after the last Revit step:
#   revit/vm/backup.sh <local folder> [expected sheet count]
# 1. save_close.py saves and closes the working model (Revit keeps one open document per file name).
# 2. In the VM, model\SNW-E.rvt and the four linked models are copied to C:\Users\Public\RVT\backup\ (links in
#    backup\links\), and backup_relink.py points the copy's links at that folder with relative paths, opens it once
#    with the links loaded from there and saves it.
# 3. Restore test in the VM: the backup folder is copied to a different folder and verify_restore.py opens it there; it
#    requires every link to load from the restored folder and every sheet to carry its views or schedules.
# 4. The backup folder is pulled to <local folder> (a file already there with the same SHA-256 is kept) and every
#    file is checked against the SHA-256 the VM reports.
set -e
HERE=${0:A:h}
R=$HERE/rvt.sh
OUT=${1:?usage: backup.sh <local folder> [expected sheet count]}
SHEETS=${2:-0}
G='C:\Users\Public\RVT'
FILES=("SNW-E.rvt" "links\\Snowdon Towers Sample Architectural.rvt" "links\\Snowdon Towers Sample Structural.rvt"
       "links\\Snowdon Towers Sample HVAC.rvt" "links\\Snowdon Towers Sample Plumbing.rvt")
ok() { tr -d '\000\r' < "$HERE/../logs/$1.json" | python3 -c "import json,sys; r=json.load(sys.stdin); sys.exit(0 if r['status']=='ok' else 1)"; }

RVT_TIMEOUT=600 $R run save_close.py '{}' >/dev/null; ok save_close || { echo "save_close failed"; exit 1; }
$R ps "\$ErrorActionPreference='Stop'; \$b='$G\\backup'; if (Test-Path \$b) { Remove-Item -Recurse -Force \$b };
  New-Item -ItemType Directory -Force (Join-Path \$b 'links') | Out-Null; Copy-Item '$G\\model\\SNW-E.rvt' \$b;
  foreach (\$n in 'Architectural','Structural','HVAC','Plumbing') {
    Copy-Item \"$G\\links\\Snowdon Towers Sample \$n.rvt\" (Join-Path \$b 'links') }; 'copied'" | tr -d '\r'
RVT_TIMEOUT=900 $R run backup_relink.py "{\"path\": \"C:\\\\Users\\\\Public\\\\RVT\\\\backup\\\\SNW-E.rvt\"}" >/dev/null
ok backup_relink || { echo "backup_relink failed"; tr -d '\000\r' < "$HERE/../logs/backup_relink.json"; exit 1; }
$R ps "\$ErrorActionPreference='Stop'; \$r='$G\\restore_test\\Snowdon restored'; if (Test-Path '$G\\restore_test') {
  Remove-Item -Recurse -Force '$G\\restore_test' }; New-Item -ItemType Directory -Force \$r | Out-Null;
  Copy-Item -Recurse '$G\\backup\\*' \$r; 'restore copy made'" | tr -d '\r'
RVT_TIMEOUT=900 $R run verify_restore.py "{\"path\": \"C:\\\\Users\\\\Public\\\\RVT\\\\restore_test\\\\Snowdon restored\\\\SNW-E.rvt\", \"sheets\": $SHEETS}" >/dev/null
ok verify_restore || { echo "restore test failed"; tr -d '\000\r' < "$HERE/../logs/verify_restore.json"; exit 1; }
echo "restore test passed"

mkdir -p "$OUT/links"
for f in $FILES; do
  h=$($R ps "(Get-FileHash -Algorithm SHA256 '$G\\backup\\$f').Hash" | tr -d '\r\n' | tr 'A-F' 'a-f')
  l="$OUT/${f//\\//}"
  if [ ! -f "$l" ] || [ "$(shasum -a 256 "$l" | cut -c1-64)" != "$h" ]; then $R pull "$G\\backup\\$f" "$l"; fi
  [ "$(shasum -a 256 "$l" | cut -c1-64)" = "$h" ] || { echo "hash mismatch: $f"; exit 1; }
  echo "$h  ${f//\\//}"
done
