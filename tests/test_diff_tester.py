import json
from decimal import Decimal

from engine.diff_tester import interrogate, main
from engine.sarif import to_sarif


def test_reference_translation_is_resurrected(root):
    v = interrogate(root / "programs/payroll/payroll.cbl", root / "tests/fixtures/payroll_reference.py", examples=300)
    assert v.error is None
    assert v.resurrected, v.summary()
    assert v.inputs_tried == 300


def test_bankers_rounding_is_caught_and_shrunk(root):
    v = interrogate(root / "programs/payroll/payroll.cbl", root / "programs/planted/p2_bankers.py", examples=300)
    assert not v.resurrected, v.summary()
    assert v.error is None
    # The shrunk input is a half-cent tax case; COBOL rounds it up, Python down.
    gross = Decimal(v.counterexample_fields["IN-GROSS"])
    assert v.cobol_output != v.python_output
    assert gross > 0
    tax_columns = slice(16, 24)  # OUT-TAX PIC 9(5).99 sits after "EMP-ID GROSS "
    cobol_tax = Decimal(v.cobol_output[tax_columns])
    python_tax = Decimal(v.python_output[tax_columns])
    assert cobol_tax - python_tax == Decimal("0.01")


def test_crashing_translation_is_a_mismatch(root, tmp_path):
    bad = tmp_path / "crash.py"
    bad.write_text("def run(record):\n    raise ValueError('oops')\n")
    v = interrogate(root / "programs/payroll/payroll.cbl", bad, examples=10)
    assert not v.resurrected
    assert v.python_output.startswith("<python crashed: ValueError")


def test_missing_run_function_is_reported(root, tmp_path):
    bad = tmp_path / "norun.py"
    bad.write_text("x = 1\n")
    v = interrogate(root / "programs/payroll/payroll.cbl", bad, examples=10)
    assert v.error and "run(record)" in v.error


def test_cli_exit_codes_and_sarif(root, tmp_path, capsys):
    cbl = str(root / "programs/payroll/payroll.cbl")
    sarif_path = tmp_path / "ghost.sarif"
    assert main(["--cobol", cbl, "--python", str(root / "tests/fixtures/payroll_reference.py"), "--examples", "50"]) == 0
    code = main(["--cobol", cbl, "--python", str(root / "programs/planted/p2_bankers.py"),
                 "--examples", "300", "--sarif", str(sarif_path)])
    assert code == 1
    sarif = json.loads(sarif_path.read_text())
    [result] = sarif["runs"][0]["results"]
    assert result["ruleId"] == "ghost-mismatch"
    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "programs/planted/p2_bankers.py"
    assert "REJECTED" in capsys.readouterr().out


def test_sarif_is_empty_when_all_agree(root):
    v = interrogate(root / "programs/payroll/payroll.cbl", root / "tests/fixtures/payroll_reference.py", examples=20)
    assert to_sarif([v], root)["runs"][0]["results"] == []
