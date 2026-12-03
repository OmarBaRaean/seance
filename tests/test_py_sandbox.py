"""The sandbox that runs uploaded Python translations (engine/py_sandbox.py)."""

import pytest

from engine.py_sandbox import PythonSandbox, SandboxError, TranslationTimeout


def test_runs_and_keeps_state_between_calls():
    src = "calls = 0\ndef run(r):\n    global calls\n    calls += 1\n    return f'{r}:{calls}'\n"
    with PythonSandbox(src) as run:
        assert run("a") == "a:1"
        assert run("b") == "b:2"


def test_prints_and_stdin_reads_cannot_corrupt_the_protocol():
    src = "import sys\nprint('noise')\nsys.stdin.readline()\ndef run(r):\n    print('more noise')\n    return r.upper()\n"
    with PythonSandbox(src) as run:
        assert run("abc") == "ABC"


def test_exception_keeps_its_class_name():
    with PythonSandbox("def run(r):\n    raise ValueError('bad gross')\n") as run:
        with pytest.raises(Exception) as info:
            run("x")
    assert type(info.value).__name__ == "ValueError"
    assert "bad gross" in str(info.value)


def test_timeout_then_recovers():
    src = "def run(r):\n    if r == 'hang':\n        while True:\n            pass\n    return r\n"
    with PythonSandbox(src, call_timeout=0.5) as run:
        with pytest.raises(TranslationTimeout):
            run("hang")
        assert run("ok") == "ok"  # a fresh worker took over


def test_worker_exit_is_reported_and_recovers():
    src = "import os\ndef run(r):\n    if r == 'die':\n        os._exit(3)\n    return r\n"
    with PythonSandbox(src) as run:
        with pytest.raises(Exception) as info:
            run("die")
        assert type(info.value).__name__ == "WorkerDied"
        assert run("ok") == "ok"


@pytest.mark.parametrize(
    "src,message",
    [("def run(:\n", "SyntaxError"), ("x = 1\n", r"no run\(record\)"), ("import sys\nsys.exit(0)\n", "SystemExit")],
)
def test_bad_sources_fail_to_load(src, message):
    with pytest.raises(SandboxError, match=message):
        with PythonSandbox(src):
            pass


def test_memory_limit():
    src = "def run(r):\n    x = bytearray(2 * 1024 ** 3)\n    return 'allocated'\n"
    with PythonSandbox(src) as run:
        with pytest.raises(Exception) as info:
            run("x")
    assert type(info.value).__name__ in ("MemoryError", "WorkerDied")
