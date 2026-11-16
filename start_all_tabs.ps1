# ==============================================================================
# HealOps - 1-Click Multi-Tab Launcher
# ==============================================================================

$workspace = "d:\HealOps"
$pythonExe = "$workspace\venv\Scripts\python.exe"

if (Test-Path $pythonExe) {
    & $pythonExe "$workspace\start_all_tabs.py"
} else {
    python "$workspace\start_all_tabs.py"
}
