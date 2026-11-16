"""HealOps Backend Services Package.

Contains all core backend microservices:
- module_1_telemetry
- module_2_diagnostics
- module_3_action_engine
- module_4_control_portal
"""
import os
import sys

_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
_WORKSPACE_ROOT = os.path.dirname(_BACKEND_DIR)

for _dir in [_WORKSPACE_ROOT, _BACKEND_DIR]:
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
