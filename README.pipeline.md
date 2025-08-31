# CVAT Pipelines: Two‑Stage Detection + Classification

This document describes the new Pipelines feature that orchestrates a two‑stage logo detection + classification workflow in CVAT.

- Stage 1: train and infer a single‑class detector (e.g., YOLO "logo_any").
- Stage 2: crop detections and train a brand classifier.
- Orchestrate runs, track status/metrics/artifacts, and expose REST endpoints.

The implementation is incremental. This README captures what works now and what’s planned next.

## Quick Start (Dev)

1) Build and start services (dev stack)

```bash
docker compose -f docker-compose.yml \
  -f docker-compose.dev.yml \
  -f components/serverless/docker-compose.serverless.yml \
  -f docker-compose.local-override.yml up -d --build cvat_server cvat_worker_annotation
```

2) Apply migrations inside the backend container

```bash
docker exec -it cvat_server bash -lc 'python3 manage.py migrate'
docker exec -it cvat_server bash -lc 'python3 manage.py showmigrations pipelines'
# Expect: [X] 0001_initial
```

3) Create an account and a token (for API auth)

```bash
# Create a superuser interactively (or use your existing account)
docker exec -it cvat_server bash -lc 'python3 manage.py createsuperuser'

# Print/Get a token for your user (replace <username>)
docker exec -it cvat_server bash -lc "python3 - << 'PY'\nimport os, django\nos.environ.setdefault('DJANGO_SETTINGS_MODULE','cvat.settings.base')\ndjango.setup()\nfrom django.contrib.auth import get_user_model\nfrom rest_framework.authtoken.models import Token\nUser=get_user_model()\nu=User.objects.get(username='<username>')\nt,_=Token.objects.get_or_create(user=u)\nprint(t.key)\nPY"
```

4) Sanity check routing

```bash
# Router has no trailing slash configured for this app
curl -i http://localhost:8080/api/pipelines/two-stage    # should be 401 (auth required)
```

## What Works Now (MVP scaffolding)

- API endpoints (authenticated):
  - POST `/api/pipelines/two-stage/train` → create a `Pipeline` (scoped to `task` if valid) and a `PipelineRun`.
  - GET `/api/pipelines/two-stage/{run_id}/status` → return run state/metrics/artifacts.
  - POST `/api/pipelines/two-stage/{run_id}/evaluate` → update `metrics` (placeholder).
  - GET `/api/pipelines/two-stage` and GET `/api/pipelines/two-stage/{run_id}` (basic list/retrieve scaffolding).
- Task queue:
  - Enqueue to RQ "annotation" queue when available.
  - Robust fallback: synchronous execution if RQ not available or enqueue fails (useful in dev).
- Safety:
  - Validates `task_id` against `engine.Task`; if not found, creates a global pipeline (no FK) to avoid integrity errors.
- Admin:
  - Models registered and visible in Django admin.
- Migrations:
  - Initial schema shipped and applied.

Current behavior of the worker is a stub: it marks the run as `running` and quickly `completed`, filling placeholder `metrics`/`artifacts`.

## What’s Planned Next

- Stage 1: real YOLO training on exported CVAT dataset, store detector weights + metrics.
- Stage 1.5: inference on splits to produce crops.
- Stage 2: brand classifier training and metrics.
- End‑to‑end evaluation and metrics aggregation.
- Prediction persistence (separate from GT) and fetch API for overlays.
- Artifact storage under `/data/models` (or MinIO/S3); signed URL support.
- GPU worker container and configuration.
- UI integration:
  - Task creation controls to enable two‑stage training + basic hyperparams.
  - Pipeline runs dashboard (status/logs/metrics).
  - Annotation overlay for predictions (brand label + score), with toggles.
- Docs and tests:
  - Developer docs, user tutorial, unit/integration/E2E tests, dashboards/analytics.

For the detailed roadmap and checklist, see `BMAD_Dev_Plan.md`.

## Architecture

- App: `cvat/apps/pipelines/`
  - Models: `models.py` → `Pipeline`, `PipelineRun`, `ModelArtifact`.
  - Admin: `admin.py` registers models.
  - API: `views.py` (`TwoStagePipelineViewSet`), `serializers.py` (`PipelineRunSerializer`).
  - URLs: `urls.py` uses DRF router without trailing slash; included under `/api/` in `cvat/urls.py`.
  - Tasks: `tasks.py` provides `train_two_stage` (stub) and `queue_two_stage_train` (RQ enqueue with sync fallback).
- Routing:
  - `cvat/urls.py` conditionally includes `cvat.apps.pipelines.urls` when app is installed.
  - Base path: `/api/pipelines/` + router: `two-stage`.
- Auth & permissions:
  - DRF Token/Session auth; default permission `IsAuthenticated` (+ policy enforcer) per `cvat/settings/base.py`.
- Queues:
  - Uses existing RQ config and the `annotation` queue.

## Data Model

- `Pipeline`
  - `name: str`, `type: str` (default: `two_stage`)
  - `project: FK engine.Project (nullable)`, `task: FK engine.Task (nullable)`
  - `created_by: FK user`, `created_at: datetime`
- `PipelineRun`
  - `pipeline: FK Pipeline`, `status: queued|running|failed|completed`
  - `params: JSON`, `metrics: JSON`, `artifacts: JSON`
  - `created_at`, `started_at?`, `finished_at?`
- `ModelArtifact`
  - `pipeline: FK Pipeline`, `kind: detector|classifier`, `path: str`, `metrics: JSON`, `created_at`

See `cvat/apps/pipelines/models.py` for full definitions.

## REST API

Base: `http://localhost:8080/api/pipelines/two-stage` (no trailing slash)

- Start training (stub)

```bash
curl -s -X POST \
  -H "Authorization: Token <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"task_id": 1, "notes": "dev test"}' \
  http://localhost:8080/api/pipelines/two-stage/train
```

Response (example):

```json
{
  "id": 1,
  "pipeline": 1,
  "status": "queued",
  "params": {"task_id": 1, "notes": "dev test"},
  "metrics": {},
  "artifacts": {},
  "created_at": "2025-08-31T06:56:19.235942Z",
  "started_at": null,
  "finished_at": null
}
```

- Get status

```bash
curl -s -H "Authorization: Token <TOKEN>" \
  http://localhost:8080/api/pipelines/two-stage/1/status
```

- Evaluate (placeholder: updates metrics)

```bash
curl -s -X POST \
  -H "Authorization: Token <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"metrics": {"detector": {"ap50": 0.42}, "classifier": {"acc": 0.90}}}' \
  http://localhost:8080/api/pipelines/two-stage/1/evaluate
```

- List / Retrieve (basic)

```bash
# List (empty scaffolding)
curl -s -H "Authorization: Token <TOKEN>" http://localhost:8080/api/pipelines/two-stage

# Retrieve mirrors status on GET
docker exec -it cvat_server bash -lc "curl -s -H 'Authorization: Token <TOKEN>' http://localhost:8080/api/pipelines/two-stage/1"
```

### Serializer: PipelineRun

Fields (see `cvat/apps/pipelines/serializers.py`):

```json
{
  "id": number,
  "pipeline": number,
  "status": "queued" | "running" | "failed" | "completed",
  "params": object,
  "metrics": object,
  "artifacts": object,
  "created_at": string,
  "started_at": string | null,
  "finished_at": string | null
}
```

## Configuration & Environment

- RQ queues preconfigured in `cvat/settings/base.py` (uses in‑memory Redis).
- Planned flags (to be introduced during Phase 2+):
  - `CVAT_PIPELINES_ENABLED` → feature flagging
  - `PIPELINES_STORAGE_URI` → artifacts location (e.g., file://, s3://)
  - `GPU_ENABLED` → enable GPU worker/paths

## UI Integration (Planned)

- Task creation: two‑stage training toggle with basic hyperparams + split.
- Runs dashboard: status/logs/metrics and links to artifacts.
- Annotation overlay: predictions with brand label + score, color by brand.

## Troubleshooting

- 401 Unauthorized: Ensure you pass a valid token header: `Authorization: Token <TOKEN>`.
- 404 Not Found: Use no trailing slash for these endpoints. Base is `/api/pipelines/two-stage`.
- App not found during migrate: Rebuild/restart containers so `cvat.apps.pipelines` is installed.
- RQ not running: The job will run synchronously in the web process (by design for dev).
- Invalid `task_id`: The run will proceed as a global pipeline (no FK) to avoid DB integrity errors.

## Contributing & Roadmap

- Consult `BMAD_Dev_Plan.md` (end of file has a comprehensive checklist of completed and planned items).
- Preferred contribution order:
  1) Real Stage 1 training/export/inference
  2) Stage 2 classification + E2E metrics
  3) Prediction persistence + fetch API
  4) GPU worker + artifacts storage
  5) UI wiring + dashboards + tests

## File Map

- `cvat/apps/pipelines/models.py`
- `cvat/apps/pipelines/serializers.py`
- `cvat/apps/pipelines/views.py`
- `cvat/apps/pipelines/urls.py`
- `cvat/apps/pipelines/tasks.py`
- `cvat/apps/pipelines/admin.py`
- `cvat/urls.py` (conditional include of pipelines URLs)
