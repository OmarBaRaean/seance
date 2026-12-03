"""Mutation test of the ghost: every planted bug must be caught, every reference must pass.

Each file in programs/planted/ breaks exactly one COBOL trap from
.kiro/steering/cobol-semantics.md (answer key: programs/PLANTED.md).
"""

import pytest

from engine.diff_tester import interrogate

PLANTED = [
    ("payroll", "p1_float"),
    ("payroll", "p2_bankers"),
    ("loan_interest", "p3_rounds"),
    ("payroll", "p4_implied_v"),
    ("invoice_totals", "p5_overflow"),
    ("invoice_totals", "p6_sign"),
    ("payroll", "p7_padding"),
]

REFERENCES = ["payroll", "loan_interest", "invoice_totals"]


@pytest.mark.parametrize("program,bug", PLANTED, ids=[b for _, b in PLANTED])
def test_ghost_catches_planted_bug(root, program, bug):
    v = interrogate(
        root / f"programs/{program}/{program}.cbl",
        root / f"programs/planted/{bug}.py",
        examples=1000,
        seed=0,
    )
    assert v.error is None, v.error
    assert not v.resurrected, f"{bug} slipped past the ghost"
    assert v.cobol_output != v.python_output


@pytest.mark.parametrize("program", REFERENCES)
def test_reference_translation_is_resurrected(root, program):
    v = interrogate(
        root / f"programs/{program}/{program}.cbl",
        root / f"tests/fixtures/{program}_reference.py",
        examples=500,
        seed=0,
    )
    assert v.error is None, v.error
    assert v.resurrected, v.summary()


def test_every_planted_file_is_in_the_answer_key(root):
    files = {p.stem for p in (root / "programs/planted").glob("p*.py")}
    assert files == {bug for _, bug in PLANTED}
