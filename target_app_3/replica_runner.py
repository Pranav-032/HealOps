"""
ShopStream Secondary Replica Runner (Node B)
Runs target_app_3 on Port 8084 as a secondary high-availability instance
behind the HealOps Load Balancer (:8080).
"""
import os
import sys

os.environ["SHOPSTREAM_PORT"] = "8084"

# Ensure target_app_3 is on sys.path and PYTHONPATH for Uvicorn reloader subprocesses
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)
existing_pypath = os.environ.get("PYTHONPATH", "")
if CURRENT_DIR not in existing_pypath.split(os.pathsep):
    os.environ["PYTHONPATH"] = f"{CURRENT_DIR}{os.pathsep}{existing_pypath}" if existing_pypath else CURRENT_DIR

import uvicorn

if __name__ == "__main__":
    print("============================================================")
    print("  ShopStream Secondary Replica (Node B)")
    print("  Listening on: http://localhost:8084")
    print("  Serving High-Availability Traffic behind Load Balancer (:8080)")
    print("============================================================")
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8084,
        app_dir=CURRENT_DIR,
        reload=True,
        reload_dirs=[CURRENT_DIR],
        reload_includes=["*.py"],
        reload_excludes=["*.db*", "*.tmp", ".*"],
        timeout_graceful_shutdown=2,
        log_level="info",
    )
