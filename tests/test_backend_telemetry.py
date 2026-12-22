import pytest

from smart_spatial_system.adaptive.telemetry import SafeTelemetry


def test_safe_trace_connects_claim_to_attempt_without_sensitive_payload():
    events = []
    telemetry = SafeTelemetry(events.append, max_series=2)
    telemetry.record_transition({"run_id": "r1", "attempt_id": "a1", "stage": "execute", "status": "failed"})
    assert events == [{"run_id": "r1", "attempt_id": "a1", "stage": "execute", "status": "failed"}]
    with pytest.raises(ValueError, match="allowlisted"):
        telemetry.record_transition({"run_id": "r1", "prompt": "secret"})
    telemetry.record_assessment({"queue_wait_seconds": 1.2, "outcome_count": 1})
    with pytest.raises(ValueError, match="cardinality"):
        telemetry.record_assessment({"tenant_id": 1})
