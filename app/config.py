"""
config.py — static configuration for the OMR generator.
"""

import os

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")

# code = OMR prefix, width = zero-pad digit count for the running number.
# NOTE: widths for TQ (5) and SQ (4) come directly from the original spec.
# AT's width (6) is an assumption (matches PQ's scale) — confirm if your
# rollout is smaller/larger.
PAPER_CONFIGS = {
    "PQ": {"width": 6},   # code varies by grade, see PQ_GRADE_MAP below
    "TQ": {"code": "TQ", "width": 5},
    "SQ": {"code": "SQ", "width": 4},
    "AT": {"code": "AT", "width": 6},
}

# Pupil Questionnaire varies by grade: different template AND different
# OMR prefix per grade band. Accepts common ways of specifying grade.
PQ_GRADE_MAP = {
    "3": {"template": "pq_std3.tex", "code": "PQG3", "display": "Std 3"},
    "STD3": {"template": "pq_std3.tex", "code": "PQG3", "display": "Std 3"},
    "STANDARD3": {"template": "pq_std3.tex", "code": "PQG3", "display": "Std 3"},
    "7": {"template": "pq_std7.tex", "code": "PQG7", "display": "Std 7"},
    "STD7": {"template": "pq_std7.tex", "code": "PQG7", "display": "Std 7"},
    "STANDARD7": {"template": "pq_std7.tex", "code": "PQG7", "display": "Std 7"},
    "4": {"template": "pq_form4.tex", "code": "PQF4", "display": "Form 4"},
    "F4": {"template": "pq_form4.tex", "code": "PQF4", "display": "Form 4"},
    "FORM4": {"template": "pq_form4.tex", "code": "PQF4", "display": "Form 4"},
}

# Single, grade-independent templates.
FIXED_TEMPLATES = {
    "TQ": "tq.tex",
    "SQ": "sq.tex",
    "AT": "at.tex",
}

# All answer/option bubbles and checkboxes (Y/N, Gender, School Type,
# Grade Level Taught, etc.) are always left blank on every generated
# sheet -- they're filled in by hand during the exam/survey. There is
# no auto-marking mechanism in this codebase.

PLACEHOLDERS = {
    "school_code": "{{SCHOOL_CODE}}",
    "grade": "{{GRADE}}",
    "omr_no": "{{OMR_NO}}",
    "omr_suffix": "{{OMR_SUFFIX}}",
    "set_no": "{{SET_NO}}",
}

NUM_BOOKLET_SETS = 6  # booklet sets rotate 1..6, then repeat

DB_CONFIG = {
    "host": os.environ.get("POSTGRES_HOST", "localhost"),
    "port": int(os.environ.get("POSTGRES_PORT", "5432")),
    "dbname": os.environ.get("POSTGRES_DB", "omr_db"),
    "user": os.environ.get("POSTGRES_USER", "postgres"),
    "password": os.environ.get("POSTGRES_PASSWORD", "postgres"),
}

OUTPUT_DIR = os.environ.get("OMR_OUTPUT_DIR", "/app/output")

# Drop your real school/organization logo here, named exactly "logo.png".
# Every template checks for this file and falls back to a drawn circular
# placeholder if it's absent, so nothing breaks if you haven't added it yet.
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
LOGO_PATH = os.environ.get("OMR_LOGO_PATH", os.path.join(ASSETS_DIR, "logo.png"))