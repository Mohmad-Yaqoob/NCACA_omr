"""
generator.py — renders LaTeX booklets/OMR sheets per student and compiles
them to PDF, using PostgreSQL for globally-sequential OMR numbering and
a full generation audit log (what was generated, and exactly when).
"""

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import db
from config import (
    PAPER_CONFIGS,
    PQ_GRADE_MAP,
    FIXED_TEMPLATES,
    PLACEHOLDERS,
    NUM_BOOKLET_SETS,
    TEMPLATES_DIR,
    OUTPUT_DIR,
    LOGO_PATH,
)

# --------------------------------------------------------------------------
# LaTeX escaping + rendering
# --------------------------------------------------------------------------

_LATEX_SPECIAL_CHARS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _latex_escape(value) -> str:
    s = str(value)
    return "".join(_LATEX_SPECIAL_CHARS.get(ch, ch) for ch in s)


def _load_template(filename: str) -> str:
    path = os.path.join(TEMPLATES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def render_template(
    latex_template: str,
    school_code: str,
    grade,
    omr_no: str,
    omr_suffix: str,
    set_no: int,
) -> str:
    """Substitutes every placeholder token with its (LaTeX-escaped) value.
    All answer bubbles/checkboxes on every template are always left blank
    on the compiled sheet -- there is no mechanism anywhere in this codebase
    that marks or ticks anything. Everything visual (Y/N, Gender, School
    Type, Grade Level Taught, etc.) is filled in by hand during the actual
    exam/survey."""
    tex = latex_template
    tex = tex.replace(PLACEHOLDERS["school_code"], _latex_escape(school_code))
    tex = tex.replace(PLACEHOLDERS["grade"], _latex_escape(grade))
    tex = tex.replace(PLACEHOLDERS["omr_no"], _latex_escape(omr_no))
    tex = tex.replace(PLACEHOLDERS["omr_suffix"], _latex_escape(omr_suffix))
    tex = tex.replace(PLACEHOLDERS["set_no"], _latex_escape(set_no))
    return tex


def compile_latex_to_pdf(tex_source: str, output_dir: str, filename_stem: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tex_path = Path(tmpdir) / f"{filename_stem}.tex"
        tex_path.write_text(tex_source, encoding="utf-8")

        # Every template checks \IfFileExists{logo.png} and falls back to a
        # drawn placeholder if it's missing. Drop your real logo at
        # app/assets/logo.png (must be named exactly "logo.png") and it will
        # be picked up here and appear on every sheet, every paper type.
        if os.path.exists(LOGO_PATH):
            shutil.copy(LOGO_PATH, Path(tmpdir) / "logo.png")

        # Some templates (PQ/SQ/TQ) use \AddToShipoutPictureBG with
        # 'remember picture' semantics for the frame overlay; compiling
        # twice ensures it's positioned correctly on every page.
        for _ in range(2):
            result = subprocess.run(
                [
                    "pdflatex",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "-output-directory", tmpdir,
                    str(tex_path),
                ],
                cwd=tmpdir,
                capture_output=True,
                text=True,
            )

        pdf_path = Path(tmpdir) / f"{filename_stem}.pdf"
        if result.returncode != 0 or not pdf_path.exists():
            log_path = Path(tmpdir) / f"{filename_stem}.log"
            log_tail = ""
            if log_path.exists():
                log_tail = "\n".join(log_path.read_text(errors="ignore").splitlines()[-40:])
            raise RuntimeError(f"pdflatex failed for {filename_stem}.\n--- log tail ---\n{log_tail}")

        final_path = Path(output_dir) / f"{filename_stem}.pdf"
        shutil.copy(pdf_path, final_path)
        return str(final_path)


# --------------------------------------------------------------------------
# Paper-type / grade resolution
# --------------------------------------------------------------------------

def _resolve_pq_variant(grade):
    key = str(grade).strip().upper()
    if key not in PQ_GRADE_MAP:
        raise ValueError(
            f"Unknown grade '{grade}' for PQ. Expected one of: "
            f"{sorted(set(v['display'] for v in PQ_GRADE_MAP.values()))}"
        )
    return PQ_GRADE_MAP[key]


@dataclass
class GeneratedBooklet:
    omr_no: str
    set_no: int
    pdf_path: str
    generated_at: object


# --------------------------------------------------------------------------
# Core generator
# --------------------------------------------------------------------------

def generate_booklets(
    school_code: str,
    grade,
    no_of_students: int,
    paper_type: str,
    year: int = None,
    latex_template: str = None,
):
    """
    paper_type: one of "PQ", "TQ", "SQ", "AT"
    latex_template: optional override; if omitted, the correct built-in
                     template is loaded automatically (for PQ, based on grade).
    """
    year = year or datetime.now().year

    if paper_type == "PQ":
        variant = _resolve_pq_variant(grade)
        code = variant["code"]
        template_text = latex_template or _load_template(variant["template"])
    elif paper_type in FIXED_TEMPLATES:
        code = PAPER_CONFIGS[paper_type]["code"]
        template_text = latex_template or _load_template(FIXED_TEMPLATES[paper_type])
    else:
        raise ValueError(f"Unknown paper_type '{paper_type}'")

    width = PAPER_CONFIGS[paper_type]["width"]
    output_dir = os.path.join(OUTPUT_DIR, paper_type)

    # Sequence is keyed by the actual printed prefix (e.g. PQG3, PQG7, PQF4,
    # TQ, SQ, AT) so each visually-distinct series numbers independently
    # from 1, rather than PQ's three grade variants sharing one sequence.
    start, end = db.reserve_omr_block(code, year, no_of_students)

    results = []
    for offset, number in enumerate(range(start, end + 1)):
        omr_no = f"{code}_{year}_{number:0{width}d}"
        omr_suffix = f"{number:0{width}d}"
        set_no = (offset % NUM_BOOKLET_SETS) + 1

        tex = render_template(
            template_text, school_code, grade, omr_no, omr_suffix, set_no
        )
        grade_part = f"_{grade}" if grade is not None else ""
        stem = f"{paper_type}_{school_code}{grade_part}_{omr_no}"
        pdf_path = compile_latex_to_pdf(tex, output_dir, stem)

        log_entry = db.log_generated_omr(
            paper_type, school_code, grade, omr_no, set_no, os.path.basename(pdf_path)
        )

        results.append(
            GeneratedBooklet(
                omr_no=omr_no,
                set_no=set_no,
                pdf_path=pdf_path,
                generated_at=log_entry["generated_at"],
            )
        )

    return results


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def function_to_get_PQs(school_code, grade, no_of_students, latex_template=None, year=None):
    return generate_booklets(school_code, grade, no_of_students, "PQ", year, latex_template)


def function_to_get_TQs(school_code, grade, no_of_students, latex_template=None, year=None):
    return generate_booklets(school_code, grade, no_of_students, "TQ", year, latex_template)


def function_to_get_SQs(school_code, grade, no_of_students, latex_template=None, year=None):
    return generate_booklets(school_code, grade, no_of_students, "SQ", year, latex_template)


def function_to_get_ATQs(school_code, grade, no_of_students, latex_template=None, year=None):
    return generate_booklets(school_code, grade, no_of_students, "AT", year, latex_template)