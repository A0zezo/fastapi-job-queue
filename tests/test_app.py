import time
from fastapi.testclient import TestClient
import app as m


def wait(c, jid, tries=100):
    for _ in range(tries):
        j = c.get(f"/jobs/{jid}").json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(0.02)
    raise AssertionError("timeout")


def test_sum_job():
    with TestClient(m.app) as c:
        r = c.post("/jobs", json={"kind": "sum", "n": 100})
        assert r.status_code == 202
        j = wait(c, r.json()["id"])
        assert j["status"] == "done" and j["result"] == 5050


def test_failure_is_captured():
    with TestClient(m.app) as c:
        j = wait(c, c.post("/jobs", json={"kind": "fail"}).json()["id"])
        assert j["status"] == "failed" and "requested failure" in j["error"]


def test_validation_and_404():
    with TestClient(m.app) as c:
        assert c.post("/jobs", json={"kind": "rm"}).status_code == 422
        assert c.post("/jobs", json={"kind": "sum", "n": -1}).status_code == 422
        assert c.get("/jobs/missing").status_code == 404
        assert c.delete("/jobs/missing").status_code == 404


def test_cancel_queued_and_conflict():
    jid = "manual000001"
    m.JOBS[jid] = {"id": jid, "kind": "sum", "n": 1, "status": "queued", "result": None, "error": None}
    with TestClient(m.app) as c:
        assert c.delete(f"/jobs/{jid}").json()["status"] == "cancelled"
        m.JOBS[jid]["status"] = "done"
        assert c.delete(f"/jobs/{jid}").status_code == 409


def test_stats_shape():
    with TestClient(m.app) as c:
        s = c.get("/stats").json()
        assert "jobs" in s and "queue_depth" in s
