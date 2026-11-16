"""
ShopStream Secondary Replica Runner (Node B)
Runs target_app_3 on Port 8084 as a secondary high-availability instance
behind the HealOps Load Balancer (:8080).
"""
import os
import sys

os.environ["SHOPSTREAM_PORT"] = "8084"

# Add target_app_3 to sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

import uvicorn
from main import app

if __name__ == "__main__":
    print("============================================================")
    print("  ShopStream Secondary Replica (Node B)")
    print("  Listening on: http://localhost:8084")
    print("  Serving High-Availability Traffic behind Load Balancer (:8080)")
    print("============================================================")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8084,
        log_level="info",
    )
