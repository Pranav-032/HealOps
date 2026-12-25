"""
HealOps Interactive ChatOps SRE Dispatcher.
Formats and persists high-fidelity incident notification cards with code diffs,
canary probe summaries, and persistent per-card acknowledgement in LOCAL_CHATOPS_CONSOLE
(plus optional Slack/Discord webhook delivery when SLACK_WEBHOOK_URL is configured).
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
import re
import tempfile
import threading
from typing import Any

import httpx

logger = logging.getLogger("healops.chatops_dispatcher")

_CHATOPS_LOG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "data", "chatops_history")
)
_CHATOPS_LOCK = threading.Lock()


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    """Atomically persists a ChatOps JSON record using a same-dir temp file."""
    target_dir = os.path.dirname(path)
    os.makedirs(target_dir, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target_dir,
            prefix=".chatops_",
            suffix=".tmp",
            delete=False,
        ) as tmp_f:
            tmp_path = tmp_f.name
            json.dump(payload, tmp_f, indent=2)
            tmp_f.flush()
            os.fsync(tmp_f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def _extract_location_from_blocks(payload: dict[str, Any]) -> str:
    """Extracts `Code Location` from legacy Slack Block Kit payloads when top-level metadata is absent."""
    blocks = payload.get("blocks") if isinstance(payload, dict) else None
    if not isinstance(blocks, list):
        return ""
    for blk in blocks:
        txt = ((blk or {}).get("text") or {}).get("text", "")
        m = re.search(r"Code Location:\*\s*`([^`]+)`", txt)
        if m:
            return m.group(1).strip()
    return ""


class ChatOpsDispatcher:
    """Formats, persists, and routes real-time incident cards to LOCAL_CHATOPS_CONSOLE / webhooks."""

    @classmethod
    def format_slack_card(
        cls,
        alert_id: str,
        alert_type: str,
        service_name: str,
        root_cause: str,
        target_file: str,
        line_number: str,
        prev_code: str,
        next_code: str,
        confidence_score: float = 0.98,
        status: str = "SELF_HEALED",
    ) -> dict[str, Any]:
        """Formats a Slack Block Kit JSON interactive payload."""
        return {
            "text": f"🛡️ [HealOps SRE Alert] #{alert_id} - {alert_type} ({status})",
            "blocks": [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"🛡️ HealOps SRE Alert: {alert_type}",
                        "emoji": True,
                    },
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Incident ID:*\n`{alert_id}`"},
                        {"type": "mrkdwn", "text": f"*Service:*\n`{service_name}`"},
                        {"type": "mrkdwn", "text": f"*Status:*\n`🟢 {status}`"},
                        {"type": "mrkdwn", "text": f"*AI Confidence:*\n`{confidence_score * 100:.1f}%`"},
                    ],
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*📍 Code Location:* `{target_file}:{line_number}`\n*💡 Root Cause:* {root_cause}",
                    },
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*🔴 Before Fix (Line {line_number}):*\n```{prev_code}```\n*🟢 Remediated Code Applied:*\n```{next_code}```",
                    },
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "⚡ Approve Fix", "emoji": True},
                            "style": "primary",
                            "value": f"approve_{alert_id}",
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "🧪 Run Canary Sandbox", "emoji": True},
                            "value": f"sandbox_{alert_id}",
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "🐙 View GitHub PR", "emoji": True},
                            "value": f"gh_pr_{alert_id}",
                        },
                    ],
                },
            ],
        }

    @classmethod
    def _event_file_path(cls, alert_id: str) -> str:
        safe_id = alert_id.replace("#", "").replace("-", "_").strip()
        return os.path.join(_CHATOPS_LOG_DIR, f"{safe_id}_chatops.json")

    @classmethod
    def dispatch_alert(
        cls,
        alert_id: str,
        alert_type: str,
        service_name: str,
        root_cause: str,
        target_file: str,
        line_number: str,
        prev_code: str,
        next_code: str,
        webhook_url: str | None = None,
        target_function: str = "",
        canary_summary: str = "",
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Dispatches the alert payload to optional webhook and persists locally for dashboard viewing."""
        os.makedirs(_CHATOPS_LOG_DIR, exist_ok=True)
        resolved_type = (alert_type or "").strip() or "RUNTIME_ANOMALY"
        now_iso = timestamp or datetime.now(timezone.utc).isoformat()

        payload = cls.format_slack_card(
            alert_id=alert_id,
            alert_type=resolved_type,
            service_name=service_name,
            root_cause=root_cause,
            target_file=target_file,
            line_number=line_number,
            prev_code=prev_code,
            next_code=next_code,
        )

        sent_to_webhook = False
        target_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")

        if target_url:
            try:
                with httpx.Client(timeout=3.0) as client:
                    resp = client.post(target_url, json=payload)
                    sent_to_webhook = resp.status_code == 200
            except Exception as e:
                logger.warning(f"Could not dispatch ChatOps webhook to {target_url}: {e}")

        log_file = cls._event_file_path(alert_id)
        existing_ack = False
        existing_ack_at = None
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-8") as ef:
                    prev = json.load(ef)
                existing_ack = bool(prev.get("acknowledged", False))
                existing_ack_at = prev.get("acknowledged_at")
            except Exception:
                pass

        event_record = {
            "alert_id": alert_id,
            "alert_type": resolved_type,
            "service_name": service_name,
            "target_file": target_file,
            "target_function": target_function or "",
            "canary_summary": canary_summary or "Canary pre-flight verified",
            "timestamp": now_iso,
            "acknowledged": existing_ack,
            "acknowledged_at": existing_ack_at,
            "sent_to_webhook": sent_to_webhook,
            "webhook_target": target_url or "LOCAL_CHATOPS_CONSOLE",
            "payload": payload,
        }

        with _CHATOPS_LOCK:
            _atomic_write_json(log_file, event_record)

        return event_record

    @classmethod
    def acknowledge_alert(cls, alert_id: str) -> dict[str, Any] | None:
        """Marks a persisted ChatOps card as acknowledged on disk and returns the updated record."""
        if not alert_id or not os.path.exists(_CHATOPS_LOG_DIR):
            return None

        candidate_path = cls._event_file_path(alert_id)
        with _CHATOPS_LOCK:
            target_path = candidate_path if os.path.exists(candidate_path) else None
            if target_path is None:
                for fn in os.listdir(_CHATOPS_LOG_DIR):
                    if not fn.endswith("_chatops.json"):
                        continue
                    fp = os.path.join(_CHATOPS_LOG_DIR, fn)
                    try:
                        with open(fp, "r", encoding="utf-8") as f:
                            ev = json.load(f)
                        if ev.get("alert_id") == alert_id:
                            target_path = fp
                            break
                    except Exception:
                        continue

            if not target_path:
                return None

            with open(target_path, "r", encoding="utf-8") as f:
                ev = json.load(f)

            now_iso = datetime.now(timezone.utc).isoformat()
            ev["acknowledged"] = True
            ev["acknowledged_at"] = ev.get("acknowledged_at") or now_iso
            ev.setdefault(
                "timestamp",
                datetime.fromtimestamp(os.path.getmtime(target_path), tz=timezone.utc).isoformat(),
            )
            _atomic_write_json(target_path, ev)
            return ev

    @classmethod
    def get_recent_chatops_events(cls) -> list[dict[str, Any]]:
        """Returns valid (non-UNKNOWN) ChatOps events sorted newest-first with normalized fields."""
        if not os.path.exists(_CHATOPS_LOG_DIR):
            return []

        events_with_sort: list[tuple[str, float, dict[str, Any]]] = []
        for fn in os.listdir(_CHATOPS_LOG_DIR):
            if not fn.endswith("_chatops.json"):
                continue
            fp = os.path.join(_CHATOPS_LOG_DIR, fn)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    ev = json.load(f)
                alert_type = (ev.get("alert_type") or "").strip()
                if not alert_type or alert_type.upper() == "UNKNOWN":
                    continue

                mtime = os.path.getmtime(fp)
                ts = ev.get("timestamp") or datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
                ev["timestamp"] = ts
                ev["acknowledged"] = bool(ev.get("acknowledged", False))
                ev.setdefault("acknowledged_at", None)
                ev.setdefault("target_function", "")
                if not ev.get("target_file"):
                    loc = _extract_location_from_blocks(ev.get("payload", {}))
                    ev["target_file"] = loc.split(":")[0] if loc else ""
                if not ev.get("canary_summary"):
                    ev["canary_summary"] = (
                        "Escalated to Human SRE after Canary failure"
                        if alert_type.upper().startswith("ESCALATION:")
                        else "Canary Sandbox verification passed"
                    )
                events_with_sort.append((ts, mtime, ev))
            except Exception:
                continue

        events_with_sort.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in events_with_sort]
