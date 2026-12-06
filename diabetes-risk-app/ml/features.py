"""Single source of truth for model features. Training AND prediction import this file."""

FEATURES = [
    "pregnancies", "glucose", "blood_pressure", "skin_thickness",
    "insulin", "bmi", "diabetes_pedigree", "age",
]

# Dataset column order (file has no header)
RAW_COLUMNS = [
    "pregnancies", "glucose", "blood_pressure", "skin_thickness",
    "insulin", "bmi", "diabetes_pedigree", "age", "outcome",
]

# In this dataset a value of 0 is physiologically impossible for these columns,
# so 0 means "not recorded" and is treated as missing.
ZERO_AS_MISSING = ["glucose", "blood_pressure", "skin_thickness", "insulin", "bmi"]

# Input validation bounds for the API (min, max). Generous but sane.
# Optional fields may be omitted by the user (imputed by the pipeline).
BOUNDS = {
    "pregnancies":       (0, 20,   True),   # (min, max, required)
    "glucose":           (40, 400, True),   # mg/dL
    "blood_pressure":    (30, 200, False),  # diastolic, mmHg
    "skin_thickness":    (1, 100,  False),  # mm
    "insulin":           (1, 1000, False),  # mu U/ml
    "bmi":               (10, 70,  True),
    "diabetes_pedigree": (0.0, 3.0, False),
    "age":               (1, 120,  True),
}
