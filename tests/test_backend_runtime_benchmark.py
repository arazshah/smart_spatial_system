from scripts.benchmark_backend_runtime import benchmark_adaptive_api


def test_adaptive_api_end_to_end_keeps_two_contexts_isolated():
    report = benchmark_adaptive_api(2)

    assert report["contexts"] == 2
    assert report["completed_contexts"] == 2
    assert report["context_isolation_checks"] == 2
    assert report["error_count"] == 0
    assert report["p50_latency_ms"] is not None
    assert report["p95_latency_ms"] is not None
    assert report["p99_latency_ms"] is not None
