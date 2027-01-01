import time

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from ai_project.cli import main  # noqa: E402
from ai_project.server import app as app_module  # noqa: E402
from ai_project.server.app import create_app  # noqa: E402
from ai_project.server.security import RateLimiter  # noqa: E402

BODY = {"task_id": "architecture", "pace": 0}


def make(tmp_path, **kw):
    return TestClient(create_app(tmp_path, catalog_size=1, web_dir=tmp_path / "none", **kw))


def test_a_caller_cannot_choose_where_the_server_sends_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    built = []
    monkeypatch.setattr(app_module, "make_provider", lambda *a, **k: built.append(a))
    monkeypatch.setattr(app_module, "_model_providers", lambda: [{"spec": "mock", "label": "m"}])
    with make(tmp_path) as c:
        for spec in ("openai:x@http://evil.example/v1", "vllm:x@http://169.254.169.254/",
                     "openai:gpt", "hf:some/model"):
            response = c.post("/api/sessions", json={**BODY, "provider": spec})
            assert response.status_code == 400 and "not offered" in response.json()["detail"]
    assert built == []


def test_the_operator_can_offer_a_provider_without_showing_its_address(tmp_path):
    spec = "openai:my-model@http://10.0.0.5/v1"
    with make(tmp_path, extra_providers=[spec]) as c:
        offered = {p["spec"]: p["label"] for p in c.get("/api/providers").json()}
    assert offered[spec] == "openai:my-model"


def test_token_is_needed_everywhere(tmp_path):
    with make(tmp_path, token="s3cret") as c:
        assert c.get("/api/health").status_code == 401
        assert c.get("/").status_code == 401
        assert c.get("/api/health?token=s3cret").status_code == 401  # only "/" takes it in the URL
        assert c.post("/api/sessions", json=BODY).status_code == 401
        assert c.get("/", params={"token": "wrong"}).status_code == 401
        with pytest.raises(WebSocketDisconnect), c.websocket_connect("/ws/sessions/x") as ws:
            ws.receive_json()
        bearer = {"Authorization": "Bearer s3cret"}
        assert c.get("/api/health", headers=bearer).status_code == 200


def test_opening_the_link_once_signs_the_browser_in(tmp_path):
    with make(tmp_path, token="s3cret") as c:
        response = c.get("/", params={"token": "s3cret"}, follow_redirects=False)
        assert response.status_code == 303 and response.headers["location"] == "/"
        cookie = response.headers["set-cookie"]
        assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
        assert c.get("/api/health").status_code == 200
        session = c.post("/api/sessions", json=BODY).json()["id"]
        with c.websocket_connect(f"/ws/sessions/{session}") as ws:
            assert ws.receive_json()["type"] == "board"


def test_other_sites_and_host_names_are_refused(tmp_path):
    with make(tmp_path, allowed_hosts=["testserver"]) as c:
        evil = {"Origin": "https://evil.example"}
        assert c.post("/api/sessions", json=BODY, headers=evil).status_code == 403
        with pytest.raises(WebSocketDisconnect), \
                c.websocket_connect("/ws/sessions/x", headers=evil) as ws:
            ws.receive_json()
        assert c.post("/api/sessions", json=BODY,
                      headers={"Origin": "http://testserver"}).status_code == 201
        assert c.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_large_bodies_are_refused(tmp_path):
    with make(tmp_path) as c:
        assert c.post("/api/sessions", content=b"x" * 40_000).status_code == 413
        assert c.post("/api/sessions", content=iter([b"x"])).status_code == 411


def test_security_headers(tmp_path):
    with make(tmp_path) as c:
        headers = c.get("/api/health").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


def test_session_rate_limit(tmp_path):
    with make(tmp_path, sessions_per_minute=2) as c:
        codes = [c.post("/api/sessions", json=BODY).status_code for _ in range(3)]
    assert codes == [201, 201, 429]


def test_running_sessions_are_capped_and_time_out(tmp_path):
    paused = {**BODY, "start_paused": True}
    with make(tmp_path, max_running=1, max_minutes=0.5 / 60) as c:
        first = c.post("/api/sessions", json=paused).json()["id"]
        assert c.post("/api/sessions", json=paused).status_code == 429
        deadline = time.time() + 5
        while c.get(f"/api/sessions/{first}").json()["state"] == "running":
            assert time.time() < deadline, "a paused session was never stopped"
            time.sleep(0.05)
        assert c.post("/api/sessions", json=BODY).status_code == 201


def test_rate_limiter_window():
    now = [0.0]
    limiter = RateLimiter(2, window=60, clock=lambda: now[0])
    assert [limiter.allow("a"), limiter.allow("a"), limiter.allow("a")] == [True, True, False]
    assert limiter.allow("b")
    now[0] = 61
    assert limiter.allow("a")


def test_serving_to_other_machines_needs_a_token(monkeypatch):
    monkeypatch.delenv("BB_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="access token"):
        main(["serve", "--host", "0.0.0.0"])
