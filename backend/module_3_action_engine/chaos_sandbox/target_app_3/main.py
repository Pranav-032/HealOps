"""
ShopStream target_app_3 wrapper inside chaos_sandbox.
Imports and delegates directly to target_app_3.main.app so both
import paths work seamlessly.
"""
import os
import sys

# Ensure HealOps workspace root is in sys.path
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from target_app_3.main import CATALOG, COUPONS, INVENTORY, PRODUCT_VIEW_LOG, app

__all__ = ["CATALOG", "COUPONS", "INVENTORY", "PRODUCT_VIEW_LOG", "app"]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.module_3_action_engine.chaos_sandbox.target_app_3.main:app",
        host="0.0.0.0",
        port=8082,
        reload=True,
    )
