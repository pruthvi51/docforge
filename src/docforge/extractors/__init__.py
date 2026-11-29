"""DocForge Clinical Extractors."""
from docforge.extractors.cascade import ExtractionCascade
from docforge.extractors.ontology_matcher import CLINICAL_ONTOLOGY, SYNONYM_MAP, OntologyMatcher
from docforge.extractors.regex_extractor import (
    RegexExtractor,
    is_span_negated,
    normalize_clinical_input,
)

__all__ = [
    "CLINICAL_ONTOLOGY",
    "ExtractionCascade",
    "OntologyMatcher",
    "RegexExtractor",
    "SYNONYM_MAP",
    "is_span_negated",
    "normalize_clinical_input",
]
