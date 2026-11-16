"""
HealOps - 1-Click Multi-Service Port Terminator (Cross-Platform)
Terminates any process running on ports 8000, 8002, 8003, 8082, and 8501.
"""

import os
import signal
import subprocess
import sys

PORTS = [8000, 8002, 8003, 8080, 8082, 8084, 8501, 3000, 3001]

def kill_processes_on_ports(ports):
    print("=" * 60)
    print("  Stopping all HealOps services...")
    print("=" * 60)

    killed = set()

    for port in ports:
        if sys.platform == "win32":
            cmd = f'netstat -ano | findstr :{port}'
            try:
                out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
                for line in out.strip().splitlines():
                    parts = line.split()
                    if len(parts) >= 5 and "LISTENING" in parts[3]:
                        pid = int(parts[-1])
                        if pid and pid > 4 and pid not in killed:
                            killed.add(pid)
                            try:
                                subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                                print(f"  [KILL] Stopped PID {pid} listening on port {port}")
                            except Exception as e:
                                print(f"  [WARN] Failed to kill PID {pid}: {e}")
            except subprocess.CalledProcessError:
                print(f"  [OK] Port {port} is clean.")
        else:
            try:
                out = subprocess.check_output(f"lsof -ti :{port}", shell=True, text=True)
                for pid_str in out.strip().splitlines():
                    pid = int(pid_str)
                    if pid and pid not in killed:
                        killed.add(pid)
                        os.kill(pid, signal.SIGKILL)
                        print(f"  [KILL] Stopped PID {pid} on port {port}")
            except subprocess.CalledProcessError:
                print(f"  [OK] Port {port} is clean.")

    print("\n[OK] All HealOps services have been stopped successfully.")

if __name__ == "__main__":
    kill_processes_on_ports(PORTS)
