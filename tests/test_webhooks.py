from src.orchestrator.webhooks import WebhookRegistry


def _payload_with_internal_fields() -> dict:
    return {
        "event": "run.completed",
        "workspace_id": "ws-1",
        "run_id": "run-001",
        "task_id": "task-001",
        "status": "completed",
        "message": "ok",
        "internal_run_token": "sensitive",
        "_trace_blob": "sensitive",
        "metadata": {
            "customer_tier": "pro",
            "api_key": "abcd",
            "internal_job_id": "hidden",
            "_debug": True,
        },
    }


def test_delivery_redacts_internal_fields():
    registry = WebhookRegistry()
    registry.register_endpoint("ws-1", "ep-1", "https://example.test/hook")
    result = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=_payload_with_internal_fields(),
    )

    assert result["accepted"] is True
    delivered = result["payload"]
    assert "internal_run_token" not in delivered
    assert "_trace_blob" not in delivered
    assert delivered["metadata"]["customer_tier"] == "pro"
    assert delivered["metadata"]["api_key"] == "[redacted]"
    assert "internal_job_id" not in delivered["metadata"]
    assert "_debug" not in delivered["metadata"]


def test_delivery_is_idempotent_for_retries():
    registry = WebhookRegistry()
    registry.register_endpoint("ws-1", "ep-1", "https://example.test/hook")
    payload = _payload_with_internal_fields()

    first = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=payload,
    )
    second = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=payload,
    )

    assert second == first


def test_disabled_endpoint_rejected():
    registry = WebhookRegistry()
    registry.register_endpoint("ws-1", "ep-1", "https://example.test/hook")
    registry.disable_endpoint("ep-1")
    result = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=_payload_with_internal_fields(),
    )
    assert result == {"accepted": False, "reason": "endpoint_disabled"}


def test_rotated_endpoint_uses_new_version_and_url():
    registry = WebhookRegistry()
    registry.register_endpoint("ws-1", "ep-1", "https://example.test/hook-v1")

    first = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=_payload_with_internal_fields(),
    )
    registry.rotate_endpoint("ep-1", "https://example.test/hook-v2")
    second = registry.deliver(
        workspace_id="ws-1",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=_payload_with_internal_fields(),
    )

    assert first["endpoint_version"] == 1
    assert second["endpoint_version"] == 2
    assert second["url"] == "https://example.test/hook-v2"
    assert first != second


def test_workspace_isolation_rejects_cross_workspace_delivery():
    registry = WebhookRegistry()
    registry.register_endpoint("ws-1", "ep-1", "https://example.test/hook")

    result = registry.deliver(
        workspace_id="ws-2",
        endpoint_id="ep-1",
        event_id="evt-1",
        payload=_payload_with_internal_fields(),
    )

    assert result == {"accepted": False, "reason": "workspace_mismatch"}
