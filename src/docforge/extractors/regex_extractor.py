"""
Tier-1 Deterministic Clinical Regex Extractor, Negation Detector, and Format Normalizer.

Extracts structured clinical spans (vitals, paired lab tests & lab values, dosages,
routes, frequencies, durations, encounter dates, clinical severity, explicit ICD-10 codes)
and normalizes HL7v2 segments and C-CDA XML snippets into clean clinical text.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from docforge.models.spec import (
    CodingSystem,
    DocumentFormat,
    EntityType,
    ExtractedEntity,
    ExtractorTier,
)

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

# Pre-negation triggers (NegEx-inspired, clause-bounded)
_PRE_NEGATION_RE = re.compile(
    r"\b(?:"
    r"denies|denied|deny|"
    r"no\s+evidence\s+of|no\s+signs?\s+of|no\s+history\s+of|no\s+acute|no\s+known|"
    r"negative\s+for|ruled\s+out|r/o|"
    r"without\s+any|without|free\s+of|absence\s+of|"
    r"not\s+experiencing|never\s+had|unremarkable\s+for|"
    r"no"
    r")\b",
    re.IGNORECASE,
)

_POST_NEGATION_RE = re.compile(
    r"^\s*(?:was\s+ruled\s+out|is\s+ruled\s+out|ruled\s+out|is\s+negative|absent|not\s+present)\b",
    re.IGNORECASE,
)

# Conjunctions / clause transitions that terminate a preceding negation scope
_CLAUSE_RESET_RE = re.compile(
    r"(?:[.;:\n]|\b(?:but|however|except|though|although|yet|presents\s+with|positive\s+for|reports|complains\s+of|noted\s+to\s+have|diagnosed\s+with)\b)",
    re.IGNORECASE,
)


def make_entity_id(entity_type: EntityType, start: int, end: int, code: str) -> str:
    """Create a deterministic short entity identifier."""
    digest = hashlib.sha256(f"{entity_type.value}:{start}:{end}:{code}".encode("utf-8")).hexdigest()[:10]
    return f"ent-{digest}"


def is_span_negated(text: str, start_char: int, end_char: int) -> bool:
    """
    Determine whether the clinical concept at [start_char, end_char] is negated
    within its local grammatical clause.
    """
    window_start = max(0, start_char - 75)
    pre_context = text[window_start:start_char]

    # Truncate pre_context at the last clause boundary or contrast conjunction
    resets = list(_CLAUSE_RESET_RE.finditer(pre_context))
    if resets:
        pre_context = pre_context[resets[-1].end():]

    if _PRE_NEGATION_RE.search(pre_context):
        return True

    post_context = text[end_char:min(len(text), end_char + 30)]
    if _POST_NEGATION_RE.search(post_context):
        return True

    return False


def _format_hl7_date(raw_dt: str) -> Optional[str]:
    clean = raw_dt.strip()
    if len(clean) >= 8 and clean[:8].isdigit():
        return f"{clean[:4]}-{clean[4:6]}-{clean[6:8]}"
    return None


def normalize_clinical_input(raw_text: str) -> Tuple[str, DocumentFormat, Dict[str, Any]]:
    """
    Normalize raw clinical text, HL7v2 pipe-delimited messages, or C-CDA XML snippets
    into clean clinical prose while extracting patient/encounter header metadata.
    """
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    metadata: Dict[str, Any] = {}

    # 1. Detect HL7v2 message segments
    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    hl7_prefixes = ("MSH|", "PID|", "PV1|", "DG1|", "OBX|", "RXA|", "RXE|", "AL1|", "PR1|", "OBR|")
    if lines and any(lines[0].startswith(p) for p in hl7_prefixes):
        rendered_lines: List[str] = []
        for line in lines:
            fields = line.split("|")
            seg = fields[0]
            if seg == "MSH" and len(fields) > 6:
                dt = _format_hl7_date(fields[6])
                if dt:
                    metadata.setdefault("encounter_date", dt)
            elif seg == "PID":
                if len(fields) > 3 and fields[3]:
                    metadata["patient_id"] = fields[3].split("^")[0]
                if len(fields) > 5 and fields[5]:
                    parts = fields[5].split("^")
                    name = " ".join(p for p in reversed(parts[:2]) if p).strip()
                    if name:
                        metadata["patient_name"] = name
                if len(fields) > 7:
                    dob = _format_hl7_date(fields[7])
                    if dob:
                        metadata["birth_date"] = dob
                if len(fields) > 8 and fields[8]:
                    g_map = {"M": "male", "F": "female", "O": "other", "U": "unknown"}
                    metadata["gender"] = g_map.get(fields[8].upper(), "unknown")
            elif seg == "PV1":
                if len(fields) > 44:
                    dt = _format_hl7_date(fields[44])
                    if dt:
                        metadata["encounter_date"] = dt
                        rendered_lines.append(f"Encounter Date: {dt}.")
            elif seg == "DG1" and len(fields) > 3:
                comp = fields[3].split("^")
                code = comp[0].strip()
                desc = comp[1].strip() if len(comp) > 1 and comp[1].strip() else code
                rendered_lines.append(f"Diagnosis: {desc} ({code}).")
                if len(fields) > 5:
                    dt = _format_hl7_date(fields[5])
                    if dt and "Encounter Date:" not in " ".join(rendered_lines):
                        rendered_lines.insert(0, f"Encounter Date: {dt}.")
            elif seg == "OBX" and len(fields) > 5:
                obs_comp = fields[3].split("^")
                obs_name = obs_comp[1].strip() if len(obs_comp) > 1 and obs_comp[1].strip() else obs_comp[0].strip()
                val = fields[5].strip()
                unit = fields[6].split("^")[0].strip() if len(fields) > 6 and fields[6] else ""
                val_str = f"{val} {unit}".strip()
                rendered_lines.append(f"{obs_name}: {val_str}.")
            elif seg in ("RXA", "RXE") and len(fields) > 5:
                idx = 5 if seg == "RXA" else 2
                drug_comp = fields[idx].split("^")
                drug_name = drug_comp[1].strip() if len(drug_comp) > 1 and drug_comp[1].strip() else drug_comp[0].strip()
                dose = fields[6].strip() if seg == "RXA" and len(fields) > 6 else (fields[3].strip() if len(fields) > 3 else "")
                unit = fields[7].split("^")[0].strip() if seg == "RXA" and len(fields) > 7 else ""
                route = fields[9].split("^")[0].strip() if len(fields) > 9 and fields[9] else ""
                parts_out = [p for p in [drug_name, f"{dose} {unit}".strip(), route] if p]
                rendered_lines.append(f"Medication: {' '.join(parts_out)}.")
            elif seg == "AL1" and len(fields) > 3:
                al_comp = fields[3].split("^")
                substance = al_comp[1].strip() if len(al_comp) > 1 and al_comp[1].strip() else al_comp[0].strip()
                rendered_lines.append(f"Allergy: {substance}.")
            elif seg == "PR1" and len(fields) > 3:
                pr_comp = fields[3].split("^")
                proc_name = pr_comp[1].strip() if len(pr_comp) > 1 and pr_comp[1].strip() else pr_comp[0].strip()
                rendered_lines.append(f"Procedure: {proc_name}.")

        if "encounter_date" in metadata and not any("Encounter Date:" in r for r in rendered_lines):
            rendered_lines.insert(0, f"Encounter Date: {metadata['encounter_date']}.")

        normalized = "\n".join(rendered_lines) if rendered_lines else cleaned
        return normalized, DocumentFormat.HL7V2, metadata

    # 2. Detect C-CDA / HL7 XML documents or snippets
    if cleaned.startswith("<") and (
        "ClinicalDocument" in cleaned
        or "<section" in cleaned
        or "<component" in cleaned
        or "<observation" in cleaned
    ):
        xml_lines: List[str] = []
        try:
            root = ET.fromstring(cleaned)
            for elem in root.iter():
                local_tag = elem.tag.split("}")[-1]
                if local_tag == "effectiveTime" and "value" in elem.attrib:
                    dt = _format_hl7_date(elem.attrib["value"])
                    if dt and "encounter_date" not in metadata:
                        metadata["encounter_date"] = dt
                        xml_lines.append(f"Encounter Date: {dt}.")
                elif local_tag == "text" and elem.text and elem.text.strip():
                    snippet = " ".join(elem.text.split())
                    if snippet not in xml_lines:
                        xml_lines.append(snippet)
                elif local_tag == "code" and "displayName" in elem.attrib:
                    disp = elem.attrib["displayName"].strip()
                    if disp and not any(disp.lower() in ln.lower() for ln in xml_lines):
                        xml_lines.append(f"{disp}.")
                elif local_tag == "value" and "value" in elem.attrib:
                    v = elem.attrib["value"].strip()
                    u = elem.attrib.get("unit", "").strip()
                    if v and xml_lines and not xml_lines[-1].endswith(f"{v} {u}.".strip()):
                        last = xml_lines[-1].rstrip(".")
                        xml_lines[-1] = f"{last}: {v} {u}".strip() + "."
        except ET.ParseError:
            stripped = re.sub(r"<[^>]+>", " ", cleaned)
            xml_lines.append(" ".join(stripped.split()))

        normalized = "\n".join(xml_lines) if xml_lines else cleaned
        return normalized, DocumentFormat.CCDA_XML, metadata

    return cleaned, DocumentFormat.CLINICAL_NOTE, metadata


# Lab test definitions: (regex_pattern, canonical_name, loinc_code, default_unit)
_LAB_DEFS: List[Tuple[str, str, str, str]] = [
    (r"Hemoglobin\s+A1c|HbA1c|A1c", "Hemoglobin A1c", "4548-4", "%"),
    (r"Serum\s+Creatinine|Creatinine", "Serum Creatinine", "2160-0", "mg/dL"),
    (r"Fasting\s+Glucose|Blood\s+Glucose|Serum\s+Glucose|Glucose", "Glucose", "2345-7", "mg/dL"),
    (r"Troponin[\s-]*I|Troponin[\s-]*T|Troponin", "Troponin I", "10839-9", "ng/mL"),
    (r"eGFR", "Estimated GFR", "33914-3", "mL/min/1.73m2"),
    (r"NT-proBNP|BNP", "Natriuretic Peptide B", "30934-4", "pg/mL"),
    (r"White\s+Blood\s+Cell\s+Count|WBC", "Leukocytes (WBC)", "6690-2", "10*3/uL"),
    (r"Hemoglobin|Hgb", "Hemoglobin", "718-7", "g/dL"),
    (r"Hematocrit|Hct", "Hematocrit", "4544-3", "%"),
    (r"Platelets|Platelet\s+Count|Plt", "Platelets", "777-3", "10*3/uL"),
    (r"LDL-C|LDL\s+Cholesterol|LDL", "LDL Cholesterol", "13457-7", "mg/dL"),
    (r"Potassium|K\+", "Potassium", "2823-3", "mmol/L"),
    (r"Sodium|Na\+", "Sodium", "2951-2", "mmol/L"),
    (r"Lactate|Lactic\s+Acid", "Lactate", "2524-7", "mmol/L"),
    (r"TSH", "Thyrotropin (TSH)", "3016-3", "mIU/L"),
    (r"INR", "INR Coagulation", "6301-6", "{INR}"),
    (r"D-dimer", "Fibrin D-dimer", "48065-7", "ug/mL"),
    (r"Procalcitonin", "Procalcitonin", "33959-8", "ng/mL"),
    (r"BUN", "Blood Urea Nitrogen", "3094-0", "mg/dL"),
]

_LAB_UNIT_PATTERN = (
    r"(?:mL/min/1\.73m2|mL/min|x10\^3/uL|10\*3/uL|K/uL|mg/dL|g/dL|ng/mL|pg/mL|ug/mL|"
    r"mEq/L|mmol/L|mIU/L|uIU/mL|IU/L|U/L|%)"
)

_ROUTE_MAP: List[Tuple[str, str, str]] = [
    (r"intravenously|intravenous|IV", "Intravenous", "47625008"),
    (r"by\s+mouth|orally|oral|PO", "Oral", "26643006"),
    (r"subcutaneously|subcutaneous|subQ|SC|SQ", "Subcutaneous", "34206005"),
    (r"intramuscularly|intramuscular|IM", "Intramuscular", "78421000"),
    (r"sublingually|sublingual|SL", "Sublingual", "37839007"),
    (r"nebulized|inhalation|inhaled", "Inhalation", "447694001"),
    (r"topically|topical", "Topical", "6064005"),
    (r"transdermal", "Transdermal", "45890007"),
    (r"intranasal", "Intranasal", "46713006"),
    (r"ophthalmic", "Ophthalmic", "54485002"),
]

_FREQUENCY_MAP: List[Tuple[str, str, str]] = [
    (r"four\s+times\s+(?:a\s+day|daily)|QID|q\.i\.d\.", "Four times daily", "307439001"),
    (r"three\s+times\s+(?:a\s+day|daily)|TID|t\.i\.d\.", "Three times daily", "229798009"),
    (r"twice\s+(?:a\s+day|daily)|BID|b\.i\.d\.", "Twice daily", "229797004"),
    (r"once\s+daily|every\s+morning|QD|q\.d\.|QAM|daily", "Once daily", "229799001"),
    (r"at\s+bedtime|nightly|QHS|q\.h\.s\.", "At bedtime", "307443006"),
    (r"once\s+weekly|weekly", "Once weekly", "225760004"),
    (r"every\s+4\s+hours?|q4h", "Every 4 hours", "225756002"),
    (r"every\s+6\s+hours?|q6h", "Every 6 hours", "307468000"),
    (r"every\s+8\s+hours?|q8h", "Every 8 hours", "307469008"),
    (r"every\s+12\s+hours?|q12h", "Every 12 hours", "307470009"),
    (r"every\s+24\s+hours?|q24h", "Every 24 hours", "396125000"),
    (r"as\s+needed|PRN|p\.r\.n\.", "As needed (PRN)", "225761000"),
]

_SEVERITY_MAP: List[Tuple[str, str, str]] = [
    (r"moderate-to-severe", "Moderate to severe", "371924009"),
    (r"mild-to-moderate", "Mild to moderate", "371923003"),
    (r"acute-on-chronic", "Acute on chronic", "7087005"),
    (r"life-threatening", "Life threatening", "442452003"),
    (r"decompensated", "Decompensated", "260993007"),
    (r"uncontrolled", "Uncontrolled", "243866009"),
    (r"end-stage", "End-stage", "433146000"),
    (r"refractory", "Refractory", "31509001"),
    (r"critical", "Critical", "399166001"),
    (r"severely|severe", "Severe", "24484000"),
    (r"moderately|moderate", "Moderate", "6736007"),
    (r"mildly|mild", "Mild", "255604002"),
    (r"acute", "Acute", "373933003"),
    (r"chronic", "Chronic", "90734009"),
]


class RegexExtractor:
    """Deterministic Tier-1 clinical regex extractor with non-overlapping span resolution."""

    def __init__(self) -> None:
        self._bp_re = re.compile(
            r"\b(?:BP|blood\s+pressure)[:\s=]*(\d{2,3})\s*/\s*(\d{2,3})(?:\s*mmHg)?\b",
            re.IGNORECASE,
        )
        self._hr_re = re.compile(
            r"\b(?:HR|heart\s+rate|pulse)[:\s=]*(\d{2,3})(?:\s*(?:bpm|/min|beats/min))?\b",
            re.IGNORECASE,
        )
        self._spo2_re = re.compile(
            r"\b(?:SpO2|O2\s*sat(?:uration)?|oxygen\s+saturation)[:\s=]*(\d{2,3}(?:\.\d+)?)\s*%",
            re.IGNORECASE,
        )
        self._temp_re = re.compile(
            r"\b(?:Temp(?:erature)?|T)[:\s=]*(\d{2,3}\.\d)\s*°?\s*([FC])\b",
            re.IGNORECASE,
        )
        self._rr_re = re.compile(
            r"\b(?:RR|resp(?:iratory)?\s+rate)[:\s=]*(\d{1,2})(?:\s*(?:breaths/min|/min|rpm))?\b",
            re.IGNORECASE,
        )
        self._bmi_re = re.compile(
            r"\bBMI[:\s=]*(\d{2}(?:\.\d+)?)(?:\s*kg/m2)?\b",
            re.IGNORECASE,
        )

        self._lab_regexes: List[Tuple[re.Pattern[str], str, str, str]] = [
            (
                re.compile(
                    rf"(?<![A-Za-z])(?P<test>{pat})(?![A-Za-z])"
                    rf"(?:\s*(?:[:=]|of|was|is)\s*|\s+)"
                    rf"(?P<val>(?P<num>\d+(?:\.\d+)?)(?:\s*(?P<unit>{_LAB_UNIT_PATTERN}))?)(?![A-Za-z0-9/])",
                    re.IGNORECASE,
                ),
                canon,
                loinc,
                default_unit,
            )
            for pat, canon, loinc, default_unit in _LAB_DEFS
        ]

        self._iso_date_re = re.compile(r"\b(20\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b")
        self._us_date_re = re.compile(r"\b(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(20\d{2})\b")
        self._text_date_re = re.compile(
            r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
            r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
            r"\s+(\d{1,2}),?\s+(20\d{2})\b",
            re.IGNORECASE,
        )

        self._duration_re = re.compile(
            r"\b(?:for\s+|x\s*)(\d+)\s*(days?|weeks?|months?|hours?|years?|yrs?)\b",
            re.IGNORECASE,
        )

        self._dosage_re = re.compile(
            r"(?<![A-Za-z0-9/.-])(\d+(?:\.\d+)?)\s*(mg|mcg|g|mL|ml|units|IU|mEq|puffs?|tablets?|tabs?|capsules?)\b(?!\s*/\s*(?:dL|mL|L|min))",
            re.IGNORECASE,
        )

        self._route_regexes = [
            (re.compile(rf"(?<![A-Za-z])(?:{pat})(?![A-Za-z])", re.IGNORECASE), canon, code)
            for pat, canon, code in _ROUTE_MAP
        ]
        self._freq_regexes = [
            (re.compile(rf"(?<![A-Za-z])(?:{pat})(?![A-Za-z])", re.IGNORECASE), canon, code)
            for pat, canon, code in _FREQUENCY_MAP
        ]
        self._sev_regexes = [
            (re.compile(rf"\b(?:{pat})\b", re.IGNORECASE), canon, code)
            for pat, canon, code in _SEVERITY_MAP
        ]

    @staticmethod
    def _overlaps(start: int, end: int, occupied: List[Tuple[int, int]]) -> bool:
        for os_, oe in occupied:
            if start < oe and end > os_:
                return True
        return False

    def extract(self, text: str) -> List[ExtractedEntity]:
        """Extract all deterministic Tier-1 clinical spans without internal overlap."""
        entities: List[ExtractedEntity] = []
        occupied: List[Tuple[int, int]] = []

        def add_entity(
            entity_type: EntityType,
            start: int,
            end: int,
            normalized_term: str,
            code: str,
            coding_system: CodingSystem,
            raw_score: float = 0.96,
            numeric_value: Optional[float] = None,
            unit: Optional[str] = None,
            metadata: Optional[Dict[str, Any]] = None,
        ) -> bool:
            if self._overlaps(start, end, occupied):
                return False
            occupied.append((start, end))
            entities.append(
                ExtractedEntity(
                    entity_id=make_entity_id(entity_type, start, end, code),
                    entity_type=entity_type,
                    text=text[start:end],
                    normalized_term=normalized_term,
                    code=code,
                    coding_system=coding_system.value,
                    start_char=start,
                    end_char=end,
                    extractor_tier=ExtractorTier.REGEX,
                    negated=False,
                    numeric_value=numeric_value,
                    unit=unit,
                    raw_score=raw_score,
                    metadata=metadata or {},
                )
            )
            return True

        # 1. Vital Signs
        for m in self._bp_re.finditer(text):
            sys_val = float(m.group(1))
            dia_val = float(m.group(2))
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Blood pressure systolic and diastolic",
                "85354-9",
                CodingSystem.LOINC,
                raw_score=0.98,
                numeric_value=sys_val,
                unit="mm[Hg]",
                metadata={"systolic": sys_val, "diastolic": dia_val, "display_unit": "mmHg"},
            )

        for m in self._hr_re.finditer(text):
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Heart rate",
                "8867-4",
                CodingSystem.LOINC,
                raw_score=0.97,
                numeric_value=float(m.group(1)),
                unit="/min",
            )

        for m in self._spo2_re.finditer(text):
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Oxygen saturation in Arterial blood by Pulse oximetry",
                "59408-5",
                CodingSystem.LOINC,
                raw_score=0.98,
                numeric_value=float(m.group(1)),
                unit="%",
            )

        for m in self._temp_re.finditer(text):
            scale = m.group(2).upper()
            ucum_unit = "[degF]" if scale == "F" else "Cel"
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Body temperature",
                "8310-5",
                CodingSystem.LOINC,
                raw_score=0.97,
                numeric_value=float(m.group(1)),
                unit=ucum_unit,
            )

        for m in self._rr_re.finditer(text):
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Respiratory rate",
                "9279-1",
                CodingSystem.LOINC,
                raw_score=0.96,
                numeric_value=float(m.group(1)),
                unit="/min",
            )

        for m in self._bmi_re.finditer(text):
            add_entity(
                EntityType.VITAL_SIGN,
                m.start(),
                m.end(),
                "Body mass index (BMI)",
                "39156-5",
                CodingSystem.LOINC,
                raw_score=0.97,
                numeric_value=float(m.group(1)),
                unit="kg/m2",
            )

        # 2. Paired Lab Test + Lab Value
        for regex, canon_name, loinc_code, default_unit in self._lab_regexes:
            for m in regex.finditer(text):
                t_start, t_end = m.start("test"), m.end("test")
                v_start, v_end = m.start("val"), m.end("val")
                if self._overlaps(t_start, t_end, occupied) or self._overlaps(v_start, v_end, occupied):
                    continue
                num_val = float(m.group("num"))
                unit_str = (m.group("unit") or default_unit).strip()
                add_entity(
                    EntityType.LAB_TEST,
                    t_start,
                    t_end,
                    canon_name,
                    loinc_code,
                    CodingSystem.LOINC,
                    raw_score=0.97,
                    metadata={"paired_value": num_val, "paired_unit": unit_str},
                )
                add_entity(
                    EntityType.LAB_VALUE,
                    v_start,
                    v_end,
                    f"{num_val:g} {unit_str}".strip(),
                    unit_str,
                    CodingSystem.UCUM,
                    raw_score=0.96,
                    numeric_value=num_val,
                    unit=unit_str,
                    metadata={"lab_code": loinc_code, "lab_name": canon_name},
                )

        # 3. Encounter Dates
        for m in self._iso_date_re.finditer(text):
            iso_str = m.group(1)
            add_entity(
                EntityType.ENCOUNTER_DATE,
                m.start(),
                m.end(),
                iso_str,
                iso_str,
                CodingSystem.ISO_8601,
                raw_score=0.99,
            )

        for m in self._us_date_re.finditer(text):
            month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                iso_str = datetime(year, month, day).strftime("%Y-%m-%d")
                add_entity(
                    EntityType.ENCOUNTER_DATE,
                    m.start(),
                    m.end(),
                    iso_str,
                    iso_str,
                    CodingSystem.ISO_8601,
                    raw_score=0.98,
                )
            except ValueError:
                pass

        for m in self._text_date_re.finditer(text):
            m_key = m.group(1).lower()
            month = MONTH_MAP.get(m_key, 1)
            day, year = int(m.group(2)), int(m.group(3))
            try:
                iso_str = datetime(year, month, day).strftime("%Y-%m-%d")
                add_entity(
                    EntityType.ENCOUNTER_DATE,
                    m.start(),
                    m.end(),
                    iso_str,
                    iso_str,
                    CodingSystem.ISO_8601,
                    raw_score=0.98,
                )
            except ValueError:
                pass

        # 4. Medication Duration (before Dosage so "x 14 days" / "for 7 days" isn't misread)
        for m in self._duration_re.finditer(text):
            qty = float(m.group(1))
            unit_raw = m.group(2).lower()
            if unit_raw.startswith("day"):
                ucum = "d"
            elif unit_raw.startswith("week"):
                ucum = "wk"
            elif unit_raw.startswith("month"):
                ucum = "mo"
            elif unit_raw.startswith("hour"):
                ucum = "h"
            else:
                ucum = "a"
            add_entity(
                EntityType.DURATION,
                m.start(),
                m.end(),
                f"{int(qty)} {unit_raw}",
                ucum,
                CodingSystem.UCUM,
                raw_score=0.95,
                numeric_value=qty,
                unit=ucum,
            )

        # 5. Medication Dosages
        for m in self._dosage_re.finditer(text):
            qty = float(m.group(1))
            unit_raw = m.group(2)
            unit_norm = "mL" if unit_raw.lower() == "ml" else unit_raw.lower()
            if unit_raw in ("IU", "mEq"):
                unit_norm = unit_raw
            add_entity(
                EntityType.DOSAGE,
                m.start(),
                m.end(),
                f"{m.group(1)} {unit_norm}",
                unit_norm,
                CodingSystem.UCUM,
                raw_score=0.96,
                numeric_value=qty,
                unit=unit_norm,
            )

        # 6. Administration Routes
        for regex, canon_route, snomed_code in self._route_regexes:
            for m in regex.finditer(text):
                # Avoid matching uppercase "SC" or "PO" inside unrelated words (already guarded)
                if m.group(0) in ("sc", "sl", "im") and not m.group(0).isupper():
                    continue
                add_entity(
                    EntityType.ROUTE,
                    m.start(),
                    m.end(),
                    canon_route,
                    snomed_code,
                    CodingSystem.SNOMED_CT,
                    raw_score=0.95,
                )

        # 7. Medication Frequencies
        for regex, canon_freq, snomed_code in self._freq_regexes:
            for m in regex.finditer(text):
                add_entity(
                    EntityType.FREQUENCY,
                    m.start(),
                    m.end(),
                    canon_freq,
                    snomed_code,
                    CodingSystem.SNOMED_CT,
                    raw_score=0.95,
                )

        # 8. Clinical Severity Qualifiers (marked subsumable so longer canonical diagnoses can absorb them)
        for regex, canon_sev, snomed_code in self._sev_regexes:
            for m in regex.finditer(text):
                add_entity(
                    EntityType.CLINICAL_SEVERITY,
                    m.start(),
                    m.end(),
                    canon_sev,
                    snomed_code,
                    CodingSystem.SNOMED_CT,
                    raw_score=0.82,
                    metadata={"subsumable": True},
                )

        entities.sort(key=lambda e: (e.start_char, -e.end_char))
        return entities
