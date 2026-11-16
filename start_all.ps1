# ==============================================================================
# HealOps - 1-Click Multi-Service Launcher
# ==============================================================================

$workspace = "d:\HealOps"
$pythonExe = "$workspace\venv\Scripts\python.exe"

if (Test-Path "$workspace\start_all_tabs.ps1") {
    & "$workspace\start_all_tabs.ps1"
} elseif (Test-Path $pythonExe) {
    & $pythonExe "$workspace\start_all_tabs.py"
} else {
    python "$workspace\start_all_tabs.py"
}
