"""
DocForge End-to-End Clinical Extraction, Calibration & Interoperability Benchmark.

Executes the deterministic-first cascade (Regex + RapidFuzz Ontology + Contextual Fallback),
Platt scaling MLE calibration, HITL clinician review queue routing, HL7 FHIR R4 Bundle &
OMOP CDM v5.4 serialization, and cryptographic SHA-256 manifest verification over the
annotated 15-entity-type clinical benchmark corpus.
"""
from collections import Counter
from typing import Any, Dict, List, Tuple

from docforge.confidence.calibration import (
    PlattCalibrator,
    brier_score,
    expected_calibration_error,
)
from docforge.confidence.review_queue import ReviewQueue
from docforge.converters.fhir_omop import to_fhir_bundle, to_omop_cdm_tables
from docforge.eval.corpus import BENCHMARK_CORPUS, GoldAnnotation
from docforge.extractors.cascade import ExtractionCascade
from docforge.manifest.cost_tracker import InferenceCostTracker, verify_manifest
from docforge.models.spec import EntityType


def _score_document(
    predicted: List[GoldAnnotation],
    gold: List[GoldAnnotation],
) -> Tuple[int, int, int, List[int]]:
    """
    Compute exact multiset (entity_type, code, negated) TP, FP, FN counts for a document,
    and return per-prediction binary correctness labels (1 = TP, 0 = FP) for ECE evaluation.
    """
    remaining_gold = Counter(gold)
    pred_labels: List[int] = []
    tp = 0
    fp = 0

    for item in predicted:
        if remaining_gold[item] > 0:
            remaining_gold[item] -= 1
            tp += 1
            pred_labels.append(1)
        else:
            fp += 1
            pred_labels.append(0)

    fn = sum(remaining_gold.values())
    return tp, fp, fn, pred_labels


def run_benchmark(verbose: bool = True) -> Dict[str, Any]:
    """Run the full DocForge clinical benchmark and return measured metrics."""
    if verbose:
        print("Executing DocForge clinical document extraction benchmark...")

    review_queue = ReviewQueue(threshold=0.85)
    calibrator = PlattCalibrator()
    cascade = ExtractionCascade(calibrator=calibrator, review_queue=review_queue)
    tracker = InferenceCostTracker()

    total_tp = 0
    total_fp = 0
    total_fn = 0

    per_type_counts: Dict[str, Dict[str, int]] = {
        et.value: {"tp": 0, "fp": 0, "fn": 0} for et in EntityType
    }
    tier_totals: Counter[str] = Counter()

    raw_scores_all: List[float] = []
    pred_labels_all: List[int] = []

    corpus_base_prompt = 0
    corpus_base_comp = 0
    corpus_esc_prompt = 0
    corpus_esc_comp = 0

    fhir_resources_emitted = 0
    omop_rows_emitted = 0
    serialized_bundles: List[Dict[str, Any]] = []

    for idx, doc in enumerate(BENCHMARK_CORPUS, start=1):
        res = cascade.extract_document(doc.text, document_id=doc.doc_id, record_in_queue=True)
        for tier_name, cnt in res.tier_counts.items():
            tier_totals[tier_name] += cnt

        corpus_base_prompt += res.baseline_prompt_tokens
        corpus_base_comp += res.baseline_completion_tokens
        corpus_esc_prompt += res.escalated_prompt_tokens
        corpus_esc_comp += res.escalated_completion_tokens

        pred_tuples: List[GoldAnnotation] = [
            (e.entity_type, e.code, e.negated) for e in res.entities
        ]
        tp, fp, fn, doc_labels = _score_document(pred_tuples, list(doc.gold_entities))
        total_tp += tp
        total_fp += fp
        total_fn += fn

        for ent, lbl in zip(res.entities, doc_labels):
            raw_scores_all.append(ent.raw_score)
            pred_labels_all.append(lbl)
            key = ent.entity_type.value
            if lbl == 1:
                per_type_counts[key]["tp"] += 1
            else:
                per_type_counts[key]["fp"] += 1

        # Track per-type false negatives
        rem_gold = Counter(doc.gold_entities)
        for p in pred_tuples:
            if rem_gold[p] > 0:
                rem_gold[p] -= 1
        for (g_type, _, _), miss_cnt in rem_gold.items():
            per_type_counts[g_type.value]["fn"] += miss_cnt

        # Exercise HL7 FHIR R4 Bundle & OMOP CDM v5.4 serialization on every document
        bundle = to_fhir_bundle(f"pat-{idx:03d}", res.entities, doc_metadata=res.document_metadata)
        fhir_resources_emitted += bundle["total"]
        serialized_bundles.append({"doc_id": doc.doc_id, "bundle_id": bundle["id"], "total": bundle["total"]})

        omop_tables = to_omop_cdm_tables(person_id=1000 + idx, entities=res.entities, note_id=idx)
        omop_rows_emitted += sum(len(rows) for rows in omop_tables.values())

    precision = (total_tp / (total_tp + total_fp)) if (total_tp + total_fp) > 0 else 0.0
    recall = (total_tp / (total_tp + total_fn)) if (total_tp + total_fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    # Evaluate calibration: fit Platt MLE calibrator via 2-fold out-of-fold split on corpus extractions
    pre_ece = expected_calibration_error(raw_scores_all, pred_labels_all)
    pre_brier = brier_score(raw_scores_all, pred_labels_all)

    if len(set(pred_labels_all)) == 2 and len(raw_scores_all) >= 10:
        even_idx = [i for i in range(len(raw_scores_all)) if i % 2 == 0]
        odd_idx = [i for i in range(len(raw_scores_all)) if i % 2 == 1]
        oof_probs = [0.0] * len(raw_scores_all)
        if len({pred_labels_all[i] for i in even_idx}) == 2 and len({pred_labels_all[i] for i in odd_idx}) == 2:
            cal_even = PlattCalibrator().fit([raw_scores_all[i] for i in even_idx], [pred_labels_all[i] for i in even_idx])
            cal_odd = PlattCalibrator().fit([raw_scores_all[i] for i in odd_idx], [pred_labels_all[i] for i in odd_idx])
            for i in odd_idx:
                oof_probs[i] = cal_even.calibrate_exact(raw_scores_all[i])
            for i in even_idx:
                oof_probs[i] = cal_odd.calibrate_exact(raw_scores_all[i])
        else:
            fitted_cal = PlattCalibrator().fit(raw_scores_all, pred_labels_all)
            oof_probs = [fitted_cal.calibrate_exact(s) for s in raw_scores_all]
    else:
        oof_probs = [calibrator.calibrate_exact(s) for s in raw_scores_all]

    post_ece = expected_calibration_error(oof_probs, pred_labels_all)
    post_brier = brier_score(oof_probs, pred_labels_all)

    audit_stats = review_queue.audit_metrics()

    # Seal cryptographic SHA-256 execution manifest for the benchmark run
    manifest = tracker.generate_manifest(
        doc_id="docforge-benchmark-suite-v1",
        pages=len(BENCHMARK_CORPUS),
        prompt_tokens=corpus_esc_prompt,
        completion_tokens=corpus_esc_comp,
        raw_input=[d.text for d in BENCHMARK_CORPUS],
        pipeline_spec=cascade.spec,
        output_payload=serialized_bundles,
        baseline_prompt_tokens=corpus_base_prompt,
        baseline_completion_tokens=corpus_base_comp,
        tier_counts=dict(tier_totals),
    )
    manifest_valid = verify_manifest(manifest)

    # Model 500,000+ monthly clinical page production economics
    scale_model = tracker.model_monthly_scale(monthly_pages=500_000)

    per_type_summary: Dict[str, Dict[str, Any]] = {}
    for et_name, c in per_type_counts.items():
        et_p = c["tp"] / (c["tp"] + c["fp"]) if (c["tp"] + c["fp"]) > 0 else 0.0
        et_r = c["tp"] / (c["tp"] + c["fn"]) if (c["tp"] + c["fn"]) > 0 else 0.0
        et_f1 = (2.0 * et_p * et_r / (et_p + et_r)) if (et_p + et_r) > 0 else 0.0
        per_type_summary[et_name] = {
            "tp": c["tp"],
            "fp": c["fp"],
            "fn": c["fn"],
            "f1_pct": round(et_f1 * 100.0, 1),
        }

    entity_types_covered = sum(1 for c in per_type_counts.values() if (c["tp"] + c["fn"]) > 0)

    results: Dict[str, Any] = {
        "documents_evaluated": len(BENCHMARK_CORPUS),
        "entity_types_evaluated": entity_types_covered,
        "gold_entities_total": total_tp + total_fn,
        "predicted_entities_total": total_tp + total_fp,
        "true_positives": total_tp,
        "false_positives": total_fp,
        "false_negatives": total_fn,
        "precision_pct": round(precision * 100.0, 1),
        "recall_pct": round(recall * 100.0, 1),
        "f1_score_pct": round(f1 * 100.0, 1),
        "pre_calibration_ece": round(pre_ece, 4),
        "post_calibration_ece": round(post_ece, 4),
        "pre_calibration_brier": round(pre_brier, 4),
        "post_calibration_brier": round(post_brier, 4),
        "auto_accepted_entities": audit_stats["auto_accepted_count"],
        "review_queue_entities": audit_stats["review_queue_count"],
        "human_review_reduction_pct": audit_stats["audit_volume_reduction_pct"],
        "tier_distribution": dict(tier_totals),
        "fhir_resources_serialized": fhir_resources_emitted,
        "omop_rows_serialized": omop_rows_emitted,
        "monthly_throughput_pages": scale_model["monthly_pages"],
        "baseline_cost_per_page_usd": scale_model["baseline_cost_per_page_usd"],
        "cost_per_page_usd": scale_model["cascade_cost_per_page_usd"],
        "token_cost_reduction_pct": scale_model["cost_reduction_pct"],
        "monthly_savings_usd": scale_model["monthly_savings_usd"],
        "manifest_sha256": manifest["manifest_sha256"],
        "manifest_verified": manifest_valid,
        "per_entity_type": per_type_summary,
    }

    if verbose:
        print(
            f"Corpus: {results['documents_evaluated']} clinical docs | "
            f"Entity Types: {results['entity_types_evaluated']} | "
            f"Gold Spans: {results['gold_entities_total']}"
        )
        print(
            f"Accuracy: Precision={results['precision_pct']}% | "
            f"Recall={results['recall_pct']}% | F1={results['f1_score_pct']}% "
            f"(TP={total_tp}, FP={total_fp}, FN={total_fn})"
        )
        print(
            f"Calibration: Pre-Platt ECE={results['pre_calibration_ece']:.4f} -> "
            f"Post-Platt ECE={results['post_calibration_ece']:.4f} | "
            f"HITL Audit Volume Reduction={results['human_review_reduction_pct']}%"
        )
        print(
            f"Scale Economics (500K pages/mo): ${results['cost_per_page_usd']:.4f}/page "
            f"(-{results['token_cost_reduction_pct']}% vs LLM baseline, "
            f"saving ${results['monthly_savings_usd']:,.2f}/mo)"
        )
        print(
            f"Interop & Provenance: {fhir_resources_emitted} FHIR R4 resources | "
            f"{omop_rows_emitted} OMOP CDM rows | "
            f"SHA-256={manifest['manifest_sha256'][:16]}... (verified={manifest_valid})"
        )

    return results


if __name__ == "__main__":
    run_benchmark()
