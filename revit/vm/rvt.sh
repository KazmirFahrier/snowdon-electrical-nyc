#!/bin/zsh
# Host-side helpers that drove Revit in the UTM Windows VM (see the VM handbook repo for utmctl basics).
#   rvt.sh push <local> <guest-path>       copy a file into the VM
#   rvt.sh pull <guest-path> <local>       copy a file out of the VM (CR/NUL kept; strip for text)
#   rvt.sh ps '<powershell>'               run PowerShell as SYSTEM, print stdout
#   rvt.sh run <script.py> ['<json args>'] push revit/py/<script>.py, queue it for the Dynamo-started runner
#                                          (revit/py/bootstrap.py), wait and print the JSON result
#   rvt.sh sync                            push all of revit/py and data/*.json to the VM
set -e
U=/Applications/UTM.app/Contents/MacOS/utmctl
VM="Windows 11 AutoCAD"
HERE=${0:A:h}
REPO=${HERE:h:h}
G='C:\Users\Public\RVT'

push() { $U file push "$VM" "$2" < "$1"; }
pull() { $U file pull "$VM" "$1" > "$2"; }
ps()   { $U exec "$VM" --cmd powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$1"; }

case $1 in
  push) push "$2" "$3" ;;
  pull) pull "$2" "$3" ;;
  ps) ps "$2" ;;
  sync)
    for f in $REPO/revit/py/*.py; do push "$f" "$G\\py\\${f:t}"; done
    for f in $REPO/data/*.json(N); do push "$f" "$G\\data\\${f:t}"; done ;;
  run)
    # queue a request for the Dynamo-started runner (revit/py/bootstrap.py) and wait for its result
    s=${2:r}; s=${s:t}
    push "$REPO/revit/py/$s.py" "$G\\py\\$s.py"
    args=${3:-'{}'}
    printf '{"script": "%s.py", "args": %s}' "$s" "$args" > /tmp/rvt_body.$$
    ps "Remove-Item -Force -ErrorAction SilentlyContinue '$G\\logs\\$s.json'; 'x'" >/dev/null || true
    push /tmp/rvt_body.$$ "$G\\queue\\$(date +%s)_$s.json"; rm -f /tmp/rvt_body.$$
    t0=$(date +%s); lim=${RVT_TIMEOUT:-3600}
    until [ "$(ps "Test-Path '$G\\logs\\$s.json'" | tr -d '\r\n')" = "True" ]; do
      [ $(( $(date +%s) - t0 )) -gt $lim ] && { echo "TIMEOUT waiting for $s"; exit 1; }
      sleep 5
    done
    mkdir -p $REPO/revit/logs
    pull "$G\\logs\\$s.json" "$REPO/revit/logs/$s.json"
    tr -d '\000\r' < "$REPO/revit/logs/$s.json" | head -c ${RVT_SHOW:-4000}; echo ;;
  *) echo "usage: rvt.sh push|pull|ps|sync|run"; exit 2 ;;
esac
