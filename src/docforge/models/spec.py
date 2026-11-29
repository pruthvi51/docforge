"""
Pydantic v2 Models for DocForge Clinical Extraction Pipelines.

Covers all 15 clinical entity types, extractor cascade tiers, coding systems,
HITL routing actions, and topological DAG pipeline specifications.
"""
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EntityType(str, Enum):
    """All 15 supported clinical entity types in DocForge."""

    DIAGNOSIS = "DIAGNOSIS"
    SYMPTOM = "SYMPTOM"
    MEDICATION = "MEDICATION"
    DOSAGE = "DOSAGE"
    ROUTE = "ROUTE"
    FREQUENCY = "FREQUENCY"
    DURATION = "DURATION"
    LAB_TEST = "LAB_TEST"
    LAB_VALUE = "LAB_VALUE"
    VITAL_SIGN = "VITAL_SIGN"
    PROCEDURE = "PROCEDURE"
    ALLERGY = "ALLERGY"
    ANATOMICAL_SITE = "ANATOMICAL_SITE"
    CLINICAL_SEVERITY = "CLINICAL_SEVERITY"
    ENCOUNTER_DATE = "ENCOUNTER_DATE"


class CodingSystem(str, Enum):
    """Standard clinical terminology coding systems."""

    ICD_10_CM = "ICD-10-CM"
    RXNORM = "RxNorm"
    LOINC = "LOINC"
    CPT = "CPT"
    SNOMED_CT = "SNOMED-CT"
    UCUM = "UCUM"
    ISO_8601 = "ISO-8601"


class ExtractorTier(str, Enum):
    """Tier in the deterministic-first clinical extraction cascade."""

    REGEX = "REGEX"
    ONTOLOGY = "ONTOLOGY"
    HEURISTIC_FALLBACK = "HEURISTIC_FALLBACK"


class RoutingAction(str, Enum):
    """Post-calibration confidence routing decision."""

    AUTO_ACCEPT = "AUTO_ACCEPT"
    CLINICIAN_REVIEW_QUEUE = "CLINICIAN_REVIEW_QUEUE"


class DocumentFormat(str, Enum):
    """Detected clinical source document format."""

    CLINICAL_NOTE = "CLINICAL_NOTE"
    HL7V2 = "HL7V2"
    CCDA_XML = "CCDA_XML"


class ExtractedEntity(BaseModel):
    """Normalized, span-grounded clinical entity emitted by the extraction cascade."""

    entity_id: str
    entity_type: EntityType
    text: str
    normalized_term: str
    code: str
    coding_system: str
    start_char: int = Field(ge=0)
    end_char: int = Field(ge=0)
    extractor_tier: ExtractorTier
    negated: bool = False
    numeric_value: Optional[float] = None
    unit: Optional[str] = None
    raw_score: float = Field(ge=0.0, le=1.0)
    calibrated_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    routing_action: RoutingAction = RoutingAction.AUTO_ACCEPT
    metadata: Dict[str, Any] = Field(default_factory=dict)


class StepType(str, Enum):
    """Pipeline DAG step node types."""

    DOCUMENT_NORMALIZER = "DOCUMENT_NORMALIZER"
    REGEX_EXTRACTOR = "REGEX_EXTRACTOR"
    ONTOLOGY_MATCHER = "ONTOLOGY_MATCHER"
    LLM_EXTRACTOR = "LLM_EXTRACTOR"
    CONFIDENCE_CALIBRATOR = "CONFIDENCE_CALIBRATOR"
    INTEROP_SERIALIZER = "INTEROP_SERIALIZER"


class PipelineStep(BaseModel):
    """Single node in an extraction DAG specification."""

    step_id: str
    step_type: StepType
    depends_on: List[str] = Field(default_factory=list)
    config: Dict[str, Any] = Field(default_factory=dict)


class ExtractionPipelineSpec(BaseModel):
    """Declarative specification for a multi-stage clinical extraction DAG."""

    pipeline_id: str
    target_entities: List[str] = Field(default_factory=lambda: [e.value for e in EntityType])
    confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    steps: List[PipelineStep]


class CascadeExtractionResult(BaseModel):
    """Full result of executing the deterministic-first cascade on a clinical document."""

    document_id: str
    source_format: DocumentFormat
    normalized_text: str
    entities: List[ExtractedEntity]
    tier_counts: Dict[str, int]
    auto_accepted_count: int
    review_queue_count: int
    baseline_prompt_tokens: int
    baseline_completion_tokens: int
    escalated_prompt_tokens: int
    escalated_completion_tokens: int
    bypassed_tokens: int
    execution_order: List[str]
    document_metadata: Dict[str, Any] = Field(default_factory=dict)


def default_cascade_spec(confidence_threshold: float = 0.85) -> ExtractionPipelineSpec:
    """Return the canonical DocForge deterministic-first extraction DAG specification."""
    return ExtractionPipelineSpec(
        pipeline_id="docforge-deterministic-cascade-v1",
        target_entities=[e.value for e in EntityType],
        confidence_threshold=confidence_threshold,
        steps=[
            PipelineStep(
                step_id="normalize_input",
                step_type=StepType.DOCUMENT_NORMALIZER,
            ),
            PipelineStep(
                step_id="tier1_regex",
                step_type=StepType.REGEX_EXTRACTOR,
                depends_on=["normalize_input"],
            ),
            PipelineStep(
                step_id="tier2_ontology",
                step_type=StepType.ONTOLOGY_MATCHER,
                depends_on=["tier1_regex"],
            ),
            PipelineStep(
                step_id="tier3_fallback",
                step_type=StepType.LLM_EXTRACTOR,
                depends_on=["tier2_ontology"],
            ),
            PipelineStep(
                step_id="platt_calibration",
                step_type=StepType.CONFIDENCE_CALIBRATOR,
                depends_on=["tier3_fallback"],
            ),
        ],
    )
