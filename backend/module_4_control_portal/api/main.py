import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from common.config import settings
try:
    from backend.module_4_control_portal.api.routes.alerts_route import router as alerts_router
    from backend.module_4_control_portal.api.routes.execution_route import router as execution_router
except ImportError:
    from module_4_control_portal.api.routes.alerts_route import router as alerts_router
    from module_4_control_portal.api.routes.execution_route import router as execution_router

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("healops.control_portal.main")

app = FastAPI(
    title="HealOps Gateway & Operations Control Portal",
    version="2.0.0",
    description=(
        "Central API Gateway managing active alert caching, AI diagnostic dispatch, "
        "human-in-the-loop approvals, and remediation audit logs."
    ),
)

# ---------------------------------------------------------------------------
# CORS — explicit local origins; credentials=False (required with wildcard-style
# local dev). Both Streamlit (8501) and the HTML dashboard (served from 8000)
# must be included.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Route registration
#   alerts_router    → /api/v1/alerts/*      (prefix set inside router)
#   execution_router → /api/v1/execution/*   (prefix set inside router)
#                      /api/v1/diagnostics/  (callback from Module 2)
# ---------------------------------------------------------------------------
app.include_router(alerts_router)
app.include_router(execution_router)


# ---------------------------------------------------------------------------
# Static frontend — dashboard files live in dashboard/ (sibling of api/)
# Mounted at /dashboard so browser requests /dashboard/index.html etc.
# index.html references style.css and app.js with relative URLs, which the
# browser resolves to /dashboard/style.css and /dashboard/app.js — matching
# the mount point.
# ---------------------------------------------------------------------------
_dashboard_dir = os.path.join(os.path.dirname(__file__), "..", "dashboard")
_dashboard_dir = os.path.normpath(_dashboard_dir)

if os.path.isdir(_dashboard_dir):
    app.mount(
        "/dashboard",
        StaticFiles(directory=_dashboard_dir, html=True),
        name="dashboard",
    )
    logger.info(f"Static dashboard mounted from: {_dashboard_dir}")
else:
    logger.error(f"Dashboard directory not found at: {_dashboard_dir} — static files will NOT be served.")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health")
def health_check():
    """Health check endpoint for Module 4 API Gateway."""
    return {"status": "ONLINE", "gateway_port": 8000}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.module_4_control_portal.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        reload_dirs=["backend/module_4_control_portal"],
    )