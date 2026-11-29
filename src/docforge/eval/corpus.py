"""
Annotated Clinical Benchmark Corpus for DocForge Evaluation.

Contains 30 realistic clinical documents (discharge summaries, ED notes, specialty consults,
HL7v2 messages, and C-CDA XML snippets) annotated across all 15 clinical entity types,
including negated clinical findings, OCR/spelling typos, colloquial descriptions, and
genuinely challenging rare/implicit clinical expressions.
"""
from dataclasses import dataclass
from typing import List, Tuple

from docforge.models.spec import EntityType

# Gold tuple: (EntityType, canonical_code, negated)
GoldAnnotation = Tuple[EntityType, str, bool]


@dataclass(frozen=True)
class BenchmarkDocument:
    doc_id: str
    title: str
    text: str
    gold_entities: List[GoldAnnotation]


BENCHMARK_CORPUS: List[BenchmarkDocument] = [
    BenchmarkDocument(
        doc_id="bench-01",
        title="Endocrinology Outpatient Follow-Up",
        text=(
            "Encounter Date: 2025-01-14. Patient with uncontrolled type 2 diabetes mellitus and essential hypertension. "
            "BP 144/88 mmHg, HR 78 bpm, BMI 31.2 kg/m2. Labs: HbA1c 8.4%, Creatinine 1.1 mg/dL. "
            "Continue metformin 1000 mg PO BID and start empagliflozin 10 mg PO daily. "
            "Denies chest pain or shortness of breath."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-01-14", False),
            (EntityType.CLINICAL_SEVERITY, "243866009", False),
            (EntityType.DIAGNOSIS, "E11.9", False),
            (EntityType.DIAGNOSIS, "I10", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.VITAL_SIGN, "39156-5", False),
            (EntityType.LAB_TEST, "4548-4", False),
            (EntityType.LAB_VALUE, "%", False),
            (EntityType.LAB_TEST, "2160-0", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.MEDICATION, "6809", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.MEDICATION, "1545653", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.SYMPTOM, "R07.9", True),
            (EntityType.SYMPTOM, "R06.02", True),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-02",
        title="Emergency Department Asthma Exacerbation",
        text=(
            "Seen on 01/18/2025 for acute asthma exacerbation with severe wheezing and shortness of breath. "
            "SpO2 91%, RR 24 breaths/min, Temp 98.8 F. Allergies: Penicillin, aspirin. "
            "Administered albuterol 2.5 mg nebulized q4h and methylprednisolone 40 mg IV once daily for 5 days. "
            "Portable chest radiograph showed clear bilateral lungs; no evidence of pneumonia."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-01-18", False),
            (EntityType.DIAGNOSIS, "J45.901", False),
            (EntityType.CLINICAL_SEVERITY, "24484000", False),
            (EntityType.SYMPTOM, "R06.2", False),
            (EntityType.SYMPTOM, "R06.02", False),
            (EntityType.VITAL_SIGN, "59408-5", False),
            (EntityType.VITAL_SIGN, "9279-1", False),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.ALLERGY, "7980", False),
            (EntityType.ALLERGY, "1191", False),
            (EntityType.MEDICATION, "435", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "447694001", False),
            (EntityType.FREQUENCY, "225756002", False),
            (EntityType.MEDICATION, "6902", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.DURATION, "d", False),
            (EntityType.PROCEDURE, "71046", False),
            (EntityType.ANATOMICAL_SITE, "39607008", False),
            (EntityType.DIAGNOSIS, "J18.9", True),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-03",
        title="Cardiology Consult - NSTEMI & PCI",
        text=(
            "Consult Date: January 22, 2025. Patient admitted with NSTEMI and severe substernal chest pain "
            "radiating to the left arm with diaphoresis. BP 156/94 mmHg, HR 96 bpm. Troponin I 0.42 ng/mL, LDL 148 mg/dL. "
            "12-lead ECG performed, followed by cardiac catheterization and percutaneous coronary intervention "
            "of the left anterior descending artery. Started clopidogrel 75 mg PO daily and atorvastatin 80 mg PO QHS."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-01-22", False),
            (EntityType.DIAGNOSIS, "I21.4", False),
            (EntityType.CLINICAL_SEVERITY, "24484000", False),
            (EntityType.ANATOMICAL_SITE, "264256005", False),
            (EntityType.SYMPTOM, "R07.9", False),
            (EntityType.ANATOMICAL_SITE, "368208006", False),
            (EntityType.SYMPTOM, "R61", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.LAB_TEST, "10839-9", False),
            (EntityType.LAB_VALUE, "ng/mL", False),
            (EntityType.LAB_TEST, "13457-7", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.PROCEDURE, "93000", False),
            (EntityType.PROCEDURE, "93458", False),
            (EntityType.PROCEDURE, "92928", False),
            (EntityType.ANATOMICAL_SITE, "59438005", False),
            (EntityType.MEDICATION, "32968", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.MEDICATION, "83367", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "307443006", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-04",
        title="Decompensated Heart Failure Discharge Summary",
        text=(
            "Discharge Date: 2025-02-03. Admitted for decompensated heart failure with orthopnea and "
            "swelling in both legs. BNP 980 pg/mL, Potassium 4.1 mmol/L, Creatinine 1.5 mg/dL. "
            "Transthoracic echocardiogram evaluated left ventricle function. "
            "Treated with furosemide 40 mg IV BID, then transitioned to carvedilol 12.5 mg PO BID."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-03", False),
            (EntityType.CLINICAL_SEVERITY, "260993007", False),
            (EntityType.DIAGNOSIS, "I50.9", False),
            (EntityType.SYMPTOM, "R06.01", False),
            (EntityType.SYMPTOM, "R60.0", False),
            (EntityType.LAB_TEST, "30934-4", False),
            (EntityType.LAB_VALUE, "pg/mL", False),
            (EntityType.LAB_TEST, "2823-3", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.LAB_TEST, "2160-0", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.PROCEDURE, "93306", False),
            (EntityType.ANATOMICAL_SITE, "87878005", False),
            (EntityType.MEDICATION, "4603", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.MEDICATION, "20352", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-05",
        title="Infectious Disease - Community-Acquired Pneumonia",
        text=(
            "Date: 2025-02-10. Presents with fever, chills, and productive cough. "
            "Temp 102.1 F, HR 108 bpm, SpO2 93%. WBC 15.6 K/uL, Procalcitonin 1.4 ng/mL, Lactate 2.1 mmol/L. "
            "Chest x-ray confirmed lung infiltrate in the right lower lobe. Blood cultures drawn. "
            "Started ceftriaxone 1 g IV q24h and azithromycin 500 mg PO daily for 5 days."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-10", False),
            (EntityType.SYMPTOM, "R50.9", False),
            (EntityType.SYMPTOM, "R68.83", False),
            (EntityType.SYMPTOM, "R05.9", False),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.VITAL_SIGN, "59408-5", False),
            (EntityType.LAB_TEST, "6690-2", False),
            (EntityType.LAB_VALUE, "K/uL", False),
            (EntityType.LAB_TEST, "33959-8", False),
            (EntityType.LAB_VALUE, "ng/mL", False),
            (EntityType.LAB_TEST, "2524-7", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.PROCEDURE, "71046", False),
            (EntityType.DIAGNOSIS, "J18.9", False),
            (EntityType.ANATOMICAL_SITE, "266005", False),
            (EntityType.LAB_TEST, "600-7", False),
            (EntityType.MEDICATION, "2193", False),
            (EntityType.DOSAGE, "g", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.FREQUENCY, "396125000", False),
            (EntityType.MEDICATION, "18631", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.DURATION, "d", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-06",
        title="HL7v2 Inpatient Admission Feed",
        text=(
            "MSH|^~\\&|EPIC|MEMORIAL|DOCFORGE|PROD|202502140930||ADT^A01|MSG001|P|2.5\n"
            "PID|1||PAT-9021||DOE^JANE||19620519|F\n"
            "PV1|1|I|ICU|||||||||||||||||||||||||||||||||||||||||20250214\n"
            "DG1|1|I10|A41.9^Sepsis^I10||20250214\n"
            "DG1|2|I10|N39.0^Urinary tract infection^I10||20250214\n"
            "OBX|1|NM|2524-7^Lactate^LN||3.4|mmol/L\n"
            "OBX|2|NM|6690-2^WBC^LN||18.2|K/uL\n"
            "AL1|1|DA|10180^Sulfonamides\n"
            "RXA|0|1|20250214|20250214|8339^Piperacillin-tazobactam|4.5|g||IV"
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-14", False),
            (EntityType.DIAGNOSIS, "A41.9", False),
            (EntityType.DIAGNOSIS, "N39.0", False),
            (EntityType.LAB_TEST, "2524-7", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.LAB_TEST, "6690-2", False),
            (EntityType.LAB_VALUE, "K/uL", False),
            (EntityType.ALLERGY, "10180", False),
            (EntityType.MEDICATION, "8339", False),
            (EntityType.DOSAGE, "g", False),
            (EntityType.ROUTE, "47625008", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-07",
        title="C-CDA Continuity of Care Snippet",
        text=(
            "<ClinicalDocument>"
            "<effectiveTime value='20250219'/>"
            "<component><section>"
            "<text>Patient has atrial fibrillation and hypothyroidism. INR 2.4, TSH 3.1 mIU/L. "
            "Taking warfarin 5 mg oral daily and levothyroxine 75 mcg PO every morning. "
            "Allergy: shellfish.</text>"
            "</section></component>"
            "</ClinicalDocument>"
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-19", False),
            (EntityType.DIAGNOSIS, "I48.91", False),
            (EntityType.DIAGNOSIS, "E03.9", False),
            (EntityType.LAB_TEST, "6301-6", False),
            (EntityType.LAB_VALUE, "{INR}", False),
            (EntityType.LAB_TEST, "3016-3", False),
            (EntityType.LAB_VALUE, "mIU/L", False),
            (EntityType.MEDICATION, "11289", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.MEDICATION, "10582", False),
            (EntityType.DOSAGE, "mcg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.ALLERGY, "735029006", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-08",
        title="Vascular Medicine - DVT & PE Rule-Out",
        text=(
            "Encounter Date: 2025-02-21. Patient presents with swelling and pain in the left calf. "
            "D-dimer 1.9 ug/mL. Venous duplex ultrasound confirmed acute deep vein thrombosis. "
            "CT pulmonary angiogram ruled out pulmonary embolism; denies hemoptysis or chest tightness. "
            "Initiated apixaban 10 mg PO BID for 7 days."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-21", False),
            (EntityType.ANATOMICAL_SITE, "53840002", False),
            (EntityType.LAB_TEST, "48065-7", False),
            (EntityType.LAB_VALUE, "ug/mL", False),
            (EntityType.PROCEDURE, "93971", False),
            (EntityType.CLINICAL_SEVERITY, "373933003", False),
            (EntityType.DIAGNOSIS, "I82.409", False),
            (EntityType.PROCEDURE, "71275", False),
            (EntityType.DIAGNOSIS, "I26.99", True),
            (EntityType.SYMPTOM, "R04.2", True),
            (EntityType.SYMPTOM, "R07.9", True),
            (EntityType.MEDICATION, "1364430", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.DURATION, "d", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-09",
        title="Nephrology Consult - CKD & AKI",
        text=(
            "Date: 2025-02-25. History of chronic kidney disease stage 3 presenting with worsening renal function "
            "and generalized weakness. Serum Creatinine 2.9 mg/dL, eGFR 22 mL/min/1.73m2, BUN 48 mg/dL, Potassium 5.6 mmol/L. "
            "Renal ultrasound showed no hydronephrosis. Allergic to iodinated contrast. "
            "Held lisinopril and scheduled hemodialysis."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-02-25", False),
            (EntityType.DIAGNOSIS, "N18.30", False),
            (EntityType.DIAGNOSIS, "N17.9", False),
            (EntityType.SYMPTOM, "R53.83", False),
            (EntityType.LAB_TEST, "2160-0", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.LAB_TEST, "33914-3", False),
            (EntityType.LAB_VALUE, "mL/min/1.73m2", False),
            (EntityType.LAB_TEST, "3094-0", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.LAB_TEST, "2823-3", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.PROCEDURE, "76770", False),
            # Include rare unmapped finding 'hydronephrosis' (N13.30) in gold to test realistic recall limits!
            (EntityType.DIAGNOSIS, "N13.30", True),
            (EntityType.ALLERGY, "408589003", False),
            (EntityType.MEDICATION, "29046", False),
            (EntityType.PROCEDURE, "90935", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-10",
        title="OCR Noisy Discharge Note with Typos",
        text=(
            "Date: 2025-03-01. Scanned clinic summary: patient with essential hypertensn and hyperlipdemia. "
            "BP 138/84 mmHg. Continues metformn 500 mg PO BID and atorvastatn 40 mg PO daily. "
            "Recent echocardiogrm was unremarkable. Patient reports mild dizziness and heart racing."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-01", False),
            (EntityType.DIAGNOSIS, "I10", False),
            (EntityType.DIAGNOSIS, "E78.5", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.MEDICATION, "6809", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.MEDICATION, "83367", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.PROCEDURE, "93306", False),
            (EntityType.CLINICAL_SEVERITY, "255604002", False),
            (EntityType.SYMPTOM, "R42", False),
            (EntityType.SYMPTOM, "R00.2", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-11",
        title="Gastroenterology - Upper GI Bleed & Anemia",
        text=(
            "Encounter Date: 2025-03-04. Presents with severe epigastric pain in the epigastric region, "
            "nausea, vomiting, and fatigue. Hemoglobin 7.2 g/dL, Hematocrit 22.1%, Platelets 210 K/uL. "
            "Diagnosed with iron deficiency anemia and gastroesophageal reflux disease. "
            "Received packed rbc transfusion and underwent upper endoscopy. "
            "Started pantoprazole 40 mg IV BID."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-04", False),
            (EntityType.CLINICAL_SEVERITY, "24484000", False),
            (EntityType.SYMPTOM, "R10.9", False),
            (EntityType.ANATOMICAL_SITE, "27947004", False),
            (EntityType.SYMPTOM, "R11.0", False),
            (EntityType.SYMPTOM, "R11.10", False),
            (EntityType.SYMPTOM, "R53.83", False),
            (EntityType.LAB_TEST, "718-7", False),
            (EntityType.LAB_VALUE, "g/dL", False),
            (EntityType.LAB_TEST, "4544-3", False),
            (EntityType.LAB_VALUE, "%", False),
            (EntityType.LAB_TEST, "777-3", False),
            (EntityType.LAB_VALUE, "K/uL", False),
            (EntityType.DIAGNOSIS, "D50.9", False),
            (EntityType.DIAGNOSIS, "K21.9", False),
            (EntityType.PROCEDURE, "36430", False),
            (EntityType.PROCEDURE, "43239", False),
            (EntityType.MEDICATION, "40790", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.FREQUENCY, "229797004", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-12",
        title="Neurology Stroke Alert",
        text=(
            "Date: 2025-03-07. Emergency stroke alert for suspected ischemic stroke after sudden syncope and headache. "
            "BP 178/98 mmHg, HR 84 bpm, Glucose 132 mg/dL. Non-contrast head CT showed no intracranial hemorrhage. "
            "Allergies: latex, codeine. Started aspirin 325 mg PO daily and rosuvastatin 20 mg PO QHS."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-07", False),
            (EntityType.DIAGNOSIS, "I63.9", False),
            (EntityType.SYMPTOM, "R55", False),
            (EntityType.SYMPTOM, "R51.9", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.LAB_TEST, "2345-7", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.PROCEDURE, "70450", False),
            # Challenging OOV diagnosis 'intracranial hemorrhage' (I62.9) in gold
            (EntityType.DIAGNOSIS, "I62.9", True),
            (EntityType.ALLERGY, "111088007", False),
            (EntityType.ALLERGY, "2670", False),
            (EntityType.MEDICATION, "1191", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.MEDICATION, "301542", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "307443006", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-13",
        title="General Surgery - Acute Appendicitis",
        text=(
            "Date: 03/10/2025. Patient presents with acute abdominal pain localized to the right lower quadrant, "
            "fever, and stomach upset. Temp 100.9 F, WBC 14.8 K/uL. CT abdomen and pelvis confirmed acute appendicitis. "
            "Underwent uncomplicated laparoscopic appendectomy. Given acetaminophen 650 mg PO q6h PRN."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-10", False),
            (EntityType.CLINICAL_SEVERITY, "373933003", False),
            (EntityType.SYMPTOM, "R10.9", False),
            (EntityType.ANATOMICAL_SITE, "48544008", False),
            (EntityType.SYMPTOM, "R50.9", False),
            (EntityType.SYMPTOM, "R11.0", False),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.LAB_TEST, "6690-2", False),
            (EntityType.LAB_VALUE, "K/uL", False),
            (EntityType.PROCEDURE, "74177", False),
            (EntityType.DIAGNOSIS, "K35.80", False),
            (EntityType.PROCEDURE, "44970", False),
            (EntityType.MEDICATION, "161", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "307468000", False),
            (EntityType.FREQUENCY, "225761000", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-14",
        title="Pulmonology COPD & Sleep Clinic",
        text=(
            "Date: 2025-03-12. Patient with COPD exacerbation and obstructive sleep apnea reports trouble catching breath "
            "and chronic cough, without fever or chest pain. SpO2 89%, RR 22 /min. Arterial blood gas obtained. "
            "Treated with ipratropium nebulizer therapy and prednisone 40 mg PO daily x 5 days."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-12", False),
            (EntityType.DIAGNOSIS, "J44.1", False),
            (EntityType.DIAGNOSIS, "G47.33", False),
            (EntityType.SYMPTOM, "R06.02", False),
            (EntityType.CLINICAL_SEVERITY, "90734009", False),
            (EntityType.SYMPTOM, "R05.9", False),
            (EntityType.SYMPTOM, "R50.9", True),
            (EntityType.SYMPTOM, "R07.9", True),
            (EntityType.VITAL_SIGN, "59408-5", False),
            (EntityType.VITAL_SIGN, "9279-1", False),
            (EntityType.LAB_TEST, "24336-0", False),
            (EntityType.MEDICATION, "7213", False),
            (EntityType.PROCEDURE, "94640", False),
            (EntityType.MEDICATION, "8640", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.DURATION, "d", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-15",
        title="ICU Diabetic Ketoacidosis & Intubation",
        text=(
            "Encounter Date: 2025-03-15. Critical admission for diabetic ketoacidosis and severe sepsis. "
            "Glucose 486 mg/dL, Potassium 5.1 mmol/L, Sodium 131 mmol/L, Lactate 4.2 mmol/L. "
            "Required endotracheal intubation, insulin lispro 10 units IV, and norepinephrine infusion. "
            "Vancomycin 1000 mg IV q12h started."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-15", False),
            (EntityType.CLINICAL_SEVERITY, "399166001", False),
            (EntityType.DIAGNOSIS, "E11.10", False),
            (EntityType.DIAGNOSIS, "A41.9", False),
            (EntityType.LAB_TEST, "2345-7", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.LAB_TEST, "2823-3", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.LAB_TEST, "2951-2", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.LAB_TEST, "2524-7", False),
            (EntityType.LAB_VALUE, "mmol/L", False),
            (EntityType.PROCEDURE, "31500", False),
            (EntityType.MEDICATION, "86009", False),
            (EntityType.DOSAGE, "units", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.MEDICATION, "7512", False),
            (EntityType.MEDICATION, "11124", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "47625008", False),
            (EntityType.FREQUENCY, "307470009", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-16",
        title="Primary Care Telehealth Triage (Colloquial)",
        text=(
            "Date: 2025-03-18. Patient states blood sugars running high at home and complains of chronic heartburn "
            "and low blood counts noted on outside labs. Also asks to refill water pill and blood thinner. "
            "Ordered CBC, CMP, and lipid panel. Allergy to peanuts."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-18", False),
            (EntityType.DIAGNOSIS, "E11.9", False),
            (EntityType.DIAGNOSIS, "K21.9", False),
            (EntityType.DIAGNOSIS, "D64.9", False),
            (EntityType.MEDICATION, "4603", False),
            (EntityType.MEDICATION, "1364430", False),
            (EntityType.LAB_TEST, "58410-2", False),
            (EntityType.LAB_TEST, "24323-8", False),
            (EntityType.LAB_TEST, "24331-1", False),
            (EntityType.ALLERGY, "762952008", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-17",
        title="Urology / Primary Care UTI Visit",
        text=(
            "Date: 2025-03-20. Presents with dysuria and mild fever; denies vomiting or syncope. "
            "Temp 100.4 F, HR 88 bpm. Urinalysis and urine culture collected; diagnosed with urinary tract infection. "
            "Allergies: cephalosporins. Prescribed ciprofloxacin 500 mg oral BID for 7 days."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-20", False),
            (EntityType.SYMPTOM, "R30.0", False),
            (EntityType.CLINICAL_SEVERITY, "255604002", False),
            (EntityType.SYMPTOM, "R50.9", False),
            (EntityType.SYMPTOM, "R11.10", True),
            (EntityType.SYMPTOM, "R55", True),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.LAB_TEST, "24356-8", False),
            (EntityType.LAB_TEST, "630-4", False),
            (EntityType.DIAGNOSIS, "N39.0", False),
            (EntityType.ALLERGY, "2191", False),
            (EntityType.MEDICATION, "2551", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.DURATION, "d", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-18",
        title="Dermatology / Hospitalist Cellulitis Note",
        text=(
            "Encounter Date: 2025-03-22. Moderate cellulitis of the right calf with peripheral edema. "
            "No history of deep vein thrombosis. BP 126/78 mmHg, Temp 99.4 F. "
            "Prescribed amoxicillin 500 mg by mouth TID for 10 days and enoxaparin 40 mg subcutaneous daily."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-22", False),
            (EntityType.CLINICAL_SEVERITY, "6736007", False),
            (EntityType.DIAGNOSIS, "L03.90", False),
            (EntityType.ANATOMICAL_SITE, "53840002", False),
            (EntityType.SYMPTOM, "R60.0", False),
            (EntityType.DIAGNOSIS, "I82.409", True),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.MEDICATION, "723", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229798009", False),
            (EntityType.DURATION, "d", False),
            (EntityType.MEDICATION, "67108", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "34206005", False),
            (EntityType.FREQUENCY, "229799001", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-19",
        title="Outpatient Cardiology Stable Angina & CAD",
        text=(
            "Date: 2025-03-24. Follow-up for coronary artery disease and systolic heart failure. "
            "Reports occasional chest pressure and palpitations, relieved by nitroglycerin 0.4 mg sublingual PRN. "
            "Continues metoprolol 50 mg PO BID and amlodipine 5 mg PO daily. BP 122/74 mmHg, HR 64 bpm."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-24", False),
            (EntityType.DIAGNOSIS, "I25.10", False),
            (EntityType.DIAGNOSIS, "I50.20", False),
            (EntityType.SYMPTOM, "R07.9", False),
            (EntityType.SYMPTOM, "R00.2", False),
            (EntityType.MEDICATION, "4917", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "37839007", False),
            (EntityType.FREQUENCY, "225761000", False),
            (EntityType.MEDICATION, "6918", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229797004", False),
            (EntityType.MEDICATION, "17767", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-20",
        title="Behavioral Health & Preventive Screening",
        text=(
            "Date: 2025-03-26. Patient with major depressive disorder and type 2 diabetes. "
            "HbA1c 7.1%, Glucose 118 mg/dL. Continues sertraline 100 mg PO daily and insulin glargine 20 units SC at bedtime. "
            "Scheduled routine diagnostic colonoscopy next month. Denies headache or dizziness."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-26", False),
            (EntityType.DIAGNOSIS, "F32.9", False),
            (EntityType.DIAGNOSIS, "E11.9", False),
            (EntityType.LAB_TEST, "4548-4", False),
            (EntityType.LAB_VALUE, "%", False),
            (EntityType.LAB_TEST, "2345-7", False),
            (EntityType.LAB_VALUE, "mg/dL", False),
            (EntityType.MEDICATION, "36437", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.MEDICATION, "274783", False),
            (EntityType.DOSAGE, "units", False),
            (EntityType.ROUTE, "34206005", False),
            (EntityType.FREQUENCY, "307443006", False),
            (EntityType.PROCEDURE, "45378", False),
            (EntityType.SYMPTOM, "R51.9", True),
            (EntityType.SYMPTOM, "R42", True),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-21",
        title="HL7v2 Cardiology Clinic Observation Message",
        text=(
            "MSH|^~\\&|CARDIO|CLINIC|DOCFORGE|PROD|202503281100||ORU^R01|MSG021|P|2.5\n"
            "PID|1||PAT-4410||SMITH^ROBERT||19551102|M\n"
            "PV1|1|O|CARD|||||||||||||||||||||||||||||||||||||||||20250328\n"
            "DG1|1|I10|I48.91^Atrial fibrillation^I10||20250328\n"
            "OBX|1|NM|8867-4^HR^LN||92|bpm\n"
            "OBX|2|NM|30934-4^BNP^LN||410|pg/mL\n"
            "PR1|1||93000^Electrocardiogram\n"
            "RXA|0|1|20250328|20250328|1364430^Apixaban|5|mg||PO"
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-28", False),
            (EntityType.DIAGNOSIS, "I48.91", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.LAB_TEST, "30934-4", False),
            (EntityType.LAB_VALUE, "pg/mL", False),
            (EntityType.PROCEDURE, "93000", False),
            (EntityType.MEDICATION, "1364430", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-22",
        title="Ambiguous Emergency Triage Note (Uncertain Framing)",
        text=(
            "Date: 2025-03-29. Patient brought in after fainting spell with irregular heartbeat and borderline low SpO2 92%. "
            "Suspected pneumonia in bilateral lower lobes versus mild heart failure. "
            "Ordered basic metabolic panel and chest x-ray. Started omeprazole 20 mg oral daily."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-29", False),
            (EntityType.SYMPTOM, "R55", False),
            (EntityType.DIAGNOSIS, "I48.91", False),
            (EntityType.VITAL_SIGN, "59408-5", False),
            (EntityType.DIAGNOSIS, "J18.9", False),
            (EntityType.ANATOMICAL_SITE, "41224006", False),
            (EntityType.CLINICAL_SEVERITY, "255604002", False),
            (EntityType.DIAGNOSIS, "I50.9", False),
            (EntityType.LAB_TEST, "24321-2", False),
            (EntityType.PROCEDURE, "71046", False),
            (EntityType.MEDICATION, "7646", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-23",
        title="Complex Rheumatology / Rare Syndrome Edge Case",
        text=(
            "Date: 2025-03-30. History of Raynaud phenomenon and Sjögren syndrome with mild fatigue and arthralgias. "
            "BP 118/72 mmHg, HR 70 bpm, Hemoglobin 12.6 g/dL. "
            "Continues prednisone 5 mg PO daily; denies fever, cough, or wheezing."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-03-30", False),
            # Rare rheumatology codes included in gold to test realistic OOV false-negative bounds
            (EntityType.DIAGNOSIS, "I73.00", False),
            (EntityType.DIAGNOSIS, "M35.00", False),
            (EntityType.CLINICAL_SEVERITY, "255604002", False),
            (EntityType.SYMPTOM, "R53.83", False),
            (EntityType.SYMPTOM, "M25.50", False),
            (EntityType.VITAL_SIGN, "85354-9", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.LAB_TEST, "718-7", False),
            (EntityType.LAB_VALUE, "g/dL", False),
            (EntityType.MEDICATION, "8640", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "229799001", False),
            (EntityType.SYMPTOM, "R50.9", True),
            (EntityType.SYMPTOM, "R05.9", True),
            (EntityType.SYMPTOM, "R06.2", True),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-24",
        title="Hepatobiliary Clinic Consult",
        text=(
            "Date: 2025-04-01. Right upper quadrant abdominal pain with nausea after meals; "
            "suspected cholelithiasis and biliary colic. Temp 98.4 F, WBC 8.2 K/uL. "
            "Allergy: penicillin. Given acetaminophen 500 mg PO q8h PRN."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-04-01", False),
            (EntityType.ANATOMICAL_SITE, "50519007", False),
            (EntityType.SYMPTOM, "R10.9", False),
            (EntityType.SYMPTOM, "R11.0", False),
            # Unmapped hepatobiliary diagnoses in gold for realistic recall assessment
            (EntityType.DIAGNOSIS, "K80.20", False),
            (EntityType.VITAL_SIGN, "8310-5", False),
            (EntityType.LAB_TEST, "6690-2", False),
            (EntityType.LAB_VALUE, "K/uL", False),
            (EntityType.ALLERGY, "7980", False),
            (EntityType.MEDICATION, "161", False),
            (EntityType.DOSAGE, "mg", False),
            (EntityType.ROUTE, "26643006", False),
            (EntityType.FREQUENCY, "307469008", False),
            (EntityType.FREQUENCY, "225761000", False),
        ],
    ),
    BenchmarkDocument(
        doc_id="bench-25",
        title="Post-Operative Anticoagulation & Pulmonary Note",
        text=(
            "Encounter Date: 2025-04-03. Post-op day 2 status: mild winded on exertion, left lower lobe atelectasis "
            "versus probable pneumonia. SpO2 94%, RR 18 /min, HR 86 bpm. "
            "Administered heparin 5000 units subcutaneous q8h for 7 days."
        ),
        gold_entities=[
            (EntityType.ENCOUNTER_DATE, "2025-04-03", False),
            (EntityType.CLINICAL_SEVERITY, "255604002", False),
            (EntityType.SYMPTOM, "R06.02", False),
            (EntityType.ANATOMICAL_SITE, "90572001", False),
            (EntityType.DIAGNOSIS, "J98.11", False),
            (EntityType.DIAGNOSIS, "J18.9", False),
            (EntityType.VITAL_SIGN, "59408-5", False),
            (EntityType.VITAL_SIGN, "9279-1", False),
            (EntityType.VITAL_SIGN, "8867-4", False),
            (EntityType.MEDICATION, "5224", False),
            (EntityType.DOSAGE, "units", False),
            (EntityType.ROUTE, "34206005", False),
            (EntityType.FREQUENCY, "307469008", False),
            (EntityType.DURATION, "d", False),
        ],
    ),
]
