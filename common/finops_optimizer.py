"""
HealOps FinOps & Cloud Resource Right-Sizing Optimizer.
Analyzes container memory & CPU utilization trajectories, calculates P50/P90/P99 actual load,
estimates monthly cloud infrastructure cost waste, and recommends optimal container resource limits.
"""
import logging
from typing import Any

logger = logging.getLogger("healops.finops_optimizer")

# Standard Cloud Pricing Reference (AWS EC2 / Fargate / GCP Cloud Run average)
RAM_COST_PER_GB_MONTH = 3.65    # ~$0.005 / GB-hr
CPU_COST_PER_VCPU_MONTH = 29.20  # ~$0.040 / vCPU-hr


class FinOpsOptimizer:
    """Calculates P99 container resource utilization and outputs optimal cost-saving limits."""

    @classmethod
    def analyze_service_resources(
        cls,
        service_name: str = "target_app_3_shopstream",
        allocated_ram_mb: float = 2048.0,
        allocated_cpus: float = 2.0,
        observed_samples_ram: list[float] | None = None,
        observed_samples_cpu: list[float] | None = None,
    ) -> dict[str, Any]:
        """
        Calculates P99 resource demand, waste vs allocation, and cloud dollar savings.
        """
        # Default realistic telemetry profile if none passed
        ram_samples = observed_samples_ram or [
            180.0, 195.0, 210.0, 240.0, 285.0, 310.0, 260.0, 290.0, 340.0, 320.0
        ]
        cpu_samples = observed_samples_cpu or [
            0.15, 0.18, 0.22, 0.35, 0.45, 0.30, 0.25, 0.40, 0.52, 0.38
        ]

        sorted_ram = sorted(ram_samples)
        sorted_cpu = sorted(cpu_samples)

        p50_ram = sorted_ram[int(len(sorted_ram) * 0.50)]
        p90_ram = sorted_ram[int(len(sorted_ram) * 0.90)]
        p99_ram = sorted_ram[-1]

        p50_cpu = sorted_cpu[int(len(sorted_cpu) * 0.50)]
        p90_cpu = sorted_cpu[int(len(sorted_cpu) * 0.90)]
        p99_cpu = sorted_cpu[-1]

        # Recommended limits: P99 peak + 30% safety buffer
        recommended_ram_mb = round(p99_ram * 1.30, 0)
        recommended_cpus = round(max(p99_cpu * 1.30, 0.25), 2)

        # Current vs Recommended Monthly Costs
        current_ram_cost = (allocated_ram_mb / 1024.0) * RAM_COST_PER_GB_MONTH
        current_cpu_cost = allocated_cpus * CPU_COST_PER_VCPU_MONTH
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
            "allocated_ram_mb": allocated_ram_mb,
            "allocated_cpus": allocated_cpus,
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
