import time
from fastapi.testclient import TestClient
import app as m

with TestClient(m.app) as c:
    ids = [c.post("/jobs", json={"kind": "sum", "n": 1000}).json()["id"] for _ in range(3)]
    ids.append(c.post("/jobs", json={"kind": "fail"}).json()["id"])
    for _ in range(50):
        if all(c.get(f"/jobs/{i}").json()["status"] in ("done", "failed") for i in ids):
            break
        time.sleep(0.02)
    for i in ids:
        j = c.get(f"/jobs/{i}").json()
        print(f"{j['kind']:<6} {j['status']:<7} result={j['result']} error={j['error']}")
    print("bad kind ->", c.post("/jobs", json={"kind": "rm"}).status_code)
    print("unknown id ->", c.get("/jobs/nope").status_code)
    print("cancel finished job ->", c.delete(f"/jobs/{ids[0]}").status_code)
    print("stats:", c.get("/stats").json())
