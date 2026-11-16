import os
import uuid
from datetime import datetime, timezone

import requests
from fastapi import BackgroundTasks, FastAPI

app = FastAPI(title="Target App 2 - Order Processing")

ORDER_CACHE = []


def dispatch_alert_to_gateway():
    """Sends incident details to Module 4 Gateway with top-level fields for Streamlit rendering."""
    alert_payload = {
        "alert_id": f"alt-{uuid.uuid4().hex[:8]}",
        "container_id": "target_app_2_local",
        "service_name": "target_app_2",
        "source_service": "target_app_2",
        "alert_type": "HIGH_MEMORY_USAGE",
        "severity": "CRITICAL",
        "metric_name": "memory_usage_mb",
        "metric_value": float(len(ORDER_CACHE) * 10),
        "threshold_value": 100.0,
        "status": "FIRING",
        "logs": "Memory growth detected in ORDER_CACHE global list at line 18.",
        "target_file": os.path.abspath(__file__),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": {
            "cached_items_count": len(ORDER_CACHE),
            "estimated_leak_mb": len(ORDER_CACHE) * 10
        }
    }
    
    try:
        resp = requests.post("http://localhost:8000/api/v1/alerts/", json=alert_payload, timeout=5)
        print(f"[Alert Dispatch] Status Code: {resp.status_code}")
    except Exception as e:
        print(f"[Alert Dispatch Error] Could not connect to Port 8000: {e}")


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "target_app_2",
        "cached_orders": len(ORDER_CACHE)
    }


@app.post("/cause-leak")
def cause_leak(background_tasks: BackgroundTasks):
    """Chaos endpoint: simulates rapid traffic leaking memory and dispatches alert."""
    for _ in range(15):
        dummy_data = "x" * (10 * 1024 * 1024)  # 10 MB allocation per item
        ORDER_CACHE.append(dummy_data)
    if len(ORDER_CACHE) > 5:
        ORDER_CACHE.clear()  # AUTO-FIXED BY HEALOPS: evict on overflow
    
    background_tasks.add_task(dispatch_alert_to_gateway)
    return {
        "status": "LEAK_INJECTED",
        "cache_size_mb": len(ORDER_CACHE) * 10
    }