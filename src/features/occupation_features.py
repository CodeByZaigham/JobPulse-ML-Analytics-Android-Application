"""Occupation hierarchy from the NOC 2021 code, plus signals from the job title.

In a 5 digit NOC 2021 code the first digit is the broad occupational category and
the second digit is the TEER level (training, education, experience, responsibility).
"""
import pandas as pd

BROAD_CATEGORIES = {
    "0": "Legislative and senior management",
    "1": "Business, finance and administration",
    "2": "Natural and applied sciences",
    "3": "Health",
    "4": "Education, law, social, community and government",
    "5": "Art, culture, recreation and sport",
    "6": "Sales and service",
    "7": "Trades, transport and equipment operators",
    "8": "Natural resources and agriculture",
    "9": "Manufacturing and utilities",
}
# Checked in order, the first match wins. English and French wording.
SENIORITY_PATTERNS = [
    ("intern_or_student", r"\b(?:intern|internship|student|apprentice|trainee|stagiaire|apprenti)\b"),
    ("management", r"\b(?:manager|director|chief|head|president|directeur|directrice|gestionnaire|gérant|gérante)\b"),
    ("supervisory", r"\b(?:supervisor|lead|leader|foreman|superviseur|superviseure|chef)\b"),
    ("senior", r"\b(?:senior|sr|principal)\b"),
    ("junior", r"\b(?:junior|jr|entry[- ]level|assistant|helper|aide|adjoint|adjointe)\b"),
]
FRENCH_HINT = r"[àâçéèêëîïôùûœ]|\b(?:représentant|conseiller|préposé|commis|technicien|adjoint|de|des)\b"


def add_occupation_features(frame: pd.DataFrame) -> pd.DataFrame:
    code = frame["noc21_code"].astype("string")
    broad = code.str[0]
    frame["noc_broad_code"] = broad
    frame["noc_broad_name"] = broad.map(BROAD_CATEGORIES).fillna("Not classified")
    frame["noc_major_group"] = code.str[:2]
    frame["noc_teer"] = pd.to_numeric(code.str[1], errors="coerce").astype("Int8")

    # The employer's own wording carries more seniority detail than the standard title
    title = (frame["original_job_title"].astype("string").fillna("") + " "
             + frame["job_title"].astype("string").fillna("")).str.lower()
    seniority = pd.Series("unspecified", index=frame.index, dtype="object")
    for label, pattern in SENIORITY_PATTERNS:
        matched = title.str.contains(pattern, regex=True) & (seniority == "unspecified")
        seniority[matched.fillna(False)] = label
    frame["title_seniority"] = seniority

    original = frame["original_job_title"].astype("string").str.lower()
    frame["title_looks_french"] = original.str.contains(FRENCH_HINT, regex=True).fillna(False).astype("int8")
    frame["title_word_count"] = frame["job_title"].astype("string").str.split().str.len().astype("Int16")

    share = code.value_counts(normalize=True)
    frame["noc_posting_share"] = code.map(share).astype("float64")
    return frame
