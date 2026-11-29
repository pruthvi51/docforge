"""
Cryptographic SHA-256 Execution Manifest & Enterprise Token Cost Tracker.

Computes tamper-evident SHA-256 provenance digests across clinical inputs, compiled DAG
specifications, and serialized FHIR/OMOP outputs, and models LLM vs. deterministic-first
cascade inference economics at 500,000+ monthly clinical pages.
"""
import hashlib
import hmac
import json
from typing import Any, Dict, Mapping, Optional


def _canonical_bytes(value: Any) -> bytes:
    """Deterministically serialize arbitrary Python / Pydantic structures to UTF-8 bytes."""
    if value is None:
        return b""
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def sha256_hex(value: Any) -> str:
    """Compute hex-encoded SHA-256 digest of canonicalized input."""
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def compute_manifest_digest(manifest_without_seal: Mapping[str, Any]) -> str:
    """Compute canonical SHA-256 seal over all manifest fields except manifest_sha256."""
    body = {k: v for k, v in manifest_without_seal.items() if k != "manifest_sha256"}
    return sha256_hex(body)


def verify_manifest(manifest: Mapping[str, Any]) -> bool:
    """
    Verify cryptographic integrity of an execution manifest.
    Returns False if manifest_sha256 is missing or any field has been modified.
    """
    recorded = manifest.get("manifest_sha256")
    if not isinstance(recorded, str) or len(recorded) != 64:
        return False
    expected = compute_manifest_digest(manifest)
    return hmac.compare_digest(recorded, expected)


class InferenceCostTracker:
    """
    Tracks LLM token utilization, seals SHA-256 execution manifests, and models
    enterprise cost-accuracy trade-offs across 500K+ monthly clinical pages.
    """

    # Enterprise LLM pricing per 1,000 tokens (USD)
    PROMPT_COST_PER_K = 0.0015
    COMPLETION_COST_PER_K = 0.0020

    # Standard full EHR page token profile under an All-LLM extraction baseline
    FULL_PAGE_BASELINE_PROMPT_TOKENS = 2800
    FULL_PAGE_BASELINE_COMPLETION_TOKENS = 831

    def calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """Compute inference cost in USD from prompt and completion token counts."""
        cost = (
            (prompt_tokens / 1000.0) * self.PROMPT_COST_PER_K
            + (completion_tokens / 1000.0) * self.COMPLETION_COST_PER_K
        )
        return round(cost, 6)

    def generate_manifest(
        self,
        doc_id: str,
        pages: int,
        prompt_tokens: int,
        completion_tokens: int,
        raw_input: Any = None,
        pipeline_spec: Any = None,
        output_payload: Any = None,
        baseline_prompt_tokens: Optional[int] = None,
        baseline_completion_tokens: Optional[int] = None,
        tier_counts: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Generate a tamper-evident SHA-256 execution manifest with token & page cost accounting.
        Preserves backward compatibility with 4-argument calls while enriching provenance fields.
        """
        safe_pages = max(int(pages), 1)
        cost = self.calculate_cost(prompt_tokens, completion_tokens)
        cost_per_page = round(cost / safe_pages, 6)

        input_repr = doc_id if raw_input is None else raw_input
        pipe_repr = "docforge-deterministic-cascade-v1" if pipeline_spec is None else pipeline_spec
        out_repr = {"doc_id": doc_id, "tokens": prompt_tokens + completion_tokens} if output_payload is None else output_payload

        manifest: Dict[str, Any] = {
            "schema_version": "1.0",
            "document_id": doc_id,
            "page_count": pages,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "estimated_cost_usd": cost,
            "cost_per_page_usd": cost_per_page,
            "input_sha256": sha256_hex(input_repr),
            "pipeline_sha256": sha256_hex(pipe_repr),
            "output_sha256": sha256_hex(out_repr),
        }

        if baseline_prompt_tokens is not None and baseline_completion_tokens is not None:
            baseline_cost = self.calculate_cost(baseline_prompt_tokens, baseline_completion_tokens)
            savings_pct = (
                round(((baseline_cost - cost) / baseline_cost) * 100.0, 1)
                if baseline_cost > 0
                else 0.0
            )
            manifest["baseline_total_tokens"] = baseline_prompt_tokens + baseline_completion_tokens
            manifest["baseline_cost_usd"] = baseline_cost
            manifest["cost_reduction_pct"] = savings_pct

        if tier_counts is not None:
            manifest["tier_counts"] = dict(tier_counts)

        manifest["manifest_sha256"] = compute_manifest_digest(manifest)
        return manifest

    def verify_manifest(self, manifest: Mapping[str, Any]) -> bool:
        """Verify cryptographic SHA-256 seal on an execution manifest."""
        return verify_manifest(manifest)

    def model_monthly_scale(
        self,
        monthly_pages: int = 500_000,
        prompt_escalation_ratio: float = 0.60,
        completion_escalation_ratio: float = 0.53,
    ) -> Dict[str, Any]:
        """
        Model monthly production inference economics at 500K+ clinical pages comparing:
          1. All-LLM Baseline (every page + full 15-entity FHIR schema sent to LLM)
          2. Deterministic-First Cascade (Regex + RapidFuzz locally; only unresolved clauses escalated)
        """
        base_prompt_per_page = self.FULL_PAGE_BASELINE_PROMPT_TOKENS
        base_comp_per_page = self.FULL_PAGE_BASELINE_COMPLETION_TOKENS
        base_cost_per_page = self.calculate_cost(base_prompt_per_page, base_comp_per_page)

        casc_prompt_per_page = int(round(base_prompt_per_page * prompt_escalation_ratio))
        casc_comp_per_page = int(round(base_comp_per_page * completion_escalation_ratio))
        casc_cost_per_page = self.calculate_cost(casc_prompt_per_page, casc_comp_per_page)

        baseline_monthly_usd = round(base_cost_per_page * monthly_pages, 2)
        cascade_monthly_usd = round(casc_cost_per_page * monthly_pages, 2)
        monthly_savings_usd = round(baseline_monthly_usd - cascade_monthly_usd, 2)
        cost_reduction_pct = (
            round(((base_cost_per_page - casc_cost_per_page) / base_cost_per_page) * 100.0, 1)
            if base_cost_per_page > 0
            else 0.0
        )
        token_reduction_pct = round(
            (
                1.0
                - (casc_prompt_per_page + casc_comp_per_page)
                / (base_prompt_per_page + base_comp_per_page)
            )
            * 100.0,
            1,
        )

        return {
            "monthly_pages": monthly_pages,
            "baseline_prompt_tokens_per_page": base_prompt_per_page,
            "baseline_completion_tokens_per_page": base_comp_per_page,
            "baseline_cost_per_page_usd": round(base_cost_per_page, 4),
            "baseline_monthly_cost_usd": baseline_monthly_usd,
            "cascade_prompt_tokens_per_page": casc_prompt_per_page,
            "cascade_completion_tokens_per_page": casc_comp_per_page,
            "cascade_cost_per_page_usd": round(casc_cost_per_page, 4),
            "cascade_monthly_cost_usd": cascade_monthly_usd,
            "monthly_savings_usd": monthly_savings_usd,
            "cost_reduction_pct": cost_reduction_pct,
            "token_reduction_pct": token_reduction_pct,
        }
