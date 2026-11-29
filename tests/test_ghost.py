import time

import pytest

from engine.ghost import GhostError, GhostTimeout, summon


def test_hello_world(root):
    assert summon(root / "programs/hello/hello.cbl") == "THE SPIRITS ARE LISTENING"


@pytest.mark.parametrize(
    "record, expected",
    [
        # 10.05 * 10% = 1.005 -> COBOL ROUNDED gives 1.01 (banker's would give 1.00)
        ("EMP0010001005", "EMP001 00010.05 00001.01 00009.04"),
        ("EMP0020100000", "EMP002 01000.00 00100.00 00900.00"),
        # 100 + 1500.02 * 25% = 475.005 -> 475.01
        ("EMP0040250002", "EMP004 02500.02 00475.01 02025.01"),
        # 850 + 1000.10 * 35% = 1200.035 -> 1200.04
        ("EMP0060500010", "EMP006 05000.10 01200.04 03800.06"),
        ("EMP0079999999", "EMP007 99999.99 34450.00 65549.99"),
        ("EMP0080000000", "EMP008 00000.00 00000.00 00000.00"),
    ],
)
def test_payroll_known_answers(root, record, expected):
    assert summon(root / "programs/payroll/payroll.cbl", record) == expected


def test_infinite_loop_is_killed(root):
    start = time.monotonic()
    with pytest.raises(GhostTimeout):
        summon(root / "tests/fixtures/loop.cbl", timeout=1.0)
    assert time.monotonic() - start < 5


def test_missing_source_is_reported(root):
    with pytest.raises(GhostError):
        summon(root / "programs/nope/nope.cbl")
