"""Small in-process job queue API: submit, poll, cancel. Worker threads, bounded queue."""
from __future__ import annotations
import queue, threading, time, uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="job-queue")
JOBS: dict[str, dict] = {}
Q: "queue.Queue[str]" = queue.Queue(maxsize=100)
LOCK = threading.Lock()


class JobIn(BaseModel):
    kind: str = Field(pattern="^(sum|sleep|fail)$")
    n: int = Field(default=10, ge=0, le=10_000_000)


def run(job: dict):
    if job["kind"] == "sum":
        return sum(range(job["n"] + 1))
    if job["kind"] == "sleep":
        time.sleep(min(job["n"], 5) / 1000)
        return "slept"
    raise RuntimeError("requested failure")


def worker():
    while True:
        jid = Q.get()
        with LOCK:
            job = JOBS[jid]
            if job["status"] == "cancelled":
                Q.task_done(); continue
            job["status"] = "running"
        try:
            res = run(job)
            with LOCK:
                job.update(status="done", result=res)
        except Exception as e:  # noqa: BLE001
            with LOCK:
                job.update(status="failed", error=str(e))
        Q.task_done()


def start_workers(n: int = 2):
    for _ in range(n):
        threading.Thread(target=worker, daemon=True).start()


@app.on_event("startup")
def _startup():
    start_workers()


@app.post("/jobs", status_code=202)
def submit(body: JobIn):
    jid = uuid.uuid4().hex[:12]
    job = {"id": jid, "kind": body.kind, "n": body.n, "status": "queued", "result": None, "error": None}
    with LOCK:
        JOBS[jid] = job
    try:
        Q.put_nowait(jid)
    except queue.Full:
        with LOCK:
            del JOBS[jid]
        raise HTTPException(429, "queue is full")
    return {"id": jid, "status": "queued"}


@app.get("/jobs/{jid}")
def status(jid: str):
    with LOCK:
        if jid not in JOBS:
            raise HTTPException(404, "unknown job")
        return dict(JOBS[jid])


@app.delete("/jobs/{jid}")
def cancel(jid: str):
    with LOCK:
        job = JOBS.get(jid)
        if job is None:
            raise HTTPException(404, "unknown job")
        if job["status"] != "queued":
            raise HTTPException(409, f"cannot cancel a {job['status']} job")
        job["status"] = "cancelled"
        return {"id": jid, "status": "cancelled"}


@app.get("/stats")
def stats():
    with LOCK:
        counts: dict[str, int] = {}
        for j in JOBS.values():
            counts[j["status"]] = counts.get(j["status"], 0) + 1
    return {"jobs": counts, "queue_depth": Q.qsize()}
