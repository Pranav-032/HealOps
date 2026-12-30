"""
HealOps FinOps & Cloud Resource Right-Sizing Optimizer.
Samples live process RSS memory & non-blocking CPU utilization via cached `psutil`
handles (`proc.oneshot()`), tracks a rolling 20-sample window per service,
estimates monthly cloud waste, and outputs optimal container resource limits.
"""
from __future__ import annotations

from collections import deque
import logging
import os
import threading
import time
from typing import Any

import psutil

logger = logging.getLogger("healops.finops_optimizer")

# Standard Cloud Pricing Reference (AWS EC2 / Fargate / GCP Cloud Run average)
RAM_COST_PER_GB_MONTH = 3.65     # ~$0.005 / GB-hr
CPU_COST_PER_VCPU_MONTH = 29.20  # ~$0.040 / vCPU-hr

# Per-service baseline container allocations & port/cmdline discovery hints
_SERVICE_PROFILES: dict[str, dict[str, Any]] = {
    "target_app_3_shopstream": {
        "ports": {8082, 8084},
        "cmdline_hints": ("target_app_3", "8082", "8084", "replica_runner"),
        "baseline_ram_mb": 1024.0,
        "baseline_cpus": 2.0,
    },
    "target_app_3_replica": {
        "ports": {8084},
        "cmdline_hints": ("replica_runner", "8084"),
        "baseline_ram_mb": 512.0,
        "baseline_cpus": 1.0,
    },
    "healops_gateway": {
        "ports": {8000},
        "cmdline_hints": ("module_4_control_portal", "8000"),
        "baseline_ram_mb": 512.0,
        "baseline_cpus": 1.0,
        "allow_inproc_fallback": True,
    },
    "healops_diagnostics": {
        "ports": {8002},
        "cmdline_hints": ("module_2_diagnostics", "8002"),
        "baseline_ram_mb": 4096.0,
        "baseline_cpus": 2.0,
    },
    "ai_diagnostics": {
        "ports": {8002},
        "cmdline_hints": ("module_2_diagnostics", "8002"),
        "baseline_ram_mb": 4096.0,
        "baseline_cpus": 2.0,
    },
    "healops_action_engine": {
        "ports": {8003},
        "cmdline_hints": ("module_3_action_engine", "remediation_runner", "8003"),
        "baseline_ram_mb": 384.0,
        "baseline_cpus": 0.5,
    },
}


class FinOpsOptimizer:
    """Calculates P99 container resource utilization from live psutil process telemetry."""

    _LOCK = threading.Lock()
    _PROC_CACHE: dict[str, list[psutil.Process]] = {}
    _RAM_HISTORY: dict[str, deque[float]] = {}
    _CPU_HISTORY: dict[str, deque[float]] = {}

    @classmethod
    def _discover_processes(cls, service_name: str, profile: dict[str, Any]) -> list[psutil.Process]:
        """Resolves listening local PID(s) by TCP port first, with lightweight cmdline fallback."""
        ports: set[int] = set(profile.get("ports") or ())
        hints: tuple[str, ...] = tuple(h.lower() for h in (profile.get("cmdline_hints") or ()))

        found: dict[int, psutil.Process] = {}

        if ports:
            try:
                for conn in psutil.net_connections(kind="inet"):
                    if conn.status == psutil.CONN_LISTEN and conn.laddr and conn.laddr.port in ports and conn.pid:
                        if conn.pid not in found:
                            try:
                                proc = psutil.Process(conn.pid)
                                proc.cpu_percent(interval=None)
                                found[conn.pid] = proc
                                for child in proc.children(recursive=True):
                                    if child.pid not in found:
                                        child.cpu_percent(interval=None)
                                        found[child.pid] = child
                            except (psutil.NoSuchProcess, psutil.AccessDenied):
                                pass
            except Exception:
                pass

        # Fallback to current process + children for in-proc Gateway if socket lookup is restricted
        if not found and profile.get("allow_inproc_fallback"):
            try:
                proc = psutil.Process(os.getpid())
                proc.cpu_percent(interval=None)
                found[proc.pid] = proc
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        # Last-resort targeted cmdline check (collect all matching reloader/worker processes)
        if not found and hints:
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                try:
                    pname = (proc.info.get("name") or "").lower()
                    if "python" not in pname and "uvicorn" not in pname:
                        continue
                    cmd = " ".join(proc.info.get("cmdline") or ()).lower()
                    if any(h in cmd for h in hints):
                        proc.cpu_percent(interval=None)
                        found[proc.pid] = proc
                        for child in proc.children(recursive=True):
                            if child.pid not in found:
                                child.cpu_percent(interval=None)
                                found[child.pid] = child
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue

        return list(found.values())

    @classmethod
    def _sample_live_process(cls, service_name: str, profile: dict[str, Any]) -> dict[str, Any]:
        """Reads cached Process handles via `proc.oneshot()` in < 2 ms without blocking."""
        t0 = time.perf_counter()
        with cls._LOCK:
            cached = cls._PROC_CACHE.get(service_name, [])
            alive: list[psutil.Process] = []
            for proc in cached:
                try:
                    if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                        alive.append(proc)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            if not alive:
                alive = cls._discover_processes(service_name, profile)
                cls._PROC_CACHE[service_name] = alive

            if not alive:
                return {
                    "live": False,
                    "pids": [],
                    "rss_mb": None,
                    "cpu_vcpus": None,
                    "sampling_latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                }

            total_rss_bytes = 0
            total_cpu_pct = 0.0
            active_pids: list[int] = []

            for proc in alive:
                try:
                    with proc.oneshot():
                        mem = proc.memory_info()
                        cpu_pct = proc.cpu_percent(interval=None)
                    total_rss_bytes += int(mem.rss)
                    total_cpu_pct += float(cpu_pct or 0.0)
                    active_pids.append(proc.pid)
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue

            if not active_pids:
                cls._PROC_CACHE.pop(service_name, None)
                return {
                    "live": False,
                    "pids": [],
                    "rss_mb": None,
                    "cpu_vcpus": None,
                    "sampling_latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                }

            rss_mb = round(total_rss_bytes / (1024.0 * 1024.0), 2)
            # Convert percentage of single core into vCPU cores (floor 0.02 for active daemon)
            cpu_vcpus = round(max(total_cpu_pct / 100.0, 0.02), 3)

            ram_hist = cls._RAM_HISTORY.setdefault(service_name, deque(maxlen=20))
            cpu_hist = cls._CPU_HISTORY.setdefault(service_name, deque(maxlen=20))
            ram_hist.append(rss_mb)
            cpu_hist.append(cpu_vcpus)

            return {
                "live": True,
                "pids": active_pids,
                "rss_mb": rss_mb,
                "cpu_vcpus": cpu_vcpus,
                "ram_samples": list(ram_hist),
                "cpu_samples": list(cpu_hist),
                "sampling_latency_ms": round((time.perf_counter() - t0) * 1000, 3),
            }

    @classmethod
    def analyze_service_resources(
        cls,
        service_name: str = "target_app_3_shopstream",
        allocated_ram_mb: float | None = None,
        allocated_cpus: float | None = None,
        observed_samples_ram: list[float] | None = None,
        observed_samples_cpu: list[float] | None = None,
    ) -> dict[str, Any]:
        """
        Calculates P50/P90/P99 resource demand, cloud waste vs allocation, and cost savings
        from live on-demand `psutil` telemetry.
        """
        profile = _SERVICE_PROFILES.get(
            service_name,
            {
                "ports": set(),
                "cmdline_hints": (service_name.lower(),),
                "baseline_ram_mb": 512.0,
                "baseline_cpus": 1.0,
            },
        )
        effective_alloc_ram = float(
            allocated_ram_mb if allocated_ram_mb is not None else profile["baseline_ram_mb"]
        )
        effective_alloc_cpus = float(
            allocated_cpus if allocated_cpus is not None else profile["baseline_cpus"]
        )

        if observed_samples_ram is not None and observed_samples_cpu is not None:
            ram_samples = list(observed_samples_ram)
            cpu_samples = list(observed_samples_cpu)
            sample_meta = {
                "live": False,
                "pids": [],
                "rss_mb": ram_samples[-1] if ram_samples else None,
                "cpu_vcpus": cpu_samples[-1] if cpu_samples else None,
                "sampling_latency_ms": 0.0,
            }
            telemetry_source = "caller_samples"
        else:
            sample_meta = cls._sample_live_process(service_name, profile)
            if sample_meta["live"]:
                ram_samples = sample_meta["ram_samples"]
                cpu_samples = sample_meta["cpu_samples"]
                telemetry_source = "psutil.oneshot"
            else:
                ram_samples = [round(effective_alloc_ram * 0.15, 2)]
                cpu_samples = [0.05]
                telemetry_source = "process_not_detected"

        sorted_ram = sorted(ram_samples)
        sorted_cpu = sorted(cpu_samples)

        p50_ram = sorted_ram[min(int(len(sorted_ram) * 0.50), len(sorted_ram) - 1)]
        p90_ram = sorted_ram[min(int(len(sorted_ram) * 0.90), len(sorted_ram) - 1)]
        p99_ram = sorted_ram[-1]

        p50_cpu = sorted_cpu[min(int(len(sorted_cpu) * 0.50), len(sorted_cpu) - 1)]
        p90_cpu = sorted_cpu[min(int(len(sorted_cpu) * 0.90), len(sorted_cpu) - 1)]
        p99_cpu = sorted_cpu[-1]

        # Recommended limits: P99 peak + 25% safety buffer (avoid coarse clamp hiding service differences)
        recommended_ram_mb = max(round(p99_ram * 1.25, 0), 64.0)
        recommended_cpus = round(max(p99_cpu * 1.25, 0.10), 2)

        # Current vs Recommended Monthly Costs
        current_ram_cost = (effective_alloc_ram / 1024.0) * RAM_COST_PER_GB_MONTH
        current_cpu_cost = effective_alloc_cpus * CPU_COST_PER_VCPU_MONTH
        current_total_monthly = round(current_ram_cost + current_cpu_cost, 2)

        opt_ram_cost = (recommended_ram_mb / 1024.0) * RAM_COST_PER_GB_MONTH
        opt_cpu_cost = recommended_cpus * CPU_COST_PER_VCPU_MONTH
        optimized_total_monthly = round(opt_ram_cost + opt_cpu_cost, 2)

        monthly_savings = max(round(current_total_monthly - optimized_total_monthly, 2), 0.0)
        annual_savings = round(monthly_savings * 12.0, 2)
        reduction_pct = (
            round((monthly_savings / current_total_monthly) * 100, 1)
            if current_total_monthly > 0
            else 0.0
        )

        return {
            "service_name": service_name,
            "live_telemetry": bool(sample_meta["live"]),
            "telemetry_source": telemetry_source,
            "pid": sample_meta["pids"][0] if sample_meta["pids"] else None,
            "pids": sample_meta["pids"],
            "current_rss_mb": sample_meta["rss_mb"] if sample_meta["rss_mb"] is not None else p99_ram,
            "current_cpu_vcpus": sample_meta["cpu_vcpus"] if sample_meta["cpu_vcpus"] is not None else p99_cpu,
            "sample_count": len(ram_samples),
            "sampling_latency_ms": sample_meta["sampling_latency_ms"],
            "allocated_ram_mb": effective_alloc_ram,
            "allocated_cpus": effective_alloc_cpus,
            "p50_ram_mb": p50_ram,
            "p90_ram_mb": p90_ram,
            "p99_ram_mb": p99_ram,
            "p50_cpu": p50_cpu,
            "p90_cpu": p90_cpu,
            "p99_cpu": p99_cpu,
            "recommended_ram_mb": recommended_ram_mb,
            "recommended_cpus": recommended_cpus,
            "current_monthly_cost_usd": current_total_monthly,
            "optimized_monthly_cost_usd": optimized_total_monthly,
            "monthly_savings_usd": monthly_savings,
            "annual_savings_usd": annual_savings,
            "cost_reduction_pct": reduction_pct,
            "docker_compose_override": (
                f"services:\n"
                f"  {service_name}:\n"
                f"    deploy:\n"
                f"      resources:\n"
                f"        limits:\n"
                f"          cpus: '{recommended_cpus}'\n"
                f"          memory: {int(recommended_ram_mb)}M\n"
            ),
        }
