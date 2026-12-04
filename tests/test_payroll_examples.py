"""Example and structural tests for programs/payroll/payroll.py.

Golden records, band boundaries, half-cent cases, EMP-ID padding/slicing, the
script entry point, and static checks on the source (stdlib-only, no floats).
"""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from engine.diff_tester import load_translation


ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def payroll_path():
    # `root` from conftest is function-scoped, so it can't feed module fixtures.
    return ROOT / "programs" / "payroll" / "payroll.py"


@pytest.fixture(scope="module")
def run(payroll_path):
    return load_translation(payroll_path)


@pytest.mark.parametrize(
    "record,expected",
    [
        ("EMP0010001005", "EMP001 00010.05 00001.01 00009.04"),  # 7.3, 2.2
        ("EMP0029999999", "EMP002 99999.99 34450.00 65549.99"),  # 7.4
        ("EMP0030000000", "EMP003 00000.00 00000.00 00000.00"),  # 7.5
    ],
)
def test_golden_records(run, record, expected):
    assert run(record) == expected
    assert len(expected) == 33


def test_decode_case_emp_id_and_gross(run):
    # 2.2: EMP0010001005 -> EMP_ID "EMP001", Gross 10.05
    line = run("EMP0010001005")
    assert line[0:6] == "EMP001"
    assert line[7:15] == "00010.05"


def test_band_boundary_1000(run):  # 4.4
    assert run("EMP0040100000") == "EMP004 01000.00 00100.00 00900.00"


def test_band_boundary_4000(run):  # 4.5
    assert run("EMP0050400000") == "EMP005 04000.00 00850.00 03150.00"


def test_half_cent_gross_10_05_rounds_up(run):  # 5.2
    assert run("EMP0060001005")[16:24] == "00001.01"


def test_half_cent_gross_0_05_rounds_up(run):  # 5.3
    assert run("EMP0070000005")[16:24] == "00000.01"


def test_emp_id_with_spaces_is_preserved_and_padded(run):  # 2.1, 2.3
    assert run("AB    0001005") == "AB     00010.05 00001.01 00009.04"
    assert run("      0001005")[0:6] == "      "


def test_long_record_uses_only_first_13_characters(run):  # 2.4
    base = "EMP0010001005"
    assert run(base + "99999XYZ") == run(base)
    assert len(run(base + "0")) == 33


def test_script_entry_point_prints_run_plus_one_newline(run, payroll_path):  # 1.3
    record = "EMP0010001005"
    proc = subprocess.run(
        [sys.executable, str(payroll_path)],
        input=record + "\n",
        capture_output=True,
        text=True,
        shell=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == run(record) + "\n"


def test_script_entry_point_without_trailing_newline(run, payroll_path):  # 1.3
    record = "EMP0029999999"
    proc = subprocess.run(
        [sys.executable, str(payroll_path)],
        input=record,
        capture_output=True,
        text=True,
        shell=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == run(record) + "\n"


@pytest.fixture(scope="module")
def tree(payroll_path):
    return ast.parse(payroll_path.read_text(encoding="utf-8"))


def test_only_stdlib_imports(tree):  # 1.4
    stdlib = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import"
            assert node.module.split(".")[0] in stdlib, node.module


def test_no_float_literals_or_float_calls(tree):  # 3.2
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float), f"float literal line {node.lineno}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != "float", f"float() call line {node.lineno}"


def test_run_is_exposed(tree, run):  # 1.1
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"]
    assert len(defs) == 1
    assert [a.arg for a in defs[0].args.args] == ["record"]
    assert callable(run)
    assert isinstance(run("EMP0010001005"), str)
