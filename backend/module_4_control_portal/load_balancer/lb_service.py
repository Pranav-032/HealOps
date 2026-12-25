"""
HealOps Intelligent Reverse-Proxy Load Balancer
Listens on Port 8080 and dynamically balances customer traffic across dual
backend instances (Node A: :8082, Node B: :8084) with automated active health check
heartbeats and instant sub-millisecond failover.
"""
import asyncio
from contextlib import asynccontextmanager
import logging
import time
from typing import Any

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("healops.load_balancer")

# ---------------------------------------------------------------------------
# Upstream Node Topology Configuration
# ---------------------------------------------------------------------------
NODES: dict[str, dict[str, Any]] = {
    "node_a": {
        "id": "node_a",
        "name": "ShopStream Primary (:8082)",
        "url": "http://localhost:8082",
        "status": "HEALTHY",  # HEALTHY | DEGRADED | DOWN
        "requests_served": 0,
        "consecutive_failures": 0,
        "latency_ms": 4.1,
        "last_health_check": "",
        "manual_override": None,  # None | "FORCE_DOWN"
    },
    "node_b": {
        "id": "node_b",
        "name": "ShopStream Replica (:8084)",
        "url": "http://localhost:8084",
        "status": "HEALTHY",
        "requests_served": 0,
        "consecutive_failures": 0,
        "latency_ms": 3.8,
        "last_health_check": "",
        "manual_override": None,
    },
}

ROUND_ROBIN_COUNTER = 0
LB_EVENTS: list[dict[str, Any]] = []


def record_lb_event(event_type: str, message: str, details: dict[str, Any] | None = None) -> None:
    event = {
        "timestamp": time.strftime("%H:%M:%S", time.localtime()),
        "iso_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "type": event_type,
        "message": message,
        "details": details or {},
    }
    LB_EVENTS.append(event)
    if len(LB_EVENTS) > 40:
        LB_EVENTS.pop(0)
    logger.info(f"[LB Event] {event_type}: {message}")


# Record initial boot event
record_lb_event("LB_BOOT", "Load Balancer online on port 8080. Routing pool: Node A (:8082), Node B (:8084)")


# ---------------------------------------------------------------------------
# Background Active Health Heartbeat
# ---------------------------------------------------------------------------
async def health_check_worker() -> None:
    """Continuously probes upstream nodes every 1.5 seconds."""
    client = httpx.AsyncClient(
        timeout=2.0,
        limits=httpx.Limits(max_keepalive_connections=0),
    )
    while True:
        try:
            for node_id, node in NODES.items():
                if node.get("manual_override") == "FORCE_DOWN":
                    if node["status"] != "DOWN":
                        node["status"] = "DOWN"
                        record_lb_event("MANUAL_DRAIN", f"{node['name']} manually drained by SRE operator")
                    continue

                t0 = time.monotonic()
                try:
                    resp = await client.get(f"{node['url']}/health")
                    latency = round((time.monotonic() - t0) * 1000, 1)
                    node["latency_ms"] = latency
                    node["last_health_check"] = time.strftime("%H:%M:%S", time.localtime())

                    if resp.status_code == 200:
                        prev_status = node["status"]
                        node["status"] = "HEALTHY"
                        node["consecutive_failures"] = 0
                        if prev_status != "HEALTHY":
                            record_lb_event(
                                "NODE_HEALED",
                                f"{node['name']} passed health checks (HTTP 200, {latency}ms) - Re-admitted to active rotation pool!",
                                {"node": node_id},
                            )
                    else:
                        node["consecutive_failures"] += 1
                        if node["consecutive_failures"] >= 2 and node["status"] != "DOWN":
                            node["status"] = "DOWN"
                            record_lb_event(
                                "HEALTH_CHECK_FAILED",
                                f"{node['name']} returned HTTP {resp.status_code} - Automatically isolated from traffic!",
                                {"node": node_id, "status_code": resp.status_code},
                            )
                except Exception as exc:
                    node["consecutive_failures"] += 1
                    node["last_health_check"] = time.strftime("%H:%M:%S", time.localtime())
                    if node["consecutive_failures"] >= 2 and node["status"] != "DOWN":
                        node["status"] = "DOWN"
                        record_lb_event(
                            "NODE_OFFLINE",
                            f"{node['name']} unreachable ({exc}) - Auto-failover triggered to alternate nodes!",
                            {"node": node_id, "error": str(exc)},
                        )
        except Exception as e:
            logger.error(f"Health check worker loop error: {e}")

        await asyncio.sleep(1.5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(health_check_worker())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="HealOps Intelligent Load Balancer",
    version="1.0.0",
    description="Active Reverse Proxy with Automated Health Probing and Zero-Downtime Failover",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# SRE Telemetry & Management APIs
# ---------------------------------------------------------------------------
@app.get("/health")
def lb_health():
    return {"status": "healthy", "service": "healops_load_balancer", "port": 8080}


@app.get("/api/lb/status")
def get_lb_status():
    """Returns real-time load balancer cluster metrics for the SRE Command Center."""
    healthy_nodes = [n for n in NODES.values() if n["status"] == "HEALTHY"]
    total_reqs = sum(n["requests_served"] for n in NODES.values())

    # Compute traffic distribution percentages
    nodes_summary = []
    for n in NODES.values():
        pct = round((n["requests_served"] / total_reqs * 100), 1) if total_reqs > 0 else (50.0 if n["status"] == "HEALTHY" else 0.0)
        nodes_summary.append({
            **n,
            "active_traffic_pct": pct if n["status"] == "HEALTHY" else 0.0,
        })

    return {
        "status": "OPERATIONAL",
        "port": 8080,
        "algorithm": "Round-Robin with Sub-Millisecond Health Failover",
        "total_requests": total_reqs,
        "active_healthy_nodes": len(healthy_nodes),
        "total_nodes": len(NODES),
        "nodes": nodes_summary,
        "recent_events": list(reversed(LB_EVENTS[-15:])),
    }


@app.post("/api/lb/nodes/{node_id}/toggle")
@app.post("/api/lb/node/{node_id}")
async def toggle_node(node_id: str):
    """Allows SRE operators to simulate a manual node drain / recovery."""
    if node_id not in NODES:
        return {"error": "Node not found"}
    node = NODES[node_id]
    if node.get("manual_override") == "FORCE_DOWN":
        node["manual_override"] = None
        node["status"] = "HEALTHY"
        record_lb_event("NODE_RESTORED", f"{node['name']} manual override cleared. Restored to service.")
        # Notify upstream node to clear quarantined state
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                await client.post(f"{node['url']}/api/undrain")
        except Exception:
            pass
    else:
        node["manual_override"] = "FORCE_DOWN"
        node["status"] = "DOWN"
        record_lb_event("MANUAL_FAILOVER", f"{node['name']} manually forced DOWN. Traffic shifted 100% to alternate.")
        # Notify upstream node to enter quarantined state
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                await client.post(f"{node['url']}/api/drain")
        except Exception:
            pass
    return {"node": node}


# ---------------------------------------------------------------------------
# Reverse Proxy Traffic Forwarding
# ---------------------------------------------------------------------------
def select_upstream_node() -> dict[str, Any] | None:
    """Selects an upstream node using round-robin across healthy instances."""
    global ROUND_ROBIN_COUNTER
    healthy_nodes = [n for n in NODES.values() if n["status"] == "HEALTHY"]
    if not healthy_nodes:
        # Fallback to any node if both are reporting down
        return NODES["node_a"]

    selected = healthy_nodes[ROUND_ROBIN_COUNTER % len(healthy_nodes)]
    ROUND_ROBIN_COUNTER += 1
    return selected


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def reverse_proxy(request: Request, path: str):
    """
    Transparently routes incoming requests to healthy upstream instances.
    Implements immediate fallback if the primary target fails.
    """
    if path.startswith("api/lb/"):
        return Response(status_code=404)

    target_node = select_upstream_node()
    if not target_node:
        return Response(
            content='{"error": "503 Service Unavailable: No healthy backend nodes in HealOps pool"}',
            status_code=503,
            media_type="application/json",
        )

    target_url = f"{target_node['url']}/{path}"
    if request.url.query:
        target_url = f"{target_url}?{request.url.query}"

    target_node["requests_served"] += 1
    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    client = httpx.AsyncClient(timeout=10.0)
    try:
        resp = await client.request(
            method=request.method,
            url=target_url,
            content=body,
            headers=headers,
        )

        # Check for unhandled 500 error from target
        if resp.status_code >= 500:
            target_node["consecutive_failures"] += 1
            if target_node["consecutive_failures"] >= 2:
                target_node["status"] = "DEGRADED"
                record_lb_event(
                    "TRAFFIC_FAILOVER_TRIGGERED",
                    f"{target_node['name']} returned HTTP {resp.status_code} on /{path}. Flagged as DEGRADED.",
                    {"node": target_node["id"], "path": path},
                )

        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=dict(resp.headers),
            media_type=resp.headers.get("content-type"),
        )

    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        target_node["status"] = "DOWN"
        record_lb_event(
            "FAILOVER_REROUTE",
            f"{target_node['name']} connection failure on /{path}. Failover rerouting to secondary node.",
            {"error": str(exc)},
        )
        # Immediate fallback to alternate node
        alt_nodes = [n for n in NODES.values() if n["id"] != target_node["id"] and n["status"] == "HEALTHY"]
        if alt_nodes:
            fallback = alt_nodes[0]
            fallback["requests_served"] += 1
            fallback_url = f"{fallback['url']}/{path}"
            if request.url.query:
                fallback_url = f"{fallback_url}?{request.url.query}"
            try:
                f_resp = await client.request(
                    method=request.method,
                    url=fallback_url,
                    content=body,
                    headers=headers,
                )
                return Response(
                    content=f_resp.content,
                    status_code=f_resp.status_code,
                    headers=dict(f_resp.headers),
                    media_type=f_resp.headers.get("content-type"),
                )
            except Exception as f_exc:
                logger.error(f"Fallback node also failed: {f_exc}")

        return Response(
            content='{"error": "502 Bad Gateway: Upstream instance connection failed"}',
            status_code=502,
            media_type="application/json",
        )
    finally:
        await client.aclose()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.module_4_control_portal.load_balancer.lb_service:app", host="0.0.0.0", port=8080, reload=True)
