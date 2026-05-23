import resource
from unittest.mock import patch

import pytest

from src.agent.sandbox import AgentSandbox, ResourceLimitError, ResourceLimits


def test_apply_limits_sets_cpu_and_memory_rlimits(tmp_path):
    sandbox = AgentSandbox(base_path=str(tmp_path))
    limits = ResourceLimits(cpu_time=12, memory_mb=64, disk_mb=0)

    with patch("resource.setrlimit") as setrlimit:
        sandbox.apply_limits("agent-1", limits)

    mem_bytes = 64 * 1024 * 1024
    assert setrlimit.call_count == 2
    setrlimit.assert_any_call(resource.RLIMIT_CPU, (12, 12))
    setrlimit.assert_any_call(resource.RLIMIT_AS, (mem_bytes, mem_bytes))


def test_apply_limits_rejects_nonzero_disk_mb(tmp_path):
    sandbox = AgentSandbox(base_path=str(tmp_path))

    with pytest.raises(ResourceLimitError, match="disk_mb is not supported"):
        sandbox.apply_limits("agent-1", ResourceLimits(disk_mb=1))


def test_apply_limits_rejects_negative_disk_mb(tmp_path):
    sandbox = AgentSandbox(base_path=str(tmp_path))

    with pytest.raises(ResourceLimitError, match="non-negative"):
        sandbox.apply_limits("agent-1", ResourceLimits(disk_mb=-1))
