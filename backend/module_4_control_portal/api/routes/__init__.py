"""
API Route controllers sub-package.
"""

try:
    from backend.module_4_control_portal.api.routes.alerts_route import router as alerts_router
    from backend.module_4_control_portal.api.routes.execution_route import router as execution_router
except ImportError:
    from module_4_control_portal.api.routes.alerts_route import router as alerts_router
    from module_4_control_portal.api.routes.execution_route import router as execution_router

__all__ = ["alerts_router", "execution_router"]
