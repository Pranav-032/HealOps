import logging

import docker

logger = logging.getLogger("healops.telemetry.log_parser")


class LogParser:
    """Utility class to extract and sanitize container stdout/stderr log traces."""

    def __init__(self, socket_path: str | None = None):
        try:
            if socket_path:
                self.client = docker.DockerClient(base_url=socket_path)
            else:
                self.client = docker.from_env()
        except Exception as e:
            logger.warning(f"Could not initialize Docker client: {e}")
            self.client = None

    def fetch_container_logs(self, container_id: str, tail: int = 100) -> str:
        """
        Fetches live stdout/stderr log streams from the target container
        and isolates error traces.
        """
        if not self.client:
            return f"[LogParser] Docker client unavailable. Cannot fetch logs for {container_id}."

        try:
            container = self.client.containers.get(container_id)
            raw_logs = container.logs(tail=tail, stdout=True, stderr=True)
            logs_str = raw_logs.decode("utf-8", errors="replace")

            # Isolate key error lines or return the tail if no specific keyword matches
            keywords = ["ERROR", "CRITICAL", "EXCEPTION", "TRACEBACK", "OOMKILLED", "FATAL"]
            filtered_lines = [
                line for line in logs_str.splitlines()
                if any(kw in line.upper() for kw in keywords)
            ]

            if filtered_lines:
                return "\n".join(filtered_lines)
            return "\n".join(logs_str.splitlines()[-20:])  # Return last 20 lines as fallback

        except docker.errors.NotFound:
            err_msg = f"[LogParser Error] Container '{container_id}' not found."
            logger.error(err_msg)
            return err_msg
        except Exception as e:
            err_msg = f"[LogParser Error] Failed to fetch logs for '{container_id}': {e!s}"
            logger.error(err_msg)
            return err_msg