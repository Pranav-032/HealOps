import logging
from typing import Any

import docker
from docker.errors import APIError, NotFound

logger = logging.getLogger("healops.action_engine.docker_client")


class DockerSDKClient:
    """Wrapper around official Docker SDK for executing container remediation commands."""

    def __init__(self, base_url: str | None = None):
        try:
            if base_url:
                self.client = docker.DockerClient(base_url=base_url)
            else:
                self.client = docker.from_env()
            logger.info("Docker SDK client successfully connected to daemon.")
        except Exception as e:
            logger.warning(f"Failed to connect to local Docker daemon: {e}. Operating in mock/fallback mode.")
            self.client = None

    def restart_container(self, container_id: str, timeout: int = 10) -> dict[str, Any]:
        """Restarts a running or stopped container by ID or name."""
        if not self.client:
            logger.info(f"[MOCK] Restarting container '{container_id}' (Daemon offline)")
            return {"status": "SUCCESS", "message": f"Mock restart triggered for {container_id}"}

        try:
            container = self.client.containers.get(container_id)
            container.restart(timeout=timeout)
            logger.info(f"Container '{container_id}' successfully restarted.")
            return {"status": "SUCCESS", "message": f"Container {container_id} restarted successfully."}
        except NotFound:
            err_msg = f"Container '{container_id}' not found."
            logger.error(err_msg)
            return {"status": "FAILED", "message": err_msg}
        except APIError as e:
            err_msg = f"Docker API error restarting container '{container_id}': {e}"
            logger.error(err_msg)
            return {"status": "FAILED", "message": err_msg}

    def update_container_resources(
        self, container_id: str, mem_limit: str | None = None, cpu_shares: int | None = None
    ) -> dict[str, Any]:
        """Updates resource allocation bounds (Memory/CPU) for a container."""
        if not self.client:
            logger.info(f"[MOCK] Updated resources for '{container_id}': Mem={mem_limit}, CPU={cpu_shares}")
            return {"status": "SUCCESS", "message": f"Mock resources updated for {container_id}"}

        try:
            container = self.client.containers.get(container_id)
            update_kwargs = {}
            if mem_limit:
                update_kwargs["mem_limit"] = mem_limit
            if cpu_shares:
                update_kwargs["cpu_shares"] = cpu_shares

            container.update(**update_kwargs)
            logger.info(f"Updated resources for container '{container_id}': {update_kwargs}")
            return {"status": "SUCCESS", "message": f"Resources updated for {container_id}"}
        except NotFound:
            return {"status": "FAILED", "message": f"Container '{container_id}' not found."}
        except APIError as e:
            return {"status": "FAILED", "message": f"Docker API error updating resources: {e}"}

    def rollback_image(self, container_id: str, target_image_tag: str) -> dict[str, Any]:
        """Re-creates or updates container to use a previous known stable image tag."""
        if not self.client:
            logger.info(f"[MOCK] Rolled back container '{container_id}' to image '{target_image_tag}'")
            return {"status": "SUCCESS", "message": f"Mock rollback complete for {container_id}"}

        try:
            container = self.client.containers.get(container_id)
            # Re-deploying with previous image tag
            container.stop(timeout=5)
            container.remove()
            self.client.containers.run(
                target_image_tag,
                name=container_id,
                detach=True
            )
            logger.info(f"Container '{container_id}' rolled back to image tag '{target_image_tag}'.")
            return {"status": "SUCCESS", "message": f"Container rolled back to {target_image_tag}"}
        except Exception as e:
            logger.error(f"Failed image rollback for container '{container_id}': {e}")
            return {"status": "FAILED", "message": str(e)}

    def get_container_status(self, container_id: str) -> dict[str, Any]:
        """Inspects current state and health metrics of target container."""
        if not self.client:
            return {"status": "running", "container_id": container_id, "mock": True}

        try:
            container = self.client.containers.get(container_id)
            return {
                "container_id": container.id,
                "name": container.name,
                "status": container.status,
                "image": str(container.image.tags)
            }
        except NotFound:
            return {"status": "not_found", "container_id": container_id}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    client = DockerSDKClient()
    result = client.restart_container("test-container")
    print(f"Docker SDK Execution Result: {result}")