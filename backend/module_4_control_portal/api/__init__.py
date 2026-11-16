"""
API Gateway sub-package for routing alerts, diagnostics, and human-in-the-loop approvals.
"""

try:
    from backend.module_4_control_portal.api.main import app
except ImportError:
    from module_4_control_portal.api.main import app

__all__ = ["app"]
