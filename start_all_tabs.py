"""
HealOps - 1-Click Multi-Tab Launcher
Launches all 8 services into Windows Terminal with 8 labeled tabs or separate windows:
1. Gateway-8000
2. Diagnostics-8002
3. ActionEngine-8003
4. LoadBalancer-8080
5. Backend-Primary-8082
6. Backend-Replica-8084
7. SRE-Dashboard-React-3000
8. ShopStream-Store-React-3001
"""

import os
import shutil
import subprocess
import sys

WORKSPACE = r"d:\HealOps"
PYTHON_EXE = os.path.join(WORKSPACE, "venv", "Scripts", "python.exe")
DASHBOARD_DIR = os.path.join(WORKSPACE, "frontend_sre_dashboard")
STOREFRONT_DIR = os.path.join(WORKSPACE, "frontend_shopstream")

if not os.path.exists(PYTHON_EXE):
    PYTHON_EXE = sys.executable

def main():
    print("=" * 60)
    print("  HealOps Autonomous Self-Healing Infrastructure")
    print("  Launching all 8 services with Load Balancer & React Frontends...")
    print("=" * 60)

    wt_path = shutil.which("wt.exe") or shutil.which("wt")

    if wt_path:
        print("Windows Terminal detected. Opening 8 labeled tabs in 1 window...")
        
        args = [
            "wt.exe", "-w", "0",
            # Tab 1: Gateway
            "new-tab", "--title", "Gateway-8000", "-d", WORKSPACE,
            "cmd.exe", "/k", f'title Gateway-8000 && "{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.api.main:app --port 8000 --reload --reload-dir backend/module_4_control_portal',
            ";",
            # Tab 1b: Telemetry Service
            "new-tab", "--title", "Telemetry-8001", "-d", WORKSPACE,
            "cmd.exe", "/k", f'title Telemetry-8001 && "{PYTHON_EXE}" -m uvicorn backend.module_1_telemetry.app:app --port 8001 --reload --reload-dir backend/module_1_telemetry',
            ";",
            # Tab 2: Diagnostics
            "new-tab", "--title", "Diagnostics-8002", "-d", WORKSPACE,
            "cmd.exe", "/k", f'title Diagnostics-8002 && "{PYTHON_EXE}" -m uvicorn backend.module_2_diagnostics.service:app --port 8002 --reload --reload-dir backend/module_2_diagnostics',
            ";",
            # Tab 3: Action Engine
            "new-tab", "--title", "ActionEngine-8003", "-d", WORKSPACE,
            "cmd.exe", "/k", f'title ActionEngine-8003 && "{PYTHON_EXE}" -m uvicorn backend.module_3_action_engine.service:app --port 8003 --reload --reload-dir backend/module_3_action_engine',
            ";",
            # Tab 4: Load Balancer
            "new-tab", "--title", "LoadBalancer-8080", "-d", WORKSPACE,
            "cmd.exe", "/k", f'title LoadBalancer-8080 && "{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.load_balancer.lb_service:app --port 8080 --reload --reload-dir backend/module_4_control_portal/load_balancer',
            ";",
            # Tab 5: Storefront Primary
            "new-tab", "--title", "Primary-8082", "-d", os.path.join(WORKSPACE, "target_app_3"),
            "cmd.exe", "/k", f'title Primary-8082 && "{PYTHON_EXE}" main.py',
            ";",
            # Tab 6: Storefront Replica
            "new-tab", "--title", "Replica-8084", "-d", os.path.join(WORKSPACE, "target_app_3"),
            "cmd.exe", "/k", f'title Replica-8084 && "{PYTHON_EXE}" replica_runner.py',
            ";",
            # Tab 7: React SRE Dashboard
            "new-tab", "--title", "SRE-Portal-3000", "-d", DASHBOARD_DIR,
            "cmd.exe", "/k", 'title SRE-Portal-3000 && npm run dev',
            ";",
            # Tab 8: React ShopStream Storefront
            "new-tab", "--title", "Storefront-3001", "-d", STOREFRONT_DIR,
            "cmd.exe", "/k", 'title Storefront-3001 && npm run dev',
        ]

        subprocess.Popen(args)
    else:
        print("Windows Terminal (wt.exe) not found. Opening 8 separate command windows...")
        services = [
            ("Gateway-8000", WORKSPACE, f'"{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.api.main:app --port 8000 --reload --reload-dir backend/module_4_control_portal'),
            ("Telemetry-8001", WORKSPACE, f'"{PYTHON_EXE}" -m uvicorn backend.module_1_telemetry.app:app --port 8001 --reload --reload-dir backend/module_1_telemetry'),
            ("Diagnostics-8002", WORKSPACE, f'"{PYTHON_EXE}" -m uvicorn backend.module_2_diagnostics.service:app --port 8002 --reload --reload-dir backend/module_2_diagnostics'),
            ("ActionEngine-8003", WORKSPACE, f'"{PYTHON_EXE}" -m uvicorn backend.module_3_action_engine.service:app --port 8003 --reload --reload-dir backend/module_3_action_engine'),
            ("LoadBalancer-8080", WORKSPACE, f'"{PYTHON_EXE}" -m uvicorn backend.module_4_control_portal.load_balancer.lb_service:app --port 8080 --reload --reload-dir backend/module_4_control_portal/load_balancer'),
            ("Primary-8082", os.path.join(WORKSPACE, "target_app_3"), f'"{PYTHON_EXE}" main.py'),
            ("Replica-8084", os.path.join(WORKSPACE, "target_app_3"), f'"{PYTHON_EXE}" replica_runner.py'),
            ("SRE-Portal-3000", DASHBOARD_DIR, 'npm run dev'),
            ("HealOps-Marketplace-3001", STOREFRONT_DIR, 'npm run dev'),
        ]
        for title, cwd, cmd in services:
            subprocess.Popen(f'start "{title}" cmd /k "cd /d {cwd} && {cmd}"', shell=True)

    print("\nAll 8 HealOps services have been launched!")
    print("  - HealOps SRE Dashboard        : http://localhost:3000")
    print("  - HealOps Cloud Marketplace    : http://localhost:3001")
    print("  - Target App E-Commerce (LB)   : http://localhost:8080")
    print("  - Target App Primary Node A    : http://localhost:8082")
    print("  - Target App Secondary Node B  : http://localhost:8084")
    print("To STOP all services at once, run: python stop_all.py or .\\stop_all.ps1")

if __name__ == "__main__":
    main()
