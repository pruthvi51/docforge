from docforge.eval.run_benchmark import run_benchmark
from docforge.manifest.cost_tracker import InferenceCostTracker, verify_manifest


def test_cost_calculation():
    tracker = InferenceCostTracker()
    m = tracker.generate_manifest("doc-123", pages=5, prompt_tokens=2000, completion_tokens=500)
    assert m["document_id"] == "doc-123"
    assert m["estimated_cost_usd"] > 0
    assert m["cost_per_page_usd"] < 0.01


def test_manifest_tamper_detection():
    tracker = InferenceCostTracker()
    m = tracker.generate_manifest("doc-1", pages=1, prompt_tokens=100, completion_tokens=50)
    assert verify_manifest(m)
    m["estimated_cost_usd"] = 0.0
    assert not verify_manifest(m)


def test_benchmark_metrics_are_measured_and_sane():
    res = run_benchmark()
    assert 0.0 < res["f1_score_pct"] <= 100.0
    assert res["entity_types_evaluated"] == 15
    assert res["human_review_reduction_pct"] > 0.0
