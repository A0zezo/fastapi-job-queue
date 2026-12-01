# fastapi-job-queue

A small in-process background job queue API with FastAPI: submit jobs, poll status, cancel queued jobs, get aggregate stats. Worker threads consume a bounded queue; failures are captured on the job record instead of crashing the worker.

## API

- `POST /jobs` `{kind, n}` -> 202 `{id, status}` (kinds: `sum`, `sleep`, `fail`; 429 when the queue is full)
- `GET /jobs/{id}` -> job record with `status`, `result`, `error`
- `DELETE /jobs/{id}` -> cancels a queued job; 409 if it already started or finished
- `GET /stats` -> counts by status plus queue depth

## Real output (python demo.py, drives the app through TestClient)

```
sum    done    result=500500 error=None
sum    done    result=500500 error=None
sum    done    result=500500 error=None
fail   failed  result=None error=requested failure
bad kind -> 422
unknown id -> 404
cancel finished job -> 409
stats: {'jobs': {'done': 3, 'failed': 1}, 'queue_depth': 0}
```

## Honest limits

- In-memory only: jobs and queue die with the process. No persistence, no retries, no priority, no distributed workers. It is a teaching-grade queue, not Celery.
- Job kinds are fixed demos (`sum`, `sleep`, `fail`); `fail` exists to show error capture.
- State is guarded by a single lock; fine for demos, not tuned for throughput.

## Run

```
pip install -r requirements.txt
python demo.py            # in-process via TestClient, no server needed
python -m pytest -q       # 5 tests
uvicorn app:app --reload  # serve for real
```
