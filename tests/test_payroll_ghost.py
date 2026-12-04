"""Ghost equivalence tests for the payroll translation (programs/payroll/payroll.py)."""

from decimal import Decimal

from engine.diff_tester import interrogate

PAYROLL_CBL = "programs/payroll/payroll.cbl"
PAYROLL_PY = "programs/payroll/payroll.py"


# Feature: payroll-translation, Property 8: Model-based equivalence with the Ghost
def test_payroll_translation_is_resurrected(root):
    """Validates: Requirements 8.1, 8.2"""
    v = interrogate(root / PAYROLL_CBL, root / PAYROLL_PY, examples=1000)
    assert v.error is None, v.error
    assert v.resurrected, v.summary()
    assert v.inputs_tried == 1000


PLANTED_BANKERS_PY = "programs/planted/p2_bankers.py"


def _tax(line):
    """Tax amount, output columns 16-24 (indexes 16:24)."""
    return Decimal(line[16:24])


def test_planted_bankers_rounding_is_rejected(root):
    """Validates: Requirements 8.3"""
    v = interrogate(root / PAYROLL_CBL, root / PLANTED_BANKERS_PY, examples=300)
    assert v.error is None, v.error
    assert not v.resurrected, v.summary()
    assert _tax(v.cobol_output) - _tax(v.python_output) == Decimal("0.01"), v.summary()
