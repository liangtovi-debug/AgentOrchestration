"""Webhook endpoint registry and safe public payload shaping."""

import copy
from typing import Any, Dict, Optional, Tuple


class WebhookRegistry:
    """Tracks endpoints and idempotent deliveries by workspace."""

    _PUBLIC_EVENT_FIELDS = {
        "event",
        "run_id",
        "task_id",
        "agent_id",
        "status",
        "timestamp",
        "workspace_id",
        "message",
        "error",
    }
    _REDACTED = "[redacted]"

    def __init__(self) -> None:
        self._endpoints: Dict[str, Dict[str, Any]] = {}
        self._deliveries: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    def register_endpoint(
        self,
        workspace_id: str,
        endpoint_id: str,
        url: str,
        *,
        token: Optional[str] = None,
    ) -> None:
        self._endpoints[endpoint_id] = {
            "workspace_id": workspace_id,
            "url": url,
            "active": True,
            "version": 1,
            "token": token,
        }

    def disable_endpoint(self, endpoint_id: str) -> None:
        endpoint = self._endpoints.get(endpoint_id)
        if endpoint:
            endpoint["active"] = False

    def rotate_endpoint(self, endpoint_id: str, new_url: str) -> None:
        endpoint = self._endpoints.get(endpoint_id)
        if endpoint:
            endpoint["url"] = new_url
            endpoint["version"] += 1

    def deliver(
        self,
        *,
        workspace_id: str,
        endpoint_id: str,
        event_id: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        endpoint = self._endpoints.get(endpoint_id)
        if not endpoint:
            return {"accepted": False, "reason": "endpoint_missing"}
        if endpoint["workspace_id"] != workspace_id:
            return {"accepted": False, "reason": "workspace_mismatch"}
        if not endpoint["active"]:
            return {"accepted": False, "reason": "endpoint_disabled"}

        key = (endpoint_id, str(endpoint["version"]), event_id)
        if key in self._deliveries:
            return copy.deepcopy(self._deliveries[key])

        shaped_payload = self.shape_public_payload(payload)
        record = {
            "accepted": True,
            "endpoint_id": endpoint_id,
            "endpoint_version": endpoint["version"],
            "event_id": event_id,
            "url": endpoint["url"],
            "payload": shaped_payload,
            "callback": {"status": "queued", "payload": shaped_payload},
        }
        self._deliveries[key] = copy.deepcopy(record)
        return record

    @classmethod
    def shape_public_payload(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Return an allowlisted copy that strips internal-only fields."""
        shaped: Dict[str, Any] = {}
        for key, value in payload.items():
            if key in cls._PUBLIC_EVENT_FIELDS:
                shaped[key] = value

        metadata = payload.get("metadata")
        if isinstance(metadata, dict):
            shaped["metadata"] = cls._sanitize_metadata(metadata)
        return shaped

    @classmethod
    def _sanitize_metadata(cls, metadata: Dict[str, Any]) -> Dict[str, Any]:
        clean: Dict[str, Any] = {}
        for key, value in metadata.items():
            lowered = key.lower()
            if lowered.startswith("_") or lowered.startswith("internal"):
                continue
            if "secret" in lowered or "token" in lowered or "key" in lowered:
                clean[key] = cls._REDACTED
            else:
                clean[key] = value
        return clean
