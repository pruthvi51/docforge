"""
HL7 FHIR R4 and OMOP CDM v5.4 Interoperability Serializers.

Converts span-grounded ExtractedEntity collections into:
1. Spec-compliant HL7 FHIR R4 JSON resources (Patient, Condition, Observation,
   MedicationRequest, Procedure, AllergyIntolerance) and full FHIR R4 Bundles.
2. Standardized OMOP CDM v5.4 relational tables (condition_occurrence, drug_exposure,
   measurement, procedure_occurrence, observation, note_nlp).
"""
import hashlib
import uuid
from typing import Any, Dict, List, Optional, Sequence, Set

from docforge.models.spec import CodingSystem, EntityType, ExtractedEntity

FHIR_SYSTEM_URLS: Dict[str, str] = {
    CodingSystem.ICD_10_CM.value: "http://hl7.org/fhir/sid/icd-10-cm",
    CodingSystem.RXNORM.value: "http://www.nlm.nih.gov/research/umls/rxnorm",
    CodingSystem.LOINC.value: "http://loinc.org",
    CodingSystem.CPT.value: "http://www.ama-assn.org/go/cpt",
    CodingSystem.SNOMED_CT.value: "http://snomed.info/sct",
    CodingSystem.UCUM.value: "http://unitsofmeasure.org",
}

# Curated standard OMOP Athena concept_id lookup table
OMOP_CONCEPT_MAP: Dict[str, int] = {
    # Conditions & Symptoms (SNOMED standard concept_ids mapped from ICD-10-CM)
    "E11.9": 201826,
    "E11.10": 443727,
    "I10": 320128,
    "J45.909": 317009,
    "J45.901": 312950,
    "J44.9": 255573,
    "J44.1": 255841,
    "I50.9": 316139,
    "I50.20": 443580,
    "I48.91": 313217,
    "I25.10": 317576,
    "I21.9": 4329847,
    "I21.4": 444406,
    "N18.30": 443597,
    "N18.9": 46271022,
    "N17.9": 197320,
    "J18.9": 255848,
    "N39.0": 81902,
    "A41.9": 132797,
    "E78.5": 432867,
    "E03.9": 140673,
    "K21.9": 318800,
    "I82.409": 4133004,
    "I26.99": 440417,
    "D50.9": 436659,
    "D64.9": 439777,
    "I63.9": 443454,
    "K35.80": 440448,
    "L03.90": 137977,
    "G47.33": 313459,
    "F32.9": 440383,
    "R06.02": 312437,
    "R06.01": 314965,
    "R06.2": 40479192,
    "R07.9": 77670,
    "R05.9": 254761,
    "R04.2": 261326,
    "R50.9": 437663,
    "R68.83": 4341247,
    "R11.0": 31967,
    "R11.10": 441408,
    "R53.83": 4223659,
    "R42": 4223938,
    "R51.9": 378253,
    "R00.2": 315078,
    "R60.0": 433595,
    "R10.9": 200219,
    "R55": 135333,
    "R30.0": 193862,
    "R61": 4149356,
    # Drugs (RxNorm standard concept_ids)
    "6809": 1503297,
    "860975": 40163924,
    "29046": 1308216,
    "316049": 19077547,
    "83367": 1545958,
    "301542": 1510813,
    "435": 1154343,
    "7213": 1112921,
    "4603": 956874,
    "17767": 1332418,
    "6918": 1307046,
    "20352": 1346823,
    "1364430": 43013024,
    "11289": 1310149,
    "67108": 1301025,
    "5224": 1367571,
    "32968": 1322184,
    "1191": 1112807,
    "274783": 1502905,
    "86009": 1550023,
    "1545653": 45774751,
    "2193": 1777806,
    "18631": 1734104,
    "11124": 1707687,
    "8339": 1746114,
    "723": 1713332,
    "2551": 1797513,
    "8640": 1551099,
    "6902": 1506270,
    "40790": 948078,
    "7646": 923645,
    "10582": 1501700,
    "161": 1125315,
    "7512": 1321341,
    "4917": 1361711,
    "36437": 739138,
    "7980": 1728416,
    # Measurements / Labs / Vitals (LOINC standard concept_ids)
    "85354-9": 3004249,
    "8480-6": 3004249,
    "8867-4": 3027018,
    "59408-5": 40762499,
    "8310-5": 3020891,
    "9279-1": 3024171,
    "39156-5": 3038553,
    "4548-4": 3004410,
    "2160-0": 3016723,
    "2345-7": 3004501,
    "10839-9": 3021337,
    "33914-3": 3049187,
    "30934-4": 3029187,
    "6690-2": 3000905,
    "718-7": 3000963,
    "4544-3": 3023314,
    "777-3": 3024929,
    "13457-7": 3028288,
    "2823-3": 3023103,
    "2951-2": 3019550,
    "2524-7": 3047181,
    "3016-3": 3009201,
    "6301-6": 3022217,
    "48065-7": 3051714,
    "33959-8": 3046279,
    "3094-0": 3013682,
    "58410-2": 3000963,
    "24323-8": 3006140,
    "24321-2": 3012095,
    # Procedures (CPT4 standard concept_ids)
    "71046": 4058335,
    "93000": 2313791,
    "93306": 2313827,
    "71275": 2211441,
    "70450": 2211327,
    "74177": 40756883,
    "93458": 40756950,
    "92928": 2313776,
    "31500": 2107168,
    "45378": 2109184,
    "43239": 2108985,
    "76770": 2211755,
    "93971": 2314042,
    "90935": 2313634,
    "44970": 2109100,
    "36430": 2108115,
    "94640": 2314084,
}


def _det_id(prefix: str, key: str) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}-{digest}"


def _det_uuid(key: str) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).digest()[:16]
    return str(uuid.UUID(bytes=digest, version=4))


def _det_int_id(key: str) -> int:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]
    return (int(digest, 16) % 900_000_000) + 100_000_000


def to_fhir_patient(
    patient_id: str,
    name: Optional[str] = None,
    birth_date: Optional[str] = None,
    gender: Optional[str] = None,
) -> Dict[str, Any]:
    """Serialize an HL7 FHIR R4 Patient resource."""
    res: Dict[str, Any] = {
        "resourceType": "Patient",
        "id": str(patient_id),
        "active": True,
    }
    if name:
        res["name"] = [{"text": name}]
    if gender:
        res["gender"] = gender
    if birth_date:
        res["birthDate"] = birth_date
    return res


def to_fhir_condition(
    patient_id: str,
    code: str,
    display: str,
    negated: bool = False,
    onset_date: Optional[str] = None,
    severity_display: Optional[str] = None,
    severity_code: Optional[str] = None,
    body_site_display: Optional[str] = None,
    body_site_code: Optional[str] = None,
    category_code: str = "encounter-diagnosis",
) -> Dict[str, Any]:
    """
    Serialize an HL7 FHIR R4 Condition resource.
    Respects FHIR R4 invariant con-3/con-4: clinicalStatus is omitted when verificationStatus is refuted.
    """
    ver_code = "refuted" if negated else "confirmed"
    res: Dict[str, Any] = {
        "resourceType": "Condition",
        "id": _det_id("cond", f"{patient_id}:{code}:{display}:{ver_code}"),
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/condition-category",
                        "code": category_code,
                    }
                ]
            }
        ],
        "verificationStatus": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                    "code": ver_code,
                }
            ]
        },
        "code": {
            "coding": [
                {
                    "system": "http://hl7.org/fhir/sid/icd-10-cm",
                    "code": code,
                    "display": display,
                }
            ],
            "text": display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if not negated:
        res["clinicalStatus"] = {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                    "code": "active",
                }
            ]
        }
    if onset_date:
        res["onsetDateTime"] = onset_date
    if severity_display and severity_code:
        res["severity"] = {
            "coding": [
                {
                    "system": "http://snomed.info/sct",
                    "code": severity_code,
                    "display": severity_display,
                }
            ]
        }
    if body_site_display and body_site_code:
        res["bodySite"] = [
            {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": body_site_code,
                        "display": body_site_display,
                    }
                ]
            }
        ]
    return res


def to_fhir_observation(
    patient_id: str,
    code: str,
    value: Optional[float] = None,
    unit: Optional[str] = None,
    display: Optional[str] = None,
    category: str = "laboratory",
    effective_date: Optional[str] = None,
    diastolic_value: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Serialize a spec-compliant HL7 FHIR R4 Observation resource (includes mandatory status='final').
    Supports multi-component blood pressure panels (LOINC 85354-9) as well as scalar measurements.
    """
    res: Dict[str, Any] = {
        "resourceType": "Observation",
        "id": _det_id("obs", f"{patient_id}:{code}:{value}:{unit}:{effective_date}"),
        "status": "final",
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                        "code": category,
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": "http://loinc.org",
                    "code": code,
                    **({"display": display} if display else {}),
                }
            ]
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if effective_date:
        res["effectiveDateTime"] = effective_date

    if diastolic_value is not None and value is not None:
        res["component"] = [
            {
                "code": {
                    "coding": [
                        {"system": "http://loinc.org", "code": "8480-6", "display": "Systolic blood pressure"}
                    ]
                },
                "valueQuantity": {
                    "value": value,
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]",
                },
            },
            {
                "code": {
                    "coding": [
                        {"system": "http://loinc.org", "code": "8462-4", "display": "Diastolic blood pressure"}
                    ]
                },
                "valueQuantity": {
                    "value": diastolic_value,
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]",
                },
            },
        ]
    elif value is not None:
        vq: Dict[str, Any] = {
            "value": value,
            "system": "http://unitsofmeasure.org",
        }
        if unit:
            vq["unit"] = unit
            vq["code"] = unit
        res["valueQuantity"] = vq
    return res


def to_fhir_medication_request(
    patient_id: str,
    code: str,
    display: str,
    dosage_text: Optional[str] = None,
    dose_value: Optional[float] = None,
    dose_unit: Optional[str] = None,
    route_display: Optional[str] = None,
    route_code: Optional[str] = None,
    frequency_display: Optional[str] = None,
    duration_display: Optional[str] = None,
    authored_on: Optional[str] = None,
) -> Dict[str, Any]:
    """Serialize an HL7 FHIR R4 MedicationRequest coded in RxNorm with optional dosageInstruction."""
    res: Dict[str, Any] = {
        "resourceType": "MedicationRequest",
        "id": _det_id("medreq", f"{patient_id}:{code}:{dosage_text}:{route_display}:{frequency_display}"),
        "status": "active",
        "intent": "order",
        "medicationCodeableConcept": {
            "coding": [
                {
                    "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                    "code": code,
                    "display": display,
                }
            ],
            "text": display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if authored_on:
        res["authoredOn"] = authored_on

    instr_parts = [p for p in [dosage_text, route_display, frequency_display, duration_display] if p]
    if instr_parts or dose_value is not None:
        di: Dict[str, Any] = {"text": " ".join(instr_parts) if instr_parts else display}
        if route_display and route_code:
            di["route"] = {
                "coding": [
                    {"system": "http://snomed.info/sct", "code": route_code, "display": route_display}
                ]
            }
        if dose_value is not None and dose_unit:
            di["doseAndRate"] = [
                {
                    "doseQuantity": {
                        "value": dose_value,
                        "unit": dose_unit,
                        "system": "http://unitsofmeasure.org",
                        "code": dose_unit,
                    }
                }
            ]
        res["dosageInstruction"] = [di]
    return res


def to_fhir_procedure(
    patient_id: str,
    code: str,
    display: str,
    performed_date: Optional[str] = None,
    status: str = "completed",
) -> Dict[str, Any]:
    """Serialize an HL7 FHIR R4 Procedure resource coded in CPT."""
    res: Dict[str, Any] = {
        "resourceType": "Procedure",
        "id": _det_id("proc", f"{patient_id}:{code}:{performed_date}"),
        "status": status,
        "code": {
            "coding": [
                {
                    "system": "http://www.ama-assn.org/go/cpt",
                    "code": code,
                    "display": display,
                }
            ],
            "text": display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if performed_date:
        res["performedDateTime"] = performed_date
    return res


def to_fhir_allergy_intolerance(
    patient_id: str,
    code: str,
    display: str,
    coding_system: str = CodingSystem.RXNORM.value,
    negated: bool = False,
) -> Dict[str, Any]:
    """Serialize an HL7 FHIR R4 AllergyIntolerance resource."""
    ver_code = "refuted" if negated else "confirmed"
    sys_url = FHIR_SYSTEM_URLS.get(coding_system, "http://snomed.info/sct")
    res: Dict[str, Any] = {
        "resourceType": "AllergyIntolerance",
        "id": _det_id("allergy", f"{patient_id}:{code}:{ver_code}"),
        "verificationStatus": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
                    "code": ver_code,
                }
            ]
        },
        "code": {
            "coding": [{"system": sys_url, "code": code, "display": display}],
            "text": display,
        },
        "patient": {"reference": f"Patient/{patient_id}"},
    }
    if not negated:
        res["clinicalStatus"] = {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical",
                    "code": "active",
                }
            ]
        }
    return res


def entity_to_fhir_resource(
    patient_id: str,
    entity: ExtractedEntity,
    encounter_date: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Convert an individual ExtractedEntity into its matching HL7 FHIR R4 resource."""
    etype = entity.entity_type
    if etype in (EntityType.DIAGNOSIS, EntityType.SYMPTOM):
        return to_fhir_condition(
            patient_id=patient_id,
            code=entity.code,
            display=entity.normalized_term,
            negated=entity.negated,
            onset_date=encounter_date,
        )
    if etype == EntityType.MEDICATION:
        if entity.negated:
            return None
        return to_fhir_medication_request(
            patient_id=patient_id,
            code=entity.code,
            display=entity.normalized_term,
            authored_on=encounter_date,
        )
    if etype == EntityType.VITAL_SIGN:
        dia = entity.metadata.get("diastolic")
        return to_fhir_observation(
            patient_id=patient_id,
            code=entity.code,
            value=entity.numeric_value,
            unit=entity.unit,
            display=entity.normalized_term,
            category="vital-signs",
            effective_date=encounter_date,
            diastolic_value=float(dia) if dia is not None else None,
        )
    if etype == EntityType.LAB_TEST:
        return to_fhir_observation(
            patient_id=patient_id,
            code=entity.code,
            value=entity.metadata.get("paired_value"),
            unit=entity.metadata.get("paired_unit"),
            display=entity.normalized_term,
            category="laboratory",
            effective_date=encounter_date,
        )
    if etype == EntityType.PROCEDURE:
        if entity.negated:
            return None
        return to_fhir_procedure(
            patient_id=patient_id,
            code=entity.code,
            display=entity.normalized_term,
            performed_date=encounter_date,
        )
    if etype == EntityType.ALLERGY:
        return to_fhir_allergy_intolerance(
            patient_id=patient_id,
            code=entity.code,
            display=entity.normalized_term,
            coding_system=entity.coding_system,
            negated=entity.negated,
        )
    return None


def to_fhir_bundle(
    patient_id: str,
    entities: Sequence[ExtractedEntity],
    doc_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Assemble a complete HL7 FHIR R4 Bundle (type='collection') from extracted clinical entities,
    linking adjacent medication dosages/routes/frequencies/durations and lab values.
    """
    meta = doc_metadata or {}
    sorted_ents = sorted(entities, key=lambda e: (e.start_char, -e.end_char))

    enc_dates = [e.normalized_term for e in sorted_ents if e.entity_type == EntityType.ENCOUNTER_DATE]
    encounter_date: Optional[str] = enc_dates[0] if enc_dates else meta.get("encounter_date")

    resources: List[Dict[str, Any]] = [
        to_fhir_patient(
            patient_id=patient_id,
            name=meta.get("patient_name"),
            birth_date=meta.get("birth_date"),
            gender=meta.get("gender"),
        )
    ]

    # Collect modifier indices so we can link them to nearby Medications / Conditions
    dosages = [e for e in sorted_ents if e.entity_type == EntityType.DOSAGE]
    routes = [e for e in sorted_ents if e.entity_type == EntityType.ROUTE]
    freqs = [e for e in sorted_ents if e.entity_type == EntityType.FREQUENCY]
    durations = [e for e in sorted_ents if e.entity_type == EntityType.DURATION]
    severities = [e for e in sorted_ents if e.entity_type == EntityType.CLINICAL_SEVERITY]
    sites = [e for e in sorted_ents if e.entity_type == EntityType.ANATOMICAL_SITE]

    consumed_ids: Set[str] = set()

    def _nearest_after(anchor: ExtractedEntity, pool: List[ExtractedEntity], max_dist: int = 55) -> Optional[ExtractedEntity]:
        for cand in pool:
            if cand.entity_id in consumed_ids:
                continue
            gap = cand.start_char - anchor.end_char
            if 0 <= gap <= max_dist:
                consumed_ids.add(cand.entity_id)
                return cand
        return None

    def _nearest_around(anchor: ExtractedEntity, pool: List[ExtractedEntity], max_dist: int = 35) -> Optional[ExtractedEntity]:
        for cand in pool:
            if cand.entity_id in consumed_ids:
                continue
            dist = min(abs(anchor.start_char - cand.end_char), abs(cand.start_char - anchor.end_char))
            if dist <= max_dist:
                consumed_ids.add(cand.entity_id)
                return cand
        return None

    for ent in sorted_ents:
        if ent.entity_type in (EntityType.DIAGNOSIS, EntityType.SYMPTOM):
            sev = _nearest_around(ent, severities, max_dist=30)
            site = _nearest_around(ent, sites, max_dist=35)
            resources.append(
                to_fhir_condition(
                    patient_id=patient_id,
                    code=ent.code,
                    display=ent.normalized_term,
                    negated=ent.negated,
                    onset_date=encounter_date,
                    severity_display=sev.normalized_term if sev else None,
                    severity_code=sev.code if sev else None,
                    body_site_display=site.normalized_term if site else None,
                    body_site_code=site.code if site else None,
                )
            )
        elif ent.entity_type == EntityType.MEDICATION:
            if ent.negated:
                continue
            d_ent = _nearest_after(ent, dosages, max_dist=30)
            r_ent = _nearest_after(ent, routes, max_dist=45)
            f_ent = _nearest_after(ent, freqs, max_dist=55)
            dur_ent = _nearest_after(ent, durations, max_dist=70)
            resources.append(
                to_fhir_medication_request(
                    patient_id=patient_id,
                    code=ent.code,
                    display=ent.normalized_term,
                    dosage_text=d_ent.text if d_ent else None,
                    dose_value=d_ent.numeric_value if d_ent else None,
                    dose_unit=d_ent.unit if d_ent else None,
                    route_display=r_ent.normalized_term if r_ent else None,
                    route_code=r_ent.code if r_ent else None,
                    frequency_display=f_ent.normalized_term if f_ent else None,
                    duration_display=dur_ent.text if dur_ent else None,
                    authored_on=encounter_date,
                )
            )
        elif ent.entity_type in (EntityType.VITAL_SIGN, EntityType.LAB_TEST, EntityType.PROCEDURE, EntityType.ALLERGY):
            res = entity_to_fhir_resource(patient_id, ent, encounter_date=encounter_date)
            if res is not None:
                resources.append(res)

    entries = [
        {
            "fullUrl": f"urn:uuid:{_det_uuid(res['resourceType'] + ':' + res['id'])}",
            "resource": res,
        }
        for res in resources
    ]

    bundle_key = "|".join(f"{r['resourceType']}/{r['id']}" for r in resources)
    return {
        "resourceType": "Bundle",
        "id": _det_id("bundle", f"{patient_id}:{bundle_key}"),
        "type": "collection",
        "total": len(entries),
        "entry": entries,
    }


def to_omop_condition_occurrence(
    person_id: int,
    concept_id: int,
    start_date: str,
    condition_source_value: Optional[str] = None,
    occurrence_id: int = 1,
) -> Dict[str, Any]:
    """Serialize a single OMOP CDM v5.4 condition_occurrence row (backward-compatible)."""
    row: Dict[str, Any] = {
        "condition_occurrence_id": occurrence_id,
        "person_id": person_id,
        "condition_concept_id": concept_id,
        "condition_start_date": start_date,
        "condition_type_concept_id": 32020,  # EHR encounter diagnosis
    }
    if condition_source_value is not None:
        row["condition_source_value"] = condition_source_value
    return row


def to_omop_cdm_tables(
    person_id: int,
    entities: Sequence[ExtractedEntity],
    default_date: str = "2025-01-15",
    note_id: int = 1,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Serialize extracted clinical entities into OMOP CDM v5.4 standardized clinical and NLP tables:
        - condition_occurrence
        - drug_exposure
        - measurement
        - procedure_occurrence
        - observation
        - note_nlp
    """
    sorted_ents = sorted(entities, key=lambda e: (e.start_char, -e.end_char))
    enc_dates = [e.normalized_term for e in sorted_ents if e.entity_type == EntityType.ENCOUNTER_DATE]
    event_date = enc_dates[0] if enc_dates else default_date

    tables: Dict[str, List[Dict[str, Any]]] = {
        "condition_occurrence": [],
        "drug_exposure": [],
        "measurement": [],
        "procedure_occurrence": [],
        "observation": [],
        "note_nlp": [],
    }

    for idx, ent in enumerate(sorted_ents, start=1):
        concept_id = OMOP_CONCEPT_MAP.get(ent.code, 0)
        row_key = f"{person_id}:{note_id}:{idx}:{ent.entity_id}"

        # Every extracted span is recorded in OMOP note_nlp for full provenance
        tables["note_nlp"].append(
            {
                "note_nlp_id": _det_int_id(f"nlp:{row_key}"),
                "note_id": note_id,
                "snippet": ent.text,
                "offset": f"{ent.start_char}-{ent.end_char}",
                "lexical_variant": ent.text,
                "note_nlp_concept_id": concept_id,
                "nlp_system": "DocForge-v1.0",
                "nlp_date": event_date,
                "term_exists": "N" if ent.negated else "Y",
                "term_modifiers": f"tier={ent.extractor_tier.value};conf={ent.calibrated_confidence:.3f}",
            }
        )

        # Negated clinical events are logged in note_nlp with term_exists='N', not active clinical event rows
        if ent.negated:
            continue

        if ent.entity_type in (EntityType.DIAGNOSIS, EntityType.SYMPTOM):
            tables["condition_occurrence"].append(
                to_omop_condition_occurrence(
                    person_id=person_id,
                    concept_id=concept_id,
                    start_date=event_date,
                    condition_source_value=ent.code,
                    occurrence_id=_det_int_id(f"cond:{row_key}"),
                )
            )
        elif ent.entity_type == EntityType.MEDICATION:
            tables["drug_exposure"].append(
                {
                    "drug_exposure_id": _det_int_id(f"drug:{row_key}"),
                    "person_id": person_id,
                    "drug_concept_id": concept_id,
                    "drug_exposure_start_date": event_date,
                    "drug_type_concept_id": 32817,  # EHR
                    "drug_source_value": ent.code,
                }
            )
        elif ent.entity_type in (EntityType.VITAL_SIGN, EntityType.LAB_TEST):
            val_num = ent.numeric_value if ent.numeric_value is not None else ent.metadata.get("paired_value")
            unit_src = ent.unit if ent.unit is not None else ent.metadata.get("paired_unit")
            tables["measurement"].append(
                {
                    "measurement_id": _det_int_id(f"meas:{row_key}"),
                    "person_id": person_id,
                    "measurement_concept_id": concept_id,
                    "measurement_date": event_date,
                    "measurement_type_concept_id": 32817,
                    "value_as_number": val_num,
                    "unit_source_value": unit_src,
                    "measurement_source_value": ent.code,
                }
            )
        elif ent.entity_type == EntityType.PROCEDURE:
            tables["procedure_occurrence"].append(
                {
                    "procedure_occurrence_id": _det_int_id(f"proc:{row_key}"),
                    "person_id": person_id,
                    "procedure_concept_id": concept_id,
                    "procedure_date": event_date,
                    "procedure_type_concept_id": 32817,
                    "procedure_source_value": ent.code,
                }
            )
        elif ent.entity_type == EntityType.ALLERGY:
            tables["observation"].append(
                {
                    "observation_id": _det_int_id(f"obs:{row_key}"),
                    "person_id": person_id,
                    "observation_concept_id": 439224,  # Allergy to substance
                    "observation_date": event_date,
                    "observation_type_concept_id": 32817,
                    "value_as_concept_id": concept_id,
                    "value_as_string": ent.normalized_term,
                    "observation_source_value": ent.code,
                }
            )

    return tables
