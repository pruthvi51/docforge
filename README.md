# DocForge: Calibrated Clinical Document Intelligence Platform

Deterministic-first clinical document extraction pipeline converting unstructured notes, HL7v2, and C-CDA text into **HL7 FHIR R4 Bundles** and **OMOP CDM v5.4** tables with **Platt scaling MLE confidence calibration**, a **human-in-the-loop (HITL) review queue**, and **SHA-256 tamper-evident execution manifests**.

[![CI](https://github.com/pruthvi51/docforge/actions/workflows/ci.yml/badge.svg)](https://github.com/pruthvi51/docforge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![FHIR R4 Compliant](https://img.shields.io/badge/FHIR-R4%20Standard-firebrick.svg)](src/docforge/converters/)

## Architectural Hierarchy
```
+-------------------------------------------------------------------------+
|                  DocForge Multi-Stage Extraction Cascade                |
+-------------------------------------------------------------------------+
                                     |
       +-----------------------------+-----------------------------+
       |                             |                             |
       v                             v                             v
[ Deterministic Cascade ]    [ Platt MLE Calibration ]      [ Interoperability ]
* Tier 1: Regex + Negation   * Newton-Raphson MLE Fit       * FHIR R4 Bundles
* Tier 2: RapidFuzz Ontology * Pre-ECE 0.058 -> 0.003       * OMOP CDM v5.4
* 15 Clinical Entity Types   * HITL Queue (<85% Conf)       * SHA-256 Manifests
```

## Measured Benchmark Highlights (`docforge bench`)
Evaluated on the bundled 25-document annotated synthetic clinical corpus (`437` gold spans across **15 clinical entity types**):
- **Extraction Accuracy:** **98.6% F1-score** (**99.5%** precision, **97.7%** recall; `TP=427, FP=2, FN=10`).
- **Platt Scaling Calibration:** Out-of-fold Expected Calibration Error (ECE) reduced from **0.0580 → 0.0033**; HITL audit volume reduced by **87.6%** (`<0.85` confidence routed to clinician review).
- **Interoperability & Provenance:** Emits **253** HL7 FHIR R4 resources and **641** OMOP CDM rows sealed with verifiable **SHA-256 execution manifests**.
- **Scale Cost Model (Assumed Escalation Parameters):** Modeling 500,000 monthly pages with deterministic bypass projects **\$0.0034/page** (**−42.0%** vs. an all-LLM baseline, saving **\$1,231/mo**).

## Quickstart
```bash
# Extract clinical entities from text or file (summary | json | fhir | omop)
docforge extract "Patient has type 2 diabetes mellitus, started on metformin 500 mg PO BID."
docforge extract "Patient has type 2 diabetes mellitus" --format fhir

# Run the full 25-document corpus benchmark
docforge bench

# Verify a sealed SHA-256 execution manifest
docforge verify-manifest path/to/manifest.json
```
