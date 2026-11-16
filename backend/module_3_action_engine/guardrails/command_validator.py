import logging
import re
from typing import Any

logger = logging.getLogger("healops.action_engine.validator")


class CommandValidator:
    """Deterministic security and whitelist validator for container remediation operations."""

    ALLOWED_ACTIONS = {
        "RESTART_CONTAINER",
        "SCALE_RESOURCES",
        "UPDATE_CONTAINER_LIMITS",
        "ROLLBACK_IMAGE",
        "NO_ACTION"
    }

    PROHIBITED_PATTERNS = [
        r"rm\s+-rf",
        r"--privileged",
        r"docker\s+volume\s+rm",
        r"docker\s+system\s+prune",
        r":/host",
        r"/dev/sd[a-z]",
        r"chmod\s+777",
        r"mkfs",
        r">\s*/dev/null"
    ]

    def validate_action(
        self, action_type: str, remediation_params: dict[str, Any]
    ) -> tuple[bool, str]:
        """
        Validates the proposed action against allowed types and parameter patterns.
        Returns (is_valid, reason_string).
        """
        # 1. Action Type Whitelist Check
        if action_type not in self.ALLOWED_ACTIONS:
            msg = f"Action type '{action_type}' blocked: Not in allowed whitelist."
            logger.warning(msg)
            return False, msg

        # 2. Container ID Presence Check
        container_id = remediation_params.get("container_id")
        if action_type != "NO_ACTION" and not container_id:
            msg = "Action blocked: Missing required parameter 'container_id'."
            logger.warning(msg)
            return False, msg

        # 3. String & Command Payload Inspection
        params_str = str(remediation_params)
        for pattern in self.PROHIBITED_PATTERNS:
            if re.search(pattern, params_str, re.IGNORECASE):
                msg = f"Action blocked by guardrail: Parameter contains prohibited pattern '{pattern}'."
                logger.warning(msg)
                return False, msg

        # 4. Resource Limit Bounds Validation
        if action_type in ("SCALE_RESOURCES", "UPDATE_CONTAINER_LIMITS"):
            mem_limit = remediation_params.get("memory_limit")
            if mem_limit:
                # Sanity check: memory must be bounded between 64M and 16G
                if not self._is_valid_memory_spec(str(mem_limit)):
                    msg = f"Action blocked: Invalid memory limit spec '{mem_limit}'."
                    logger.warning(msg)
                    return False, msg

        return True, "Action approved by guardrail validation layer."

    def _is_valid_memory_spec(self, mem_str: str) -> bool:
        """Helper to ensure memory limit parameter format is valid (e.g., '512m', '2g')."""
        match = re.match(r"^(\d+)([mMgG])$", mem_str.strip())
        if not match:
            return False
        val, unit = int(match.group(1)), match.group(2).lower()
        if unit == "m" and (val < 64 or val > 16384):
            return False
        if unit == "g" and (val < 1 or val > 16):
            return False
        return True


if __name__ == "__main__":
    validator = CommandValidator()
    valid, reason = validator.validate_action("RESTART_CONTAINER", {"container_id": "test-app"})
    print(f"Validation Result: {valid} - {reason}")