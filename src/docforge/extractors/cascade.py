"""
Deterministic-First Clinical Extraction Cascade.

Compiles and executes a multi-stage DAG pipeline:
    Tier 1: RegexExtractor (deterministic vitals, labs, dosages, routes, frequencies, dates)
    Tier 2: OntologyMatcher (RapidFuzz ICD-10-CM, RxNorm, LOINC, CPT, SNOMED-CT lexicons)
    Tier 3: Pluggable LLM / Contextual Heuristic Fallback (colloquial & ambiguous spans)
followed by clause-bounded negation detection, Platt scaling confidence calibration,
and HITL clinician review queue routing.
"""
import math
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from docforge.compiler.dag_compiler import compile_pipeline
from docforge.confidence.calibration import PlattCalibrator
from docforge.confidence.review_queue import ReviewQueue
from docforge.extractors.ontology_matcher import OntologyMatcher
from docforge.extractors.regex_extractor import (
    RegexExtractor,
    is_span_negated,
    make_entity_id,
    normalize_clinical_input,
)
from docforge.models.spec import (
    CascadeExtractionResult,
    CodingSystem,
    EntityType,
    ExtractedEntity,
    ExtractionPipelineSpec,
    ExtractorTier,
    PipelineStep,
    RoutingAction,
    StepType,
    default_cascade_spec,
)

LLMExtractorCallable = Callable[[str, List[Tuple[int, int]]], List[ExtractedEntity]]

# Colloquial / paraphrased clinical cues resolved by Tier-3 contextual fallback
_COLLOQUIAL_PATTERNS: List[Tuple[re.Pattern[str], EntityType, str, str, CodingSystem, float]] = [
    (
        re.compile(r"\b(?:blood\s+sugars?\s+running\s+high|high\s+blood\s+sugars?|elevated\s+sugars?)\b", re.I),
        EntityType.DIAGNOSIS,
        "Type 2 diabetes mellitus",
        "E11.9",
        CodingSystem.ICD_10_CM,
        0.77,
    ),
    (
        re.compile(r"\b(?:trouble\s+catching\s+(?:his|her|their\s+)?breath|winded\s+on\s+exertion|air\s+hunger)\b", re.I),
        EntityType.SYMPTOM,
        "Shortness of breath",
        "R06.02",
        CodingSystem.ICD_10_CM,
        0.78,
    ),
    (
        re.compile(r"\b(?:chest\s+tightness|chest\s+pressure|heaviness\s+in\s+(?:the\s+)?chest)\b", re.I),
        EntityType.SYMPTOM,
        "Chest pain, unspecified",
        "R07.9",
        CodingSystem.ICD_10_CM,
        0.79,
    ),
    (
        re.compile(r"\b(?:heart\s+racing|fluttering\s+in\s+chest)\b", re.I),
        EntityType.SYMPTOM,
        "Palpitations",
        "R00.2",
        CodingSystem.ICD_10_CM,
        0.76,
    ),
    (
        re.compile(r"\b(?:irregular\s+heartbeat|irregularly\s+irregular\s+rhythm)\b", re.I),
        EntityType.DIAGNOSIS,
        "Unspecified atrial fibrillation",
        "I48.91",
        CodingSystem.ICD_10_CM,
        0.78,
    ),
    (
        re.compile(r"\b(?:worsening\s+renal\s+function|declining\s+kidney\s+function)\b", re.I),
        EntityType.DIAGNOSIS,
        "Acute kidney failure, unspecified",
        "N17.9",
        CodingSystem.ICD_10_CM,
        0.75,
    ),
    (
        re.compile(r"\b(?:swelling\s+in\s+both\s+legs|bilateral\s+ankle\s+swelling|ankle\s+swelling)\b", re.I),
        EntityType.SYMPTOM,
        "Localized edema",
        "R60.0",
        CodingSystem.ICD_10_CM,
        0.79,
    ),
    (
        re.compile(r"\b(?:water\s+pill)\b", re.I),
        EntityType.MEDICATION,
        "Furosemide",
        "4603",
        CodingSystem.RXNORM,
        0.72,
    ),
    (
        re.compile(r"\b(?:blood\s+thinner)\b", re.I),
        EntityType.MEDICATION,
        "Apixaban",
        "1364430",
        CodingSystem.RXNORM,
        0.70,
    ),
    (
        re.compile(r"\b(?:acid\s+reflux|chronic\s+heartburn|heartburn)\b", re.I),
        EntityType.DIAGNOSIS,
        "Gastro-esophageal reflux disease",
        "K21.9",
        CodingSystem.ICD_10_CM,
        0.80,
    ),
    (
        re.compile(r"\b(?:low\s+blood\s+counts)\b", re.I),
        EntityType.DIAGNOSIS,
        "Anemia, unspecified",
        "D64.9",
        CodingSystem.ICD_10_CM,
        0.74,
    ),
    (
        re.compile(r"\b(?:lung\s+infiltrate|consolidation\s+on\s+imaging)\b", re.I),
        EntityType.DIAGNOSIS,
        "Pneumonia, unspecified organism",
        "J18.9",
        CodingSystem.ICD_10_CM,
        0.76,
    ),
    (
        re.compile(r"\b(?:stomach\s+upset|queasiness)\b", re.I),
        EntityType.SYMPTOM,
        "Nausea",
        "R11.0",
        CodingSystem.ICD_10_CM,
        0.74,
    ),
    (
        re.compile(r"\b(?:fainting\s+spell|passed\s+out)\b", re.I),
        EntityType.SYMPTOM,
        "Syncope and collapse",
        "R55",
        CodingSystem.ICD_10_CM,
        0.78,
    ),
]

# Unresolved clinical cue detector used to decide whether a clause escalates to Tier-3 LLM
_AMBIGUOUS_CLAUSE_CUE_RE = re.compile(
    r"\b(?:suspected|possible|probable|questionable|versus|vs\.|unclear|borderline|"
    r"family\s+history|fhx|father|mother|sister|brother|discussed|consider|evaluate\s+for|"
    r"sugar|winded|tightness|heaviness|racing|fluttering|swelling|water\s+pill|"
    r"blood\s+thinner|heartburn|reflux|infiltrate|fainting|passed\s+out|upset)\b",
    re.IGNORECASE,
)

_HEDGED_OR_NONPATIENT_RE = re.compile(
    r"\b(?:suspected|possible|probable|questionable|borderline|versus|vs\.|"
    r"family\s+history|fhx|father|mother|sister|brother|discussed|consider|"
    r"if\s+needed|occasional|history\s+of)\b",
    re.IGNORECASE,
)

_NEGATABLE_TYPES = {
    EntityType.DIAGNOSIS,
    EntityType.SYMPTOM,
    EntityType.ALLERGY,
    EntityType.PROCEDURE,
    EntityType.MEDICATION,
}


class ExtractionCascade:
    """
    Production deterministic-first extraction cascade compiled via DAG specification.
    """

    # Baseline schema + few-shot prompt overhead per document/page in an all-LLM pipeline
    BASELINE_SCHEMA_PROMPT_TOKENS = 420
    CASCADE_COMPACT_PROMPT_TOKENS = 180

    def __init__(
        self,
        spec: Optional[ExtractionPipelineSpec] = None,
        regex_extractor: Optional[RegexExtractor] = None,
        ontology_matcher: Optional[OntologyMatcher] = None,
        calibrator: Optional[PlattCalibrator] = None,
        review_queue: Optional[ReviewQueue] = None,
        llm_extractor_fn: Optional[LLMExtractorCallable] = None,
    ) -> None:
        self.spec = spec or default_cascade_spec()
        self.regex_extractor = regex_extractor or RegexExtractor()
        self.ontology_matcher = ontology_matcher or OntologyMatcher()
        self.calibrator = calibrator or PlattCalibrator()
        self.review_queue = review_queue or ReviewQueue(threshold=self.spec.confidence_threshold)
        self.llm_extractor_fn = llm_extractor_fn

        self._compiled = compile_pipeline(
            self.spec,
            handlers={
                StepType.DOCUMENT_NORMALIZER: self._step_normalize,
                StepType.REGEX_EXTRACTOR: self._step_regex,
                StepType.ONTOLOGY_MATCHER: self._step_ontology,
                StepType.LLM_EXTRACTOR: self._step_fallback,
                StepType.CONFIDENCE_CALIBRATOR: self._step_calibrate,
            },
        )

    def _step_normalize(self, step: PipelineStep, ctx: Dict[str, Any]) -> Dict[str, Any]:
        raw_text: str = ctx["raw_text"]
        norm_text, fmt, doc_meta = normalize_clinical_input(raw_text)
        ctx["normalized_text"] = norm_text
        ctx["source_format"] = fmt
        ctx["document_metadata"] = doc_meta
        return {"format": fmt.value, "normalized_chars": len(norm_text)}

    def _step_regex(self, step: PipelineStep, ctx: Dict[str, Any]) -> Dict[str, Any]:
        norm_text: str = ctx.get("normalized_text", ctx["raw_text"])
        t1_entities = self.regex_extractor.extract(norm_text)
        ctx["entities"] = t1_entities
        return {"tier1_count": len(t1_entities)}

    def _step_ontology(self, step: PipelineStep, ctx: Dict[str, Any]) -> Dict[str, Any]:
        norm_text: str = ctx.get("normalized_text", ctx["raw_text"])
        existing: List[ExtractedEntity] = ctx.get("entities", [])
        t2_entities, retained_t1 = self.ontology_matcher.extract_entities(
            norm_text,
            existing_entities=existing,
        )
        merged = retained_t1 + t2_entities
        merged.sort(key=lambda e: (e.start_char, -e.end_char))
        ctx["entities"] = merged
        return {"tier2_count": len(t2_entities), "retained_tier1_count": len(retained_t1)}

    def _step_fallback(self, step: PipelineStep, ctx: Dict[str, Any]) -> Dict[str, Any]:
        norm_text: str = ctx.get("normalized_text", ctx["raw_text"])
        existing: List[ExtractedEntity] = list(ctx.get("entities", []))
        occupied = [(e.start_char, e.end_char) for e in existing]

        t3_entities: List[ExtractedEntity] = []
        if self.llm_extractor_fn is not None:
            custom_ents = self.llm_extractor_fn(norm_text, occupied)
            for ce in custom_ents:
                if not any(ce.start_char < oe and ce.end_char > os_ for os_, oe in occupied):
                    occupied.append((ce.start_char, ce.end_char))
                    t3_entities.append(ce)
        else:
            for pattern, ent_type, canon, code, sys_enum, raw_score in _COLLOQUIAL_PATTERNS:
                for m in pattern.finditer(norm_text):
                    s, e = m.start(), m.end()
                    if any(s < oe and e > os_ for os_, oe in occupied):
                        continue
                    occupied.append((s, e))
                    t3_entities.append(
                        ExtractedEntity(
                            entity_id=make_entity_id(ent_type, s, e, code),
                            entity_type=ent_type,
                            text=norm_text[s:e],
                            normalized_term=canon,
                            code=code,
                            coding_system=sys_enum.value,
                            start_char=s,
                            end_char=e,
                            extractor_tier=ExtractorTier.HEURISTIC_FALLBACK,
                            negated=False,
                            raw_score=raw_score,
                            metadata={"colloquial_resolution": True},
                        )
                    )

        merged = existing + t3_entities
        # Apply clause-scoped negation and uncertainty/historical framing detection
        for ent in merged:
            if ent.entity_type in _NEGATABLE_TYPES:
                ent.negated = is_span_negated(norm_text, ent.start_char, ent.end_char)
            clause_start = max(
                0,
                norm_text.rfind(".", 0, ent.start_char) + 1,
                norm_text.rfind("\n", 0, ent.start_char) + 1,
            )
            pre_clause = norm_text[clause_start : ent.start_char]
            if _HEDGED_OR_NONPATIENT_RE.search(pre_clause):
                ent.raw_score = round(min(ent.raw_score, 0.79), 3)
                ent.metadata["uncertain_framing"] = True

        # Filter to target_entities if restricted in spec
        allowed = set(ctx.get("target_entities", [e.value for e in EntityType]))
        merged = [e for e in merged if e.entity_type.value in allowed]
        merged.sort(key=lambda e: (e.start_char, -e.end_char))
        ctx["entities"] = merged

        # Compute baseline vs. escalated token utilization across clauses
        words = norm_text.split()
        doc_body_tokens = max(12, int(math.ceil(len(words) * 1.35)))
        baseline_prompt = self.BASELINE_SCHEMA_PROMPT_TOKENS + doc_body_tokens
        baseline_completion = max(24, len(merged) * 28)

        clauses = [c.strip() for c in re.split(r"[.;\n]+", norm_text) if c.strip()]
        escalated_clause_tokens = 0
        escalated_clauses = 0
        for cl in clauses:
            has_fuzzy_or_t3 = any(
                (e.extractor_tier == ExtractorTier.HEURISTIC_FALLBACK or e.metadata.get("fuzzy_match", False))
                and e.text in cl
                for e in merged
            )
            if has_fuzzy_or_t3 or _AMBIGUOUS_CLAUSE_CUE_RE.search(cl) or self.llm_extractor_fn is not None:
                escalated_clauses += 1
                escalated_clause_tokens += max(6, int(math.ceil(len(cl.split()) * 1.35)))

        if escalated_clauses > 0:
            escalated_prompt = self.CASCADE_COMPACT_PROMPT_TOKENS + escalated_clause_tokens
            escalated_completion = max(16, (len(t3_entities) + escalated_clauses) * 18)
        else:
            escalated_prompt = 0
            escalated_completion = 0

        escalated_prompt = min(escalated_prompt, baseline_prompt)
        escalated_completion = min(escalated_completion, baseline_completion)

        ctx["token_stats"] = {
            "baseline_prompt_tokens": baseline_prompt,
            "baseline_completion_tokens": baseline_completion,
            "escalated_prompt_tokens": escalated_prompt,
            "escalated_completion_tokens": escalated_completion,
            "bypassed_tokens": (baseline_prompt + baseline_completion) - (escalated_prompt + escalated_completion),
        }
        return {"tier3_count": len(t3_entities), "escalated_clauses": escalated_clauses}

    def _step_calibrate(self, step: PipelineStep, ctx: Dict[str, Any]) -> Dict[str, Any]:
        entities: List[ExtractedEntity] = ctx.get("entities", [])
        threshold: float = ctx.get("confidence_threshold", self.spec.confidence_threshold)
        doc_id: str = ctx["document_id"]

        for ent in entities:
            decision = self.calibrator.route_review(ent.raw_score, threshold=threshold)
            ent.calibrated_confidence = decision["calibrated_confidence"]
            ent.routing_action = RoutingAction(decision["routing_action"])

        if ctx.get("record_in_queue", True):
            self.review_queue.ingest(doc_id, entities)

        return {
            "calibrated_count": len(entities),
            "auto_accepted": sum(1 for e in entities if e.routing_action == RoutingAction.AUTO_ACCEPT),
            "queued_for_review": sum(
                1 for e in entities if e.routing_action == RoutingAction.CLINICIAN_REVIEW_QUEUE
            ),
        }

    def extract_document(
        self,
        raw_text: str,
        document_id: str = "doc-001",
        record_in_queue: bool = True,
    ) -> CascadeExtractionResult:
        """Execute the compiled deterministic-first cascade on a clinical document."""
        ctx = self._compiled.execute(
            {
                "raw_text": raw_text,
                "document_id": document_id,
                "record_in_queue": record_in_queue,
            }
        )
        entities: List[ExtractedEntity] = ctx.get("entities", [])
        tier_counts: Dict[str, int] = {
            ExtractorTier.REGEX.value: sum(1 for e in entities if e.extractor_tier == ExtractorTier.REGEX),
            ExtractorTier.ONTOLOGY.value: sum(1 for e in entities if e.extractor_tier == ExtractorTier.ONTOLOGY),
            ExtractorTier.HEURISTIC_FALLBACK.value: sum(
                1 for e in entities if e.extractor_tier == ExtractorTier.HEURISTIC_FALLBACK
            ),
        }
        auto_count = sum(1 for e in entities if e.routing_action == RoutingAction.AUTO_ACCEPT)
        review_count = sum(1 for e in entities if e.routing_action == RoutingAction.CLINICIAN_REVIEW_QUEUE)
        tstats = ctx.get(
            "token_stats",
            {
                "baseline_prompt_tokens": 0,
                "baseline_completion_tokens": 0,
                "escalated_prompt_tokens": 0,
                "escalated_completion_tokens": 0,
                "bypassed_tokens": 0,
            },
        )
        return CascadeExtractionResult(
            document_id=document_id,
            source_format=ctx["source_format"],
            normalized_text=ctx["normalized_text"],
            entities=entities,
            tier_counts=tier_counts,
            auto_accepted_count=auto_count,
            review_queue_count=review_count,
            baseline_prompt_tokens=tstats["baseline_prompt_tokens"],
            baseline_completion_tokens=tstats["baseline_completion_tokens"],
            escalated_prompt_tokens=tstats["escalated_prompt_tokens"],
            escalated_completion_tokens=tstats["escalated_completion_tokens"],
            bypassed_tokens=tstats["bypassed_tokens"],
            execution_order=ctx["execution_order"],
            document_metadata=ctx.get("document_metadata", {}),
        )

    def extract(self, raw_text: str, document_id: str = "doc-001") -> Sequence[ExtractedEntity]:
        """Convenience wrapper returning extracted entities directly."""
        return self.extract_document(raw_text=raw_text, document_id=document_id).entities
