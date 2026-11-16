import logging
from typing import Any

import requests

logger = logging.getLogger("healops.action_engine.chaos_injector")


class ChaosInjector:
    """Programmatic injector to trigger failure modes on target test containers."""

    def __init__(self, target_url: str | None = None):
        self.target_url = target_url or "http://localhost:8000"

    def trigger_memory_leak(self, size_mb: int = 150) -> dict[str, Any]:
        """Triggers a memory leak on target application to induce high RSS memory usage."""
        url = f"{self.target_url}/cause-leak?size_mb={size_mb}"
        try:
            resp = requests.post(url, timeout=5.0)
            logger.info(f"Triggered memory leak of {size_mb}MB on {self.target_url}. Status: {resp.status_code}")
            return {"status": "SUCCESS", "response": resp.json()}
        except Exception as e:
            logger.error(f"Failed to trigger memory leak on {self.target_url}: {e}")
            return {"status": "FAILED", "error": str(e)}

    def trigger_cpu_spike(self) -> dict[str, Any]:
        """Triggers CPU thread lockup to induce high CPU throttling metrics."""
        url = f"{self.target_url}/cause-cpu-spike"
        try:
            resp = requests.post(url, timeout=5.0)
            logger.info(f"Triggered CPU spike on {self.target_url}. Status: {resp.status_code}")
            return {"status": "SUCCESS", "response": resp.json()}
        except Exception as e:
            logger.error(f"Failed to trigger CPU spike on {self.target_url}: {e}")
            return {"status": "FAILED", "error": str(e)}

    def trigger_crash(self) -> dict[str, Any]:
        """Forces process crash to trigger container CrashLoopBackOff."""
        url = f"{self.target_url}/cause-crash"
        try:
            resp = requests.post(url, timeout=2.0)
            return {"status": "SUCCESS", "response": resp.json()}
        except requests.exceptions.RequestException:
            # Container process crashes immediately, connection reset/close is expected
            logger.info(f"Triggered container crash on {self.target_url}. Target process terminated.")
            return {"status": "SUCCESS", "message": "Target container process terminated."}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    injector = ChaosInjector()
    print("Chaos Injector client ready for testing against target app.")