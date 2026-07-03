import sys

import db
from generator import (
    function_to_get_PQs,
    function_to_get_TQs,
    function_to_get_SQs,
    function_to_get_ATQs,
)

DISPATCH = {
    "PQ": function_to_get_PQs,
    "TQ": function_to_get_TQs,
    "SQ": function_to_get_SQs,
    "AT": function_to_get_ATQs,
}


def cmd_generate(args):
    if len(args) < 3:
        print(__doc__)
        sys.exit(1)

    paper_type = args[0]
    fn = DISPATCH.get(paper_type.upper())
    if not fn:
        print(f"Unknown paper_type '{paper_type}'. Expected one of: {list(DISPATCH)}")
        sys.exit(1)

    if paper_type.upper() == "TQ":
        # No grade argument for TQ -- the "Grade Level Taught" checkbox is
        # left blank on every sheet for the invigilator to mark by hand.
        school_code, no_of_students = args[1], int(args[2])
        year = int(args[3]) if len(args) > 3 else None
        grade = None
    else:
        if len(args) < 4:
            print(__doc__)
            sys.exit(1)
        school_code, grade, no_of_students = args[1], args[2], int(args[3])
        year = int(args[4]) if len(args) > 4 else None
        grade = None if grade == "-" else grade

    results = fn(school_code, grade, no_of_students, year=year)
    for r in results:
        print(f"{r.omr_no}\tset {r.set_no}\t{r.generated_at}\t{r.pdf_path}")
    print(f"\nGenerated {len(results)} PDF(s).")


def cmd_history(args):
    paper_type = args[0] if len(args) > 0 else None
    school_code = args[1] if len(args) > 1 else None
    rows = db.get_generation_history(paper_type=paper_type, school_code=school_code)
    for row in rows:
        paper_type, school_code, grade, omr_no, set_no, pdf_filename, generated_at = row
        print(f"{generated_at}\t{paper_type}\t{school_code}\t{grade}\t{omr_no}\tset {set_no}\t{pdf_filename}")
    print(f"\n{len(rows)} record(s).")


def main():
    db.wait_for_db()
    db.init_db()

    if len(sys.argv) < 2:
        print(__doc__)
        return

    command, rest = sys.argv[1], sys.argv[2:]
    if command == "generate":
        cmd_generate(rest)
    elif command == "history":
        cmd_history(rest)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
