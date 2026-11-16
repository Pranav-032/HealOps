# ==============================================================================
# HealOps - 1-Click Multi-Service Terminator
# ==============================================================================

$workspace = "d:\HealOps"
$pythonExe = "$workspace\venv\Scripts\python.exe"

if (Test-Path $pythonExe) {
    & $pythonExe "$workspace\stop_all.py"
} else {
    python "$workspace\stop_all.py"
}
