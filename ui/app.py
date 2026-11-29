"""
DocForge Interactive Clinical Document Intelligence & HITL Review Workbench (Streamlit).
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from docforge.confidence.review_queue import ReviewQueue
from docforge.converters.fhir_omop import to_fhir_bundle, to_omop_cdm_tables
from docforge.eval.corpus import BENCHMARK_CORPUS
from docforge.eval.run_benchmark import run_benchmark
from docforge.extractors.cascade import ExtractionCascade
from docforge.manifest.cost_tracker import InferenceCostTracker, verify_manifest

st.set_page_config(page_title="DocForge Clinical Document Intelligence", layout="wide")


@st.cache_data
def _cached_benchmark() -> dict:
    return run_benchmark(verbose=False)


st.title("DocForge — Calibrated Clinical Document Intelligence")
st.caption(
    "Deterministic-First Cascade (Regex + RapidFuzz Ontology) → Platt Scaling Calibration → "
    "HITL Review Queue → HL7 FHIR R4 / OMOP CDM → SHA-256 Execution Manifest"
)

bench = _cached_benchmark()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Micro-F1 (25-Note Corpus)", f"{bench['f1_score_pct']}%", f"{bench['gold_entities_total']} spans")
c2.metric("2-Fold OOF Platt ECE", f"{bench['post_calibration_ece']:.4f}", f"from {bench['pre_calibration_ece']:.4f}")
c3.metric("HITL Auto-Accepted", f"{bench['human_review_reduction_pct']}%", f"{bench['review_queue_entities']} queued")
c4.metric("Manifest SHA-256", "VERIFIED" if bench["manifest_verified"] else "FAILED", f"{bench['fhir_resources_serialized']} FHIR")

tab_extract, tab_interop, tab_manifest = st.tabs(
    ["Live Cascade & HITL Queue", "HL7 FHIR R4 & OMOP CDM Exports", "SHA-256 Execution Manifest"]
)

sample_options = {f"{d.doc_id} ({len(d.gold_entities)} gold spans)": d.text for d in BENCHMARK_CORPUS[:8]}
sample_options["Custom Note"] = (
    "Patient diagnosed with type 2 diabetes mellitus and hypertension; "
    "started on metformin 500 mg PO BID. BP 138/86 mmHg, HbA1c 7.6%. Denies chest pain."
)

selected_label = st.sidebar.selectbox("Select Clinical Note", list(sample_options.keys()))
threshold = st.sidebar.slider("Auto-Accept Confidence Threshold", 0.50, 0.99, 0.85, 0.01)

note_text = st.text_area("Clinical Note / HL7v2 / C-CDA Input", value=sample_options[selected_label], height=140)

queue = ReviewQueue(threshold=threshold)
cascade = ExtractionCascade(review_queue=queue)
result = cascade.extract_document(raw_text=note_text, document_id="ui-doc-001", record_in_queue=True)
entities = list(result.entities)

fhir_bundle = to_fhir_bundle("pat-ui-001", entities, doc_metadata=result.document_metadata)
omop_tables = to_omop_cdm_tables(person_id=1001, entities=entities, note_id=1)

tracker = InferenceCostTracker()
manifest = tracker.generate_manifest(
    doc_id="ui-doc-001",
    pages=1,
    prompt_tokens=result.escalated_prompt_tokens,
    completion_tokens=result.escalated_completion_tokens,
    raw_input=note_text,
    pipeline_spec=cascade.spec,
    output_payload=fhir_bundle,
    baseline_prompt_tokens=result.baseline_prompt_tokens,
    baseline_completion_tokens=result.baseline_completion_tokens,
    tier_counts=result.tier_counts,
)

with tab_extract:
    m1, m2, m3 = st.columns(3)
    m1.metric("Extracted Entities", len(entities))
    m2.metric("Auto-Accepted", result.auto_accepted_count)
    m3.metric("Clinician Review Queue", result.review_queue_count)

    if entities:
        rows = [
            {
                "Type": e.entity_type.value,
                "Text": e.text,
                "Normalized": e.normalized_term,
                "Code": f"{e.coding_system}: {e.code}",
                "Tier": e.extractor_tier.value,
                "Negated": e.negated,
                "Raw Score": round(e.raw_score, 3),
                "Calibrated": f"{e.calibrated_confidence * 100:.1f}%",
                "Routing": e.routing_action.value,
            }
            for e in entities
        ]
        st.subheader("All Extracted Entities")
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

        pending = queue.pending_items()
        st.subheader(f"Clinician Review Queue (< {int(threshold * 100)}% Confidence)")
        if pending:
            q_rows = [
                {
                    "Item ID": item.item_id,
                    "Type": item.entity.entity_type.value,
                    "Span": item.entity.text,
                    "Candidate": f"{item.entity.normalized_term} ({item.entity.code})",
                    "Calibrated": f"{item.entity.calibrated_confidence * 100:.1f}%",
                    "Status": item.status.value,
                }
                for item in pending
            ]
            st.dataframe(pd.DataFrame(q_rows), use_container_width=True)
        else:
            st.success("All extracted entities met the auto-accept confidence threshold.")
    else:
        st.info("No clinical entities detected in the current input.")

with tab_interop:
    col_fhir, col_omop = st.columns(2)
    with col_fhir:
        st.subheader(f"HL7 FHIR R4 Bundle ({fhir_bundle['total']} resources)")
        st.code(json.dumps(fhir_bundle, indent=2), language="json")
    with col_omop:
        st.subheader("OMOP CDM v5.4 Tables")
        for tbl_name, tbl_rows in omop_tables.items():
            if tbl_rows:
                st.markdown(f"**`{tbl_name}`** ({len(tbl_rows)} rows)")
                st.dataframe(pd.DataFrame(tbl_rows), use_container_width=True)

with tab_manifest:
    is_valid = verify_manifest(manifest)
    st.metric("Cryptographic SHA-256 Verification", "VALID" if is_valid else "TAMPERED")
    st.code(json.dumps(manifest, indent=2), language="json")
