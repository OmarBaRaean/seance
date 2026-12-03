"""Worker process for an untrusted Python translation (see engine/py_sandbox.py).

Protocol: one JSON value per line.
  parent -> worker : the input record (a JSON string)
  worker -> parent : {"out": "..."} or {"exc": "ValueError", "msg": "..."}
The first line the worker sends is {"ready": true} or {"fatal": "..."}.

Anything the translation prints goes to stderr, so it cannot corrupt the protocol.
"""

import importlib.util
import json
import os
import sys


def main() -> None:
    reply = os.fdopen(os.dup(1), "w", buffering=1, encoding="utf-8")
    requests = os.fdopen(os.dup(0), "r", encoding="utf-8")
    os.dup2(2, 1)  # the translation's own print() calls land on stderr
    sys.stdout = sys.stderr
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)  # and it cannot read our requests from stdin
    sys.stdin = open(os.devnull, encoding="utf-8")

    def send(obj: dict) -> None:
        reply.write(json.dumps(obj) + "\n")
        reply.flush()

    try:
        spec = importlib.util.spec_from_file_location("seance_translation", sys.argv[1])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except BaseException as exc:  # SyntaxError, ImportError, sys.exit() at import...
        send({"fatal": f"cannot import translation: {type(exc).__name__}: {exc}"})
        return
    run = getattr(module, "run", None)
    if not callable(run):
        send({"fatal": "translation has no run(record) function"})
        return
    send({"ready": True})

    for line in requests:
        record = json.loads(line)
        try:
            send({"out": str(run(record))})
        except Exception as exc:
            send({"exc": type(exc).__name__, "msg": str(exc)})


if __name__ == "__main__":
    main()
