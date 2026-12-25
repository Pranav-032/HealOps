"""
HealOps - 1-Click 8 Separate Windows Launcher
Spawns 8 distinct visible console windows on the active desktop:
1. HealOps Gateway [Port 8000]
2. AI Diagnostics [Port 8002]
3. Action Engine [Port 8003]
4. HealOps Load Balancer [Port 8080]
5. ShopStream Primary [Port 8082]
6. ShopStream Replica [Port 8084]
7. React SRE Dashboard [Port 3000]
8. React ShopStream Storefront [Port 3001]
"""

import os
import subprocess
import sys

WORKSPACE = r"d:\HealOps"
VENV_PYTHON = os.path.join(WORKSPACE, "venv", "Scripts", "python.exe")
PYTHON_EXE = VENV_PYTHON if os.path.exists(VENV_PYTHON) else sys.executable
DASHBOARD_DIR = os.path.join(WORKSPACE, "frontend_sre_dashboard")
STOREFRONT_DIR = os.path.join(WORKSPACE, "frontend_shopstream")

def main():
    print("============================================================")
    print("  HealOps Autonomous Self-Healing Infrastructure")
    print("  Popping open 8 separate visible windows on your desktop...")
    print("============================================================")

    services = [
        (
            "1. HealOps Gateway [Port 8000]",
            WORKSPACE,
            f'title [1] HealOps Gateway (8000) && color 0B && "{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.api.main:app --port 8000 --reload --reload-dir backend/module_4_control_portal',
        ),
        (
            "1b. Telemetry Ingest [Port 8001]",
            WORKSPACE,
            f'title [1b] HealOps Telemetry (8001) && color 03 && "{PYTHON_EXE}" -m uvicorn backend.module_1_telemetry.app:app --port 8001 --reload --reload-dir backend/module_1_telemetry',
        ),
        (
            "2. AI Diagnostics [Port 8002]",
            WORKSPACE,
            f'title [2] AI Diagnostics (8002) && color 0D && "{PYTHON_EXE}" -m uvicorn backend.module_2_diagnostics.service:app --port 8002 --reload --reload-dir backend/module_2_diagnostics',
        ),
        (
            "3. Action Engine [Port 8003]",
            WORKSPACE,
            f'title [3] Action Engine (8003) && color 0A && "{PYTHON_EXE}" -m uvicorn backend.module_3_action_engine.service:app --port 8003 --reload --reload-dir backend/module_3_action_engine',
        ),
        (
            "4. HealOps Load Balancer [Port 8080]",
            WORKSPACE,
            f'title [4] HealOps Load Balancer (8080) && color 0F && "{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.load_balancer.lb_service:app --port 8080 --reload --reload-dir backend/module_4_control_portal/load_balancer',
        ),
        (
            "5. ShopStream Primary [Port 8082]",
            os.path.join(WORKSPACE, "target_app_3"),
            f'title [5] ShopStream Primary (8082) && color 0E && "{PYTHON_EXE}" main.py',
        ),
        (
            "6. ShopStream Replica [Port 8084]",
            os.path.join(WORKSPACE, "target_app_3"),
            f'title [6] ShopStream Replica (8084) && color 06 && "{PYTHON_EXE}" replica_runner.py',
        ),
        (
            "7. React SRE Dashboard [Port 3000]",
            DASHBOARD_DIR,
            'title [7] React SRE Dashboard (3000) && color 09 && npm run dev',
        ),
        (
            "8. React Storefront [Port 3001]",
            STOREFRONT_DIR,
            'title [8] React Storefront (3001) && color 0C && npm run dev',
        ),
    ]

    CREATE_NEW_CONSOLE = 0x00000010  # Win32 CREATE_NEW_CONSOLE flag

    for title, cwd, cmd in services:
        full_cmd = f'cmd.exe /k "cd /d {cwd} && {cmd}"'
        subprocess.Popen(
            full_cmd,
            creationflags=CREATE_NEW_CONSOLE,
        )

    print("\n[OK] 8 separate command windows have popped open on your screen!")
    print("  - SRE Dashboard (React) : http://localhost:3000")
    print("  - ShopStream (React)    : http://localhost:3001")
    print("  - Load Balancer API     : http://localhost:8080/api/lb/status")
    print("To STOP all services at once, run: python stop_all.py or .\\stop_all.ps1")

if __name__ == "__main__":
    main()
