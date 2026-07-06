"""
config.py — static configuration for the OMR generator.
"""

import os

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")

# width = zero-pad digit count for the running number, per the spec:
#   AT  S0326-F4-AT-0001   (4 digits)
#   PQ  S0326-F4-PQ-0001   (4 digits)
#   TQ  S0326-TQ-001       (3 digits)
#   SQ  S0326-SQ-01        (2 digits)
PAPER_CONFIGS = {
    "PQ": {"width": 4},
    "TQ": {"width": 3},
    "SQ": {"width": 2},
    "AT": {"width": 4},
}

# School registry: ZEC school code -> school name. School code and name are
# prefilled on every sheet, and the code becomes the "S<code>" part of the
# OMR sheet number. Add new schools here.
SCHOOLS = {
    "0326": "Lumumba Secondary School",
    "1119": "Zanzibar Commercial Secondary School",
}

# Grade lookup used by PQ (template + prefill) and AT (prefill + OMR-number
# token). `token` is the grade part of the OMR sheet number (e.g. the "F4"
# in S0326-F4-AT-0001). Accepts common ways of specifying grade.
_STD3 = {"template": "pq_std3.tex", "token": "S3", "display": "Std 3"}
_STD7 = {"template": "pq_std7.tex", "token": "S7", "display": "Std 7"}
_FORM4 = {"template": "pq_form4.tex", "token": "F4", "display": "Form 4"}
GRADE_MAP = {
    "3": _STD3, "STD3": _STD3, "STANDARD3": _STD3, "STD-3": _STD3,
    "7": _STD7, "STD7": _STD7, "STANDARD7": _STD7, "STD-7": _STD7,
    "4": _FORM4, "F4": _FORM4, "FORM4": _FORM4, "FORM-4": _FORM4,
    "FORM-IV": _FORM4, "FORMIV": _FORM4,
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
    "school_name": "{{SCHOOL_NAME}}",
    "grade": "{{GRADE}}",
    "omr_no": "{{OMR_NO}}",
    "omr_prefix": "{{OMR_PREFIX}}",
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