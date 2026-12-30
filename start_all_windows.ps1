# ==============================================================================
# HealOps - 1-Click 8 Separate Desktop Windows Launcher
# Opens 8 distinct visible desktop windows for each service.
# ==============================================================================

$workspace = "d:\HealOps"
$pythonExe = "$workspace\venv\Scripts\python.exe"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  HealOps Autonomous Self-Healing Infrastructure" -ForegroundColor Cyan
Write-Host "  Popping open 8 separate desktop windows on your screen..." -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Gateway (Port 8000)
$args1 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[1] HealOps Gateway (:8000)'; cd '$workspace'; Write-Host '=== Module 4 Gateway (:8000) ===' -ForegroundColor Cyan; & '$pythonExe' -m uvicorn backend.module_4_control_portal.api.main:app --port 8000 --reload --reload-dir backend/module_4_control_portal"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args1

# 2. Diagnostics (Port 8002)
$args2 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[2] AI Diagnostics (:8002)'; `$env:HF_HUB_OFFLINE = '1'; `$env:TRANSFORMERS_OFFLINE = '1'; cd '$workspace'; Write-Host '=== Module 2 AI Diagnostics (:8002) ===' -ForegroundColor Magenta; & '$pythonExe' -m uvicorn backend.module_2_diagnostics.service:app --port 8002 --reload --reload-dir backend/module_2_diagnostics"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args2

# 3. Action Engine (Port 8003)
$args3 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[3] Action Engine (:8003)'; cd '$workspace'; Write-Host '=== Module 3 Action Engine (:8003) ===' -ForegroundColor Green; & '$pythonExe' -m uvicorn backend.module_3_action_engine.service:app --port 8003 --reload --reload-dir backend/module_3_action_engine"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args3

# 4. HealOps Load Balancer (Port 8080)
$args4 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[4] HealOps Load Balancer (:8080)'; cd '$workspace'; Write-Host '=== HealOps Load Balancer (:8080) ===' -ForegroundColor White; & '$pythonExe' -m uvicorn backend.module_4_control_portal.load_balancer.lb_service:app --port 8080 --reload --reload-dir backend/module_4_control_portal/load_balancer"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args4

# 5. Target App Storefront Primary (Port 8082)
$args5 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[5] ShopStream Primary (:8082)'; cd '$workspace\target_app_3'; Write-Host '=== ShopStream Primary (:8082) ===' -ForegroundColor Yellow; & '$pythonExe' main.py"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args5

# 6. Target App Storefront Secondary Replica (Port 8084)
$args6 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[6] ShopStream Replica (:8084)'; cd '$workspace\target_app_3'; Write-Host '=== ShopStream Replica (:8084) ===' -ForegroundColor DarkYellow; & '$pythonExe' replica_runner.py"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args6

# 7. React SRE Dashboard (Port 3000)
$args7 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[7] React SRE Dashboard (:3000)'; cd '$workspace\frontend_sre_dashboard'; Write-Host '=== React SRE Dashboard (:3000) ===' -ForegroundColor Blue; npm run dev"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args7

# 8. HealOps Cloud Marketplace (Port 3001)
$args8 = @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle = '[8] HealOps Cloud Marketplace (:3001)'; cd '$workspace\frontend_shopstream'; Write-Host '=== HealOps Cloud Marketplace (:3001) ===' -ForegroundColor DarkGreen; npm run dev"
)
Start-Process -FilePath "powershell.exe" -ArgumentList $args8

Write-Host "`nAll 8 separate service windows have popped open on your screen!" -ForegroundColor Green
Write-Host "  - HealOps SRE Dashboard        : http://localhost:3000" -ForegroundColor Cyan
Write-Host "  - HealOps Cloud Marketplace    : http://localhost:3001" -ForegroundColor Green
Write-Host "  - Target App E-Commerce (LB)   : http://localhost:8080" -ForegroundColor Yellow
Write-Host "  - Target App Primary Node A    : http://localhost:8082" -ForegroundColor DarkYellow
Write-Host "  - Target App Secondary Node B  : http://localhost:8084" -ForegroundColor DarkYellow
Write-Host "To STOP all services at once, run: .\stop_all.ps1 or python stop_all.py" -ForegroundColor Cyan
