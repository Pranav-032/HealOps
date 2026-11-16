import logging
import os
import threading

from fastapi import FastAPI, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chaos_target_app")

app = FastAPI(
    title="HealOps Chaos Target Application",
    version="0.1.0",
    description="Target microservice designed with injectable fault vectors for SRE verification."
)

# Prometheus Metrics
REQUEST_COUNT = Counter("http_requests_total", "Total HTTP Requests", ["method", "endpoint"])
MEMORY_USAGE_GAUGE = Gauge("simulated_memory_bytes", "Simulated Memory Usage")
CPU_SPIKE_GAUGE = Gauge("simulated_cpu_load", "Simulated CPU Load Flag")

# Global state to hold leaked memory objects
LEAK_MEMORY_BUFFER: list[bytes] = []
IS_CPU_SPIKING = False


def _cpu_spike_worker():
    """Background thread function to simulate 100% CPU thread lockup."""
    global IS_CPU_SPIKING
    logger.warning("CPU spike worker thread initiated!")
    while IS_CPU_SPIKING:
        # Busy loop to consume CPU cycles
        _ = 2 ** 20


@app.get("/health")
def health_check():
    """Health endpoint used by container orchestrator monitoring."""
    REQUEST_COUNT.labels(method="GET", endpoint="/health").inc()
    return {"status": "healthy", "service": "chaos_target_app"}


@app.get("/metrics")
def metrics():
    """Prometheus metrics endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/cause-leak")
def cause_memory_leak(size_mb: int = 100):
    """Dynamically allocates memory chunks to trigger high RSS and OOM conditions."""
    REQUEST_COUNT.labels(method="POST", endpoint="/cause-leak").inc()
    try:
        # Allocate bytes buffer (~size_mb MB)
        chunk = bytes(size_mb * 1024 * 1024)
        LEAK_MEMORY_BUFFER.append(chunk)
        
        current_mb = len(LEAK_MEMORY_BUFFER) * size_mb
        MEMORY_USAGE_GAUGE.set(current_mb * 1024 * 1024)
        logger.error(f"Simulating memory leak! Allocated {size_mb} MB. Total leaked: {current_mb} MB.")
        return {
            "status": "leak_triggered",
            "allocated_mb": size_mb,
            "total_allocated_mb": current_mb
        }
    except MemoryError:
        logger.critical("Memory allocation limit hit! OutOfMemory exception raised.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="java.lang.OutOfMemoryError: Container heap memory limit exceeded"
        )


@app.post("/cause-cpu-spike")
def cause_cpu_spike():
    """Triggers an un-bounded busy loop thread to simulate CPU throttling."""
    REQUEST_COUNT.labels(method="POST", endpoint="/cause-cpu-spike").inc()
    global IS_CPU_SPIKING
    if not IS_CPU_SPIKING:
        IS_CPU_SPIKING = True
        CPU_SPIKE_GAUGE.set(1.0)
        thread = threading.Thread(target=_cpu_spike_worker, daemon=True)
        thread.start()
        logger.error("CPU spike worker initiated successfully.")
        return {"status": "cpu_spike_started", "message": "Thread lockup active."}
    return {"status": "already_active", "message": "CPU spike thread already running."}


@app.post("/cause-crash")
def cause_container_crash():
    """Forces instant runtime termination to simulate CrashLoopBackOff states."""
    REQUEST_COUNT.labels(method="POST", endpoint="/cause-crash").inc()
    logger.critical("Fatal exception triggered! Exiting container process immediately.")
    # Exit process with error code to trigger container crash loop
    os._exit(1)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)