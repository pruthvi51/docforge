"""
Tier-2 RapidFuzz Clinical Ontology Matcher.

Maps clinical diagnoses, symptoms, medications, allergies, procedures, standalone lab tests,
and anatomical sites into standard ICD-10-CM, RxNorm, LOINC, CPT, and SNOMED-CT codes using
exact lexicon lookup paired with sliding-window RapidFuzz fuzzy span resolution.
"""
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rapidfuzz import fuzz, process

from docforge.extractors.regex_extractor import make_entity_id
from docforge.models.spec import (
    CodingSystem,
    EntityType,
    ExtractedEntity,
    ExtractorTier,
)

# Canonical clinical ontology dictionary (backward-compatible top-level export + rich coverage)
CLINICAL_ONTOLOGY: Dict[str, Dict[str, Any]] = {
    # --- DIAGNOSIS (ICD-10-CM) ---
    "type 2 diabetes": {"code": "E11.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Type 2 diabetes mellitus"},
    "diabetic ketoacidosis": {"code": "E11.10", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Type 2 diabetes mellitus with ketoacidosis"},
    "essential hypertension": {"code": "I10", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Essential (primary) hypertension"},
    "asthma": {"code": "J45.909", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Unspecified asthma, uncomplicated"},
    "acute asthma exacerbation": {"code": "J45.901", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Unspecified asthma with (acute) exacerbation"},
    "chronic obstructive pulmonary disease": {"code": "J44.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chronic obstructive pulmonary disease"},
    "copd exacerbation": {"code": "J44.1", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chronic obstructive pulmonary disease with acute exacerbation"},
    "congestive heart failure": {"code": "I50.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Heart failure, unspecified"},
    "systolic heart failure": {"code": "I50.20", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Systolic (congestive) heart failure"},
    "atrial fibrillation": {"code": "I48.91", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Unspecified atrial fibrillation"},
    "coronary artery disease": {"code": "I25.10", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Atherosclerotic heart disease of native coronary artery"},
    "acute myocardial infarction": {"code": "I21.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Acute myocardial infarction"},
    "non-st elevation myocardial infarction": {"code": "I21.4", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Non-ST elevation (NSTEMI) myocardial infarction"},
    "chronic kidney disease stage 3": {"code": "N18.30", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chronic kidney disease, stage 3"},
    "chronic kidney disease": {"code": "N18.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chronic kidney disease, unspecified"},
    "acute kidney injury": {"code": "N17.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Acute kidney failure, unspecified"},
    "community-acquired pneumonia": {"code": "J18.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Pneumonia, unspecified organism"},
    "urinary tract infection": {"code": "N39.0", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Urinary tract infection, site not specified"},
    "sepsis": {"code": "A41.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Sepsis, unspecified organism"},
    "hyperlipidemia": {"code": "E78.5", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Hyperlipidemia, unspecified"},
    "hypothyroidism": {"code": "E03.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Hypothyroidism, unspecified"},
    "gastroesophageal reflux disease": {"code": "K21.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Gastro-esophageal reflux disease"},
    "deep vein thrombosis": {"code": "I82.409", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Acute embolism and thrombosis of deep veins of lower extremity"},
    "pulmonary embolism": {"code": "I26.99", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Pulmonary embolism without acute cor pulmonale"},
    "iron deficiency anemia": {"code": "D50.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Iron deficiency anemia, unspecified"},
    "anemia": {"code": "D64.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Anemia, unspecified"},
    "ischemic stroke": {"code": "I63.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Cerebral infarction, unspecified"},
    "acute appendicitis": {"code": "K35.80", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Unspecified acute appendicitis"},
    "cellulitis": {"code": "L03.90", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Cellulitis, unspecified"},
    "obstructive sleep apnea": {"code": "G47.33", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Obstructive sleep apnea"},
    "major depressive disorder": {"code": "F32.9", "type": "DIAGNOSIS", "system": CodingSystem.ICD_10_CM.value, "canonical": "Major depressive disorder"},

    # --- SYMPTOM (ICD-10-CM R-codes) ---
    "shortness of breath": {"code": "R06.02", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Shortness of breath"},
    "orthopnea": {"code": "R06.01", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Orthopnea"},
    "wheezing": {"code": "R06.2", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Wheezing"},
    "chest pain": {"code": "R07.9", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chest pain, unspecified"},
    "cough": {"code": "R05.9", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Cough, unspecified"},
    "hemoptysis": {"code": "R04.2", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Hemoptysis"},
    "fever": {"code": "R50.9", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Fever, unspecified"},
    "chills": {"code": "R68.83", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Chills (without fever)"},
    "nausea": {"code": "R11.0", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Nausea"},
    "vomiting": {"code": "R11.10", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Vomiting, unspecified"},
    "fatigue": {"code": "R53.83", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Other fatigue"},
    "dizziness": {"code": "R42", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Dizziness and giddiness"},
    "headache": {"code": "R51.9", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Headache, unspecified"},
    "palpitations": {"code": "R00.2", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Palpitations"},
    "peripheral edema": {"code": "R60.0", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Localized edema"},
    "abdominal pain": {"code": "R10.9", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Unspecified abdominal pain"},
    "syncope": {"code": "R55", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Syncope and collapse"},
    "dysuria": {"code": "R30.0", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Dysuria"},
    "diaphoresis": {"code": "R61", "type": "SYMPTOM", "system": CodingSystem.ICD_10_CM.value, "canonical": "Generalized hyperhidrosis"},

    # --- MEDICATION (RxNorm) ---
    "metformin 500mg": {"code": "860975", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Metformin 500 MG Oral Tablet"},
    "lisinopril 10mg": {"code": "316049", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Lisinopril 10 MG Oral Tablet"},
    "metformin": {"code": "6809", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Metformin"},
    "lisinopril": {"code": "29046", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Lisinopril"},
    "atorvastatin": {"code": "83367", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Atorvastatin"},
    "rosuvastatin": {"code": "301542", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Rosuvastatin"},
    "albuterol": {"code": "435", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Albuterol"},
    "ipratropium": {"code": "7213", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Ipratropium"},
    "furosemide": {"code": "4603", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Furosemide"},
    "amlodipine": {"code": "17767", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Amlodipine"},
    "metoprolol": {"code": "6918", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Metoprolol"},
    "carvedilol": {"code": "20352", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Carvedilol"},
    "apixaban": {"code": "1364430", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Apixaban"},
    "warfarin": {"code": "11289", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Warfarin"},
    "enoxaparin": {"code": "67108", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Enoxaparin"},
    "heparin": {"code": "5224", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Heparin"},
    "clopidogrel": {"code": "32968", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Clopidogrel"},
    "aspirin": {"code": "1191", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Aspirin"},
    "insulin glargine": {"code": "274783", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Insulin Glargine"},
    "insulin lispro": {"code": "86009", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Insulin Lispro"},
    "empagliflozin": {"code": "1545653", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Empagliflozin"},
    "ceftriaxone": {"code": "2193", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Ceftriaxone"},
    "azithromycin": {"code": "18631", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Azithromycin"},
    "vancomycin": {"code": "11124", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Vancomycin"},
    "piperacillin-tazobactam": {"code": "8339", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Piperacillin / Tazobactam"},
    "amoxicillin": {"code": "723", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Amoxicillin"},
    "ciprofloxacin": {"code": "2551", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Ciprofloxacin"},
    "prednisone": {"code": "8640", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Prednisone"},
    "methylprednisolone": {"code": "6902", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Methylprednisolone"},
    "pantoprazole": {"code": "40790", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Pantoprazole"},
    "omeprazole": {"code": "7646", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Omeprazole"},
    "levothyroxine": {"code": "10582", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Levothyroxine"},
    "acetaminophen": {"code": "161", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Acetaminophen"},
    "norepinephrine": {"code": "7512", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Norepinephrine"},
    "nitroglycerin": {"code": "4917", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Nitroglycerin"},
    "sertraline": {"code": "36437", "type": "MEDICATION", "system": CodingSystem.RXNORM.value, "canonical": "Sertraline"},

    # --- ALLERGY (RxNorm / SNOMED-CT) ---
    "penicillin": {"code": "7980", "type": "ALLERGY", "system": CodingSystem.RXNORM.value, "canonical": "Penicillin"},
    "sulfonamides": {"code": "10180", "type": "ALLERGY", "system": CodingSystem.RXNORM.value, "canonical": "Sulfonamide"},
    "shellfish": {"code": "735029006", "type": "ALLERGY", "system": CodingSystem.SNOMED_CT.value, "canonical": "Shellfish"},
    "latex": {"code": "111088007", "type": "ALLERGY", "system": CodingSystem.SNOMED_CT.value, "canonical": "Latex"},
    "peanuts": {"code": "762952008", "type": "ALLERGY", "system": CodingSystem.SNOMED_CT.value, "canonical": "Peanut"},
    "iodinated contrast": {"code": "408589003", "type": "ALLERGY", "system": CodingSystem.SNOMED_CT.value, "canonical": "Iodinated contrast media"},
    "codeine": {"code": "2670", "type": "ALLERGY", "system": CodingSystem.RXNORM.value, "canonical": "Codeine"},
    "cephalosporins": {"code": "2191", "type": "ALLERGY", "system": CodingSystem.RXNORM.value, "canonical": "Cephalosporins"},

    # --- PROCEDURE (CPT) ---
    "chest x-ray": {"code": "71046", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Radiologic examination, chest; 2 views"},
    "electrocardiogram": {"code": "93000", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Electrocardiogram, routine ECG with 12 leads"},
    "transthoracic echocardiogram": {"code": "93306", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Echocardiography, transthoracic, complete"},
    "ct pulmonary angiogram": {"code": "71275", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Computed tomographic angiography, chest (CTPA)"},
    "non-contrast head ct": {"code": "70450", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Computed tomography, head or brain; without contrast"},
    "ct abdomen and pelvis": {"code": "74177", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "CT abdomen and pelvis with contrast"},
    "cardiac catheterization": {"code": "93458", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Left heart catheterization and coronary angiography"},
    "percutaneous coronary intervention": {"code": "92928", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Percutaneous transcatheter placement of intracoronary stent"},
    "endotracheal intubation": {"code": "31500", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Intubation, endotracheal, emergency procedure"},
    "colonoscopy": {"code": "45378", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Colonoscopy, flexible; diagnostic"},
    "upper endoscopy": {"code": "43239", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Esophagogastroduodenoscopy (EGD) with biopsy"},
    "renal ultrasound": {"code": "76770", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Ultrasound, retroperitoneal (renal), complete"},
    "venous duplex ultrasound": {"code": "93971", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Duplex scan of extremity veins"},
    "hemodialysis": {"code": "90935", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Hemodialysis procedure with physician evaluation"},
    "laparoscopic appendectomy": {"code": "44970", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Laparoscopy, surgical, appendectomy"},
    "blood transfusion": {"code": "36430", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Transfusion, blood or blood components"},
    "nebulizer therapy": {"code": "94640", "type": "PROCEDURE", "system": CodingSystem.CPT.value, "canonical": "Pressurized or nonpressurized inhalation treatment"},

    # --- STANDALONE LAB_TEST (LOINC) ---
    "complete blood count": {"code": "58410-2", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Complete blood count (CBC) panel"},
    "comprehensive metabolic panel": {"code": "24323-8", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Comprehensive metabolic panel"},
    "basic metabolic panel": {"code": "24321-2", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Basic metabolic panel"},
    "lipid panel": {"code": "24331-1", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Lipid panel"},
    "blood cultures": {"code": "600-7", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Bacteria identified in Blood by Culture"},
    "urinalysis": {"code": "24356-8", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Urinalysis complete panel"},
    "urine culture": {"code": "630-4", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Bacteria identified in Urine by Culture"},
    "arterial blood gas": {"code": "24336-0", "type": "LAB_TEST", "system": CodingSystem.LOINC.value, "canonical": "Gas panel - Arterial blood"},
    "blood pressure": {"code": "8480-6", "type": "VITAL_SIGN", "system": CodingSystem.LOINC.value, "canonical": "Systolic blood pressure"},

    # --- ANATOMICAL_SITE (SNOMED-CT) ---
    "right lower lobe": {"code": "266005", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Structure of lower lobe of right lung"},
    "left lower lobe": {"code": "90572001", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Structure of lower lobe of left lung"},
    "bilateral lower lobes": {"code": "41224006", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Bilateral lower lobes of lung"},
    "bilateral lungs": {"code": "39607008", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Lung structure"},
    "substernal": {"code": "264256005", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Substernal region"},
    "left ventricle": {"code": "87878005", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Left cardiac ventricular structure"},
    "left anterior descending artery": {"code": "59438005", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Left anterior descending coronary artery"},
    "right lower quadrant": {"code": "48544008", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Right lower quadrant of abdomen"},
    "right upper quadrant": {"code": "50519007", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Right upper quadrant of abdomen"},
    "epigastric region": {"code": "27947004", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Epigastric region structure"},
    "bilateral lower extremities": {"code": "61685007", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Lower extremity structure"},
    "left calf": {"code": "53840002", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Calf structure"},
    "right calf": {"code": "53840002", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Calf structure"},
    "left arm": {"code": "368208006", "type": "ANATOMICAL_SITE", "system": CodingSystem.SNOMED_CT.value, "canonical": "Left upper extremity structure"},
}

# Synonym and clinical abbreviation mapping -> canonical key in CLINICAL_ONTOLOGY
SYNONYM_MAP: Dict[str, str] = {
    # Diagnoses
    "type 2 diabetes mellitus": "type 2 diabetes",
    "diabetes mellitus type 2": "type 2 diabetes",
    "diabetes": "type 2 diabetes",
    "t2dm": "type 2 diabetes",
    "dm2": "type 2 diabetes",
    "dka": "diabetic ketoacidosis",
    "hypertension": "essential hypertension",
    "htn": "essential hypertension",
    "primary hypertension": "essential hypertension",
    "elevated blood pressure": "essential hypertension",
    "mild intermittent asthma": "asthma",
    "bronchial asthma": "asthma",
    "asthma exacerbation": "acute asthma exacerbation",
    "copd": "chronic obstructive pulmonary disease",
    "acute copd exacerbation": "copd exacerbation",
    "heart failure": "congestive heart failure",
    "chf": "congestive heart failure",
    "decompensated heart failure": "congestive heart failure",
    "hfref": "systolic heart failure",
    "afib": "atrial fibrillation",
    "a-fib": "atrial fibrillation",
    "cad": "coronary artery disease",
    "ischemic heart disease": "coronary artery disease",
    "myocardial infarction": "acute myocardial infarction",
    "nstemi": "non-st elevation myocardial infarction",
    "ckd stage 3": "chronic kidney disease stage 3",
    "ckd": "chronic kidney disease",
    "aki": "acute kidney injury",
    "acute renal failure": "acute kidney injury",
    "pneumonia": "community-acquired pneumonia",
    "bacterial pneumonia": "community-acquired pneumonia",
    "uti": "urinary tract infection",
    "severe sepsis": "sepsis",
    "septic shock": "sepsis",
    "dyslipidemia": "hyperlipidemia",
    "gerd": "gastroesophageal reflux disease",
    "dvt": "deep vein thrombosis",
    "acute dvt": "deep vein thrombosis",
    "acute pulmonary embolism": "pulmonary embolism",
    "cva": "ischemic stroke",
    "cerebrovascular accident": "ischemic stroke",
    "osa": "obstructive sleep apnea",
    "depression": "major depressive disorder",

    # Symptoms
    "dyspnea": "shortness of breath",
    "exertional dyspnea": "shortness of breath",
    "sob": "shortness of breath",
    "productive cough": "cough",
    "dry cough": "cough",
    "febrile": "fever",
    "rigors": "chills",
    "emesis": "vomiting",
    "generalized weakness": "fatigue",
    "malaise": "fatigue",
    "lethargy": "fatigue",
    "lightheadedness": "dizziness",
    "vertigo": "dizziness",
    "lower extremity edema": "peripheral edema",
    "pedal edema": "peripheral edema",
    "pitting edema": "peripheral edema",
    "epigastric pain": "abdominal pain",

    # Medications & Allergies
    "glucophage": "metformin",
    "lipitor": "atorvastatin",
    "lasix": "furosemide",
    "eliquis": "apixaban",
    "plavix": "clopidogrel",
    "lantus": "insulin glargine",
    "jardiance": "empagliflozin",
    "zosyn": "piperacillin-tazobactam",
    "protonix": "pantoprazole",
    "synthroid": "levothyroxine",
    "tylenol": "acetaminophen",
    "sulfa": "sulfonamides",
    "sulfa drugs": "sulfonamides",
    "iv contrast": "iodinated contrast",
    "contrast dye": "iodinated contrast",
    "peanut": "peanuts",

    # Procedures & Labs
    "cxr": "chest x-ray",
    "portable chest radiograph": "chest x-ray",
    "chest radiograph": "chest x-ray",
    "12-lead ecg": "electrocardiogram",
    "12-lead ekg": "electrocardiogram",
    "ecg": "electrocardiogram",
    "ekg": "electrocardiogram",
    "echocardiogram": "transthoracic echocardiogram",
    "tte": "transthoracic echocardiogram",
    "ctpa": "ct pulmonary angiogram",
    "ct angiography chest": "ct pulmonary angiogram",
    "ct head": "non-contrast head ct",
    "coronary angiography": "cardiac catheterization",
    "left heart catheterization": "cardiac catheterization",
    "pci": "percutaneous coronary intervention",
    "intubation": "endotracheal intubation",
    "egd": "upper endoscopy",
    "esophagogastroduodenoscopy": "upper endoscopy",
    "kidney ultrasound": "renal ultrasound",
    "lower extremity venous doppler": "venous duplex ultrasound",
    "packed rbc transfusion": "blood transfusion",
    "red blood cell transfusion": "blood transfusion",
    "cbc": "complete blood count",
    "cmp": "comprehensive metabolic panel",
    "bmp": "basic metabolic panel",
    "blood culture": "blood cultures",
    "ua": "urinalysis",
    "abg": "arterial blood gas",

    # Anatomical sites
    "lungs": "bilateral lungs",
    "lower extremities": "bilateral lower extremities",
    "rlq": "right lower quadrant",
    "ruq": "right upper quadrant",
}

_ALLERGY_CONTEXT_RE = re.compile(
    r"\b(?:allerg(?:y|ies|ic)|hypersensitiv(?:ity|e)|anaphylaxis|hives\s+to|intolerance\s+to)\b",
    re.IGNORECASE,
)

# Multi-span extraction skips compound drug+dose keys so MEDICATION and DOSAGE extract cleanly
_COMPOUND_LEGACY_KEYS = {"metformin 500mg", "lisinopril 10mg", "blood pressure"}

_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
_BARRIER_RE = re.compile(r"[,.;:\n()\[\]/]")


def _is_allergy_context(text: str, start_char: int) -> bool:
    """Detect whether [start_char] falls within an active allergy list or allergy clause."""
    line_start = text.rfind("\n", 0, start_char)
    line_start = 0 if line_start == -1 else line_start + 1
    line_prefix = text[line_start:start_char]
    # If line begins with an Allergies: header, stay in allergy context until period/semicolon
    if re.match(r"^\s*allerg(?:y|ies)\s*:", line_prefix, re.IGNORECASE):
        last_stop = max(line_prefix.rfind("."), line_prefix.rfind(";"))
        if last_stop == -1:
            return True
    clause_start = max(
        line_start,
        text.rfind(".", 0, start_char) + 1,
        text.rfind(";", 0, start_char) + 1,
    )
    clause_prefix = text[clause_start:start_char]
    return bool(_ALLERGY_CONTEXT_RE.search(clause_prefix))


class OntologyMatcher:
    """
    RapidFuzz clinical ontology matcher supporting both single-phrase normalization
    (`match_entity`) and full multi-span document extraction (`extract_entities`).
    """

    def __init__(self, cutoff_score: float = 75.0, span_fuzzy_cutoff: float = 86.0) -> None:
        self.cutoff_score = cutoff_score
        self.span_fuzzy_cutoff = span_fuzzy_cutoff

        # Combined lookup index: phrase -> canonical key in CLINICAL_ONTOLOGY
        self._phrase_to_canonical: Dict[str, str] = {}
        for k in CLINICAL_ONTOLOGY:
            self._phrase_to_canonical[k] = k
        for syn, canon_key in SYNONYM_MAP.items():
            if canon_key in CLINICAL_ONTOLOGY:
                self._phrase_to_canonical[syn] = canon_key

        self.choices: List[str] = list(CLINICAL_ONTOLOGY.keys())
        self._all_phrases: List[str] = list(self._phrase_to_canonical.keys())
        self._fuzzy_phrases: List[str] = [
            p for p in self._all_phrases
            if len(p) >= 7 and p not in _COMPOUND_LEGACY_KEYS
        ]

    def match_entity(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Match a single clinical phrase or short clause to its canonical ontology entry.
        Preserves full backward compatibility while supporting richer synonyms.
        """
        cleaned = text.lower().strip()
        if not cleaned:
            return None

        # 1. Exact phrase or synonym lookup
        if cleaned in self._phrase_to_canonical:
            canon_key = self._phrase_to_canonical[cleaned]
            info = CLINICAL_ONTOLOGY[canon_key]
            return {
                "matched_term": canon_key,
                "canonical_name": info["canonical"],
                "confidence": 0.98,
                "code": info["code"],
                "type": info["type"],
                "coding_system": info["system"],
            }

        # 2. RapidFuzz token_sort_ratio across canonical ontology + synonyms
        match = process.extractOne(
            cleaned,
            self._all_phrases,
            scorer=fuzz.token_sort_ratio,
        )
        if match and match[1] >= self.cutoff_score:
            canon_key = self._phrase_to_canonical[match[0]]
            info = CLINICAL_ONTOLOGY[canon_key]
            return {
                "matched_term": canon_key,
                "canonical_name": info["canonical"],
                "confidence": round(match[1] / 100.0, 3),
                "code": info["code"],
                "type": info["type"],
                "coding_system": info["system"],
            }

        # 3. Sub-span scan if input is a short sentence (e.g., "Patient has diabetes")
        spans, _ = self.extract_entities(text)
        if spans:
            best = max(spans, key=lambda e: e.raw_score)
            return {
                "matched_term": best.normalized_term.lower(),
                "canonical_name": best.normalized_term,
                "confidence": best.raw_score,
                "code": best.code,
                "type": best.entity_type.value,
                "coding_system": best.coding_system,
            }
        return None

    def extract_entities(
        self,
        text: str,
        existing_entities: Optional[Sequence[ExtractedEntity]] = None,
    ) -> Tuple[List[ExtractedEntity], List[ExtractedEntity]]:
        """
        Extract non-overlapping ontology entities from clinical text using sliding-window
        n-grams (N=5..1) with exact lexicon lookup + guarded RapidFuzz typo tolerance.

        Returns:
            (new_ontology_entities, retained_existing_entities)
        """
        retained_existing = list(existing_entities or [])
        hard_occupied: List[Tuple[int, int]] = [
            (e.start_char, e.end_char)
            for e in retained_existing
            if not e.metadata.get("subsumable", False)
        ]
        subsumable_existing: List[ExtractedEntity] = [
            e for e in retained_existing if e.metadata.get("subsumable", False)
        ]

        tokens = [(m.group(0), m.start(), m.end()) for m in _WORD_TOKEN_RE.finditer(text)]
        if not tokens:
            return [], retained_existing

        candidates: List[Tuple[int, int, str, float, bool]] = []
        max_n = 5
        num_tokens = len(tokens)

        for i in range(num_tokens):
            for n in range(min(max_n, num_tokens - i), 0, -1):
                j = i + n - 1
                s_char = tokens[i][1]
                e_char = tokens[j][2]

                # Skip if overlapping a hard-occupied Tier-1 span (vitals, labs, dosages, dates)
                if any(s_char < he and e_char > hs for hs, he in hard_occupied):
                    continue

                # For single-token candidates, also respect subsumable spans so "acute" stays CLINICAL_SEVERITY
                if n == 1 and any(
                    s_char < se.end_char and e_char > se.start_char for se in subsumable_existing
                ):
                    continue

                raw_slice = text[s_char:e_char]
                # Never form multi-token n-grams across punctuation barriers
                if n > 1 and _BARRIER_RE.search(raw_slice):
                    continue

                norm_slice = " ".join(tok[0].lower() for tok in tokens[i : j + 1])
                if norm_slice in _COMPOUND_LEGACY_KEYS:
                    continue

                if norm_slice in self._phrase_to_canonical:
                    canon_key = self._phrase_to_canonical[norm_slice]
                    is_primary = norm_slice == canon_key
                    if is_primary:
                        raw_score = 0.95
                    elif len(norm_slice) <= 6:
                        # Short clinical abbreviations (SOB, HTN, CHF, NSTEMI, CBC, ECG) carry polysemy risk
                        raw_score = 0.81
                    else:
                        raw_score = 0.92
                    candidates.append((s_char, e_char, canon_key, raw_score, False))
                elif len(norm_slice) >= 8 and n <= 3:
                    # Guarded fuzzy matching for noisy clinical spelling / OCR typos
                    fmatch = process.extractOne(
                        norm_slice,
                        self._fuzzy_phrases,
                        scorer=fuzz.ratio,
                        score_cutoff=self.span_fuzzy_cutoff,
                    )
                    if fmatch:
                        matched_phrase, fscore, _ = fmatch
                        # Require matching word count and similar length to prevent false-positive drift
                        if (
                            len(matched_phrase.split()) == n
                            and abs(len(matched_phrase) - len(norm_slice)) <= 2
                            and matched_phrase[0] == norm_slice[0]
                        ):
                            canon_key = self._phrase_to_canonical[matched_phrase]
                            scaled_raw = round((fscore / 100.0) * 0.89, 3)
                            candidates.append((s_char, e_char, canon_key, scaled_raw, True))

        # Greedy non-overlapping selection: prefer exact over fuzzy, longer character span, higher score
        candidates.sort(key=lambda c: (not c[4], (c[1] - c[0]), c[3], -c[0]), reverse=True)

        chosen_spans: List[Tuple[int, int]] = list(hard_occupied)
        new_entities: List[ExtractedEntity] = []
        subsumed_ids = set()

        for s_char, e_char, canon_key, raw_score, is_fuzzy in candidates:
            if any(s_char < ce and e_char > cs for cs, ce in chosen_spans):
                continue

            # Check whether this multi-word concept subsumes a standalone severity modifier
            overlapping_sub = [
                se for se in subsumable_existing
                if s_char < se.end_char and e_char > se.start_char
            ]
            if overlapping_sub:
                # Only subsume if our ontology span strictly extends beyond the modifier
                if all(s_char <= se.start_char and e_char >= se.end_char and (e_char - s_char) > (se.end_char - se.start_char) for se in overlapping_sub):
                    for se in overlapping_sub:
                        subsumed_ids.add(se.entity_id)
                else:
                    continue

            chosen_spans.append((s_char, e_char))
            info = CLINICAL_ONTOLOGY[canon_key]
            ent_type = EntityType(info["type"])

            # Contextual disambiguation: drug in an Allergy section becomes ALLERGY
            if ent_type == EntityType.MEDICATION and _is_allergy_context(text, s_char):
                ent_type = EntityType.ALLERGY
            elif ent_type == EntityType.ALLERGY and info["system"] == CodingSystem.RXNORM.value:
                # Penicillin/Codeine prescribed outside an allergy context is a MEDICATION
                if canon_key in {"penicillin", "codeine"} and not _is_allergy_context(text, s_char):
                    ent_type = EntityType.MEDICATION

            new_entities.append(
                ExtractedEntity(
                    entity_id=make_entity_id(ent_type, s_char, e_char, info["code"]),
                    entity_type=ent_type,
                    text=text[s_char:e_char],
                    normalized_term=info["canonical"],
                    code=info["code"],
                    coding_system=info["system"],
                    start_char=s_char,
                    end_char=e_char,
                    extractor_tier=ExtractorTier.ONTOLOGY,
                    negated=False,
                    raw_score=raw_score,
                    metadata={"matched_key": canon_key, "fuzzy_match": is_fuzzy},
                )
            )

        if subsumed_ids:
            retained_existing = [e for e in retained_existing if e.entity_id not in subsumed_ids]

        new_entities.sort(key=lambda e: (e.start_char, -e.end_char))
        return new_entities, retained_existing
