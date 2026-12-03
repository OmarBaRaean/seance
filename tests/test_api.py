"""HTTP API and MCP endpoint tests (engine/api.py, mcp_server/)."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import engine.api as api

PAYROLL_OK = (Path(__file__).parent / "fixtures" / "payroll_reference.py").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client():
    # One client for the module: the MCP session manager can start only once per process.
    saved = api.TOKEN, api.ALLOW_UNAUTHENTICATED_UPLOADS
    api.TOKEN, api.ALLOW_UNAUTHENTICATED_UPLOADS = "test-token", False
    with TestClient(api.app) as c:
        yield c
    api.TOKEN, api.ALLOW_UNAUTHENTICATED_UPLOADS = saved


AUTH = {"Authorization": "Bearer test-token"}


def test_board_is_served_at_the_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "/api/diff/stream" in r.text


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "THE SPIRITS ARE LISTENING"
    assert body["cobc"].startswith("cobc")


def test_programs_lists_payroll_with_its_layout_and_planted_bug(client):
    programs = {p["name"]: p for p in client.get("/api/programs").json()}
    payroll = programs["payroll"]
    assert [f["name"] for f in payroll["record"]["fields"]] == ["IN-EMP-ID", "IN-GROSS"]
    assert payroll["record"]["record_width"] == 13
    planted = {t["path"]: t for t in payroll["translations"]}
    assert planted["programs/planted/p2_bankers.py"]["kind"] == "planted"
    assert planted["programs/planted/p2_bankers.py"]["label"].startswith("Planted bug 2: ROUNDED")


def test_pic(client):
    body = client.post("/api/pic", json={"pic": "S9(5)V99"}).json()
    assert body["signed"] and body["int_digits"] == 5 and body["dec_digits"] == 2
    assert body["max_value"] == "99999.99"
    assert client.post("/api/pic", json={"pic": "9(3)P"}).status_code == 400


def test_run_cobol_known_answer(client):
    body = client.post("/api/cobol/run", json={"program": "payroll", "record": "EMP0010001005"}).json()
    assert body["output"] == "EMP001 00010.05 00001.01 00009.04"


def test_run_python_repo_translation(client):
    body = client.post(
        "/api/python/run", json={"translation": "programs/planted/p2_bankers.py", "record": "EMP0010001005"}
    ).json()
    assert body["output"] == "EMP001 00010.05 00001.00 00009.05"  # banker's rounding


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/cobol/run", {"program": "../../etc", "record": "x"}),
        ("/api/python/run", {"translation": "engine/api.py", "record": "x"}),
        ("/api/python/run", {"translation": "programs/../engine/api.py", "record": "x"}),
        ("/api/diff", {"program": "payroll", "examples": 5000}),
    ],
)
def test_rejects_paths_outside_programs_and_bad_limits(client, path, payload):
    assert client.post(path, json=payload).status_code in (400, 422)


def test_uploads_need_the_token(client):
    payload = {"python": "def run(r):\n    return r\n", "record": "x"}
    assert client.post("/api/python/run", json=payload).status_code == 401
    assert client.post("/api/python/run", json=payload, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/api/python/run", json=payload, headers=AUTH).json()["output"] == "x"


def test_diff_rejects_planted_bug(client):
    body = client.post(
        "/api/diff", json={"program": "payroll", "translation": "programs/planted/p2_bankers.py", "examples": 300}
    ).json()
    assert body["resurrected"] is False
    assert body["cobol_output"] != body["python_output"]
    assert "REJECTED" in body["summary"]


def test_diff_resurrects_uploaded_correct_translation(client):
    body = client.post(
        "/api/diff", json={"program": "payroll", "python": PAYROLL_OK, "examples": 200}, headers=AUTH
    ).json()
    assert body["resurrected"] is True, body["summary"]
    assert body["python_file"] == "<uploaded Python>"


def test_uploaded_infinite_loop_is_a_mismatch_not_a_hang(client):
    body = client.post(
        "/api/diff",
        json={"program": "payroll", "python": "def run(r):\n    while True:\n        pass\n", "examples": 2},
        headers=AUTH,
    ).json()
    assert body["resurrected"] is False
    assert "TranslationTimeout" in body["python_output"]


def test_uploaded_source_that_fails_to_import_is_a_400(client):
    r = client.post("/api/diff", json={"program": "payroll", "python": "def run(:\n", "examples": 2}, headers=AUTH)
    assert r.status_code == 400 and "SyntaxError" in r.json()["detail"]


def test_diff_stream_sends_progress_then_verdict(client):
    events = []
    with client.stream(
        "GET", "/api/diff/stream",
        params={"program": "payroll", "translation": "programs/planted/p2_bankers.py", "examples": 300},
    ) as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        event = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line.removeprefix("event: ")
            elif line.startswith("data: "):
                events.append((event, json.loads(line.removeprefix("data: "))))
    assert events[0][0] == "start"
    assert events[-1][0] == "verdict"
    assert events[-1][1]["resurrected"] is False


def _read_events(response) -> list[tuple[str, dict]]:
    events, event = [], None
    for line in response.iter_lines():
        if line.startswith("event: "):
            event = line.removeprefix("event: ")
        elif line.startswith("data: "):
            events.append((event, json.loads(line.removeprefix("data: "))))
    return events


PAYROLL_CBL = (Path(__file__).parent.parent / "programs" / "payroll" / "payroll.cbl").read_text(encoding="utf-8")
PLANTED_P2 = (Path(__file__).parent.parent / "programs" / "planted" / "p2_bankers.py").read_text(encoding="utf-8")


def test_post_stream_needs_the_token_for_uploads(client):
    body = {"cobol": PAYROLL_CBL, "python": PAYROLL_OK, "examples": 5}
    assert client.post("/api/diff/stream", json=body).status_code == 401
    assert client.post("/api/diff/stream", json=body, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_post_stream_resurrects_an_uploaded_pair(client):
    body = {"cobol": PAYROLL_CBL, "python": PAYROLL_OK, "examples": 200}
    with client.stream("POST", "/api/diff/stream", json=body, headers=AUTH) as r:
        assert r.status_code == 200
        events = _read_events(r)
    assert events[0] == ("start", {"program": "<uploaded COBOL>", "translation": "<uploaded Python>", "planned": 200})
    verdict = events[-1]
    assert verdict[0] == "verdict" and verdict[1]["resurrected"] is True, verdict
    assert verdict[1]["cobol_file"] == "<uploaded COBOL>"


def test_post_stream_rejects_an_uploaded_planted_bug(client):
    body = {"cobol": PAYROLL_CBL, "python": PLANTED_P2, "examples": 300}
    with client.stream("POST", "/api/diff/stream", json=body, headers=AUTH) as r:
        events = _read_events(r)
    assert events[-1][0] == "verdict" and events[-1][1]["resurrected"] is False


def test_post_stream_bad_input_is_a_plain_400(client):
    assert client.post("/api/diff/stream", json={"python": "x", "examples": 2}, headers=AUTH).status_code == 400
    big = {"cobol": PAYROLL_CBL, "python": "#" * 200_000, "examples": 2}
    assert client.post("/api/diff/stream", json=big, headers=AUTH).status_code == 400


def test_post_stream_uncompilable_cobol_is_an_error_event(client):
    body = {"cobol": "THIS IS NOT COBOL", "python": PAYROLL_OK, "examples": 2}
    with client.stream("POST", "/api/diff/stream", json=body, headers=AUTH) as r:
        events = _read_events(r)
    last_event, data = events[-1]
    assert last_event == "error" or data.get("error"), events


def test_mcp_endpoint_needs_the_token(client):
    assert client.post("/mcp", json={}).status_code == 401


def test_mcp_lists_the_ghost_tools(client):
    headers = {**AUTH, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    init = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    }
    assert client.post("/mcp", json=init, headers=headers).status_code == 200
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                    headers={**headers, "MCP-Protocol-Version": "2025-06-18"})
    names = {t["name"] for t in r.json()["result"]["tools"]}
    assert {"parse_pic", "run_cobol", "run_python", "run_diff", "list_programs"} <= names
