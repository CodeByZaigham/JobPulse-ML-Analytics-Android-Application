"""Made-up postings for trying the pipeline without the real export.

The rows are random. They only have the shape of a Job Bank export, so every
stage has something to work on. Never read anything into the results.
"""
import io

import numpy as np
import pandas as pd

import jobpulse_ui  # noqa: F401
from src.features.job_features import EDUCATION_LEVELS, EXPERIENCE_YEARS
from src.features.occupation_features import BROAD_CATEGORIES

PLACES = {"Ontario": ("Toronto", "M"), "Québec": ("Montréal", "H"),
          "British Columbia": ("Vancouver", "V"), "Alberta": ("Calgary", "T"),
          "Manitoba": ("Winnipeg", "R"), "Saskatchewan": ("Regina", "S"),
          "Nova Scotia": ("Halifax", "B"), "New Brunswick": ("Moncton", "E"),
          "Newfoundland and Labrador": ("St. John's", "A"),
          "Prince Edward Island": ("Charlottetown", "C"), "Yukon": ("Whitehorse", "Y"),
          "Northwest Territories": ("Yellowknife", "X"), "Nunavut": ("Iqaluit", "X")}
WEIGHTS = [31, 22, 18, 14, 4, 3, 3, 2, 1, .8, .5, .4, .3]


def sample_csv(rows: int = 6000, seed: int = 7) -> bytes:
    rng = np.random.default_rng(seed)

    def choose(options, p=None):
        options = list(options)
        return np.asarray(options, dtype=object)[rng.choice(len(options), rows, p=p)]

    share = np.asarray(WEIGHTS) / sum(WEIGHTS)
    province = choose(PLACES, share)
    broad = choose(BROAD_CATEGORIES)
    codes = [f"{b}{rng.integers(0, 6)}{rng.integers(100, 110)}" for b in broad]
    codes = np.where(rng.random(rows) < 0.02, "", codes)
    dates = pd.date_range("2026-09-01", "2026-11-30")
    hourly = np.round(rng.lognormal(3.2, 0.35, rows).clip(15, 140), 2)
    external = rng.random(rows) < 0.6

    def internal_only(values):
        return np.where(external, "", values)

    frame = pd.DataFrame({
        "WIC Job Location Snapshot ID": np.arange(1, rows + 1),
        "Job Title": choose(["cook", "truck driver", "nurse", "cashier", "welder",
                             "administrative assistant", "developer", "cleaner"]),
        "NOC21 Code": codes,
        "NOC21 Code Name": [f"Sample occupation {c[:2]}" if c else "" for c in codes],
        "External Indicator": external.astype(int),
        "First Posting Date": choose(dates.strftime("%Y-%m-%d")),
        "Vacancy Count": np.where(rng.random(rows) < 0.9, 1, rng.integers(2, 20, rows)),
        "Province/Territory": province,
        "City": [PLACES[p][0] for p in province],
        "Work Location Postal Code": [f"{PLACES[p][1]}{rng.integers(0, 9)}A 1A1"
                                      for p in province],
        "Official Language": choose(["English", "French", "English or French"],
                                    [.75, .15, .10]),
        "Education LOS": internal_only(choose(EDUCATION_LEVELS)),
        "Experience Level": internal_only(choose(EXPERIENCE_YEARS)),
        "Employment Type": choose(["Full time", "Part time"], [.85, .15]),
        "Employment Term": choose(["Permanent employment", "Term or contract",
                                   "Casual employment"], [.85, .1, .05]),
        "Employment Term Day": internal_only(choose(["Yes", "No"])),
        "Employment Term Evening": internal_only(choose(["Yes", "No"], [.3, .7])),
        "Employment Term Weekend": internal_only(choose(["Yes", "No"], [.3, .7])),
        "Salary Per": "Hour",
        "Salary Minimum": hourly,
        "Salary Maximum": np.round(hourly * rng.uniform(1.0, 1.2, rows), 2),
        "Hours Per": "Week",
        "Hours Minimum": choose([20, 30, 35, 40]),
    })
    buffer = io.BytesIO()
    frame.to_csv(buffer, index=False)
    return buffer.getvalue()
