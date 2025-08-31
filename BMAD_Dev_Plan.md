# BMAD Plan: Two‑Stage Detection + Classification in CVAT

This plan integrates a two-stage pipeline (single-class detector + per-crop classifier) into your CVAT-based repo. Paths reference your codebase.

## Break Down

- **Backend (Django + RQ workers)**
  - **New app**: `cvat/apps/pipelines/` (models, serializers, views, urls, tasks).
  - **Models (DB tables)**:
    - `Pipeline` (project/task scope, type=two_stage).
    - `PipelineRun` (status, params, metrics, artifacts, timestamps).
    - `ModelArtifact` (detector/classifier weights + metrics + storage URI).
    - `Prediction` (optional: store predictions per task/job separate from GT).
  - **Tasks/Workers (RQ)**:
    - Stage 1: train detector (Ultralytics YOLO single class `logo_any`).
    - Stage 1.5: infer + crop detections to build classification dataset.
    - Stage 2: train classifier (Ultralytics classify or PyTorch Lightning).
    - Stage 2.5: end‑to‑end evaluation and artifact/metrics publish.
  - **REST API (DRF)**:
    - Start/stop runs, get status/logs, fetch metrics, list artifacts, fetch predictions.
  - **Model registry/storage**:
    - Store artifacts under `/data/models/` (volume) or S3/MinIO with signed URLs.
  - **Config**:
    - Enable app in `cvat/settings/base.py`.
    - Env flags: `CVAT_PIPELINES_ENABLED`, `PIPELINES_STORAGE_URI`, `GPU_ENABLED`.
    - Compose GPU worker container with NVIDIA runtime.

- **Frontend/UI (React/Redux in `cvat-ui/`)**
  - **Task creation page**: add “Two‑Stage Training” card with toggles + hyperparams.
    - Files: `cvat-ui/src/components/create-task-page/create-task-content.tsx`,
      `cvat-ui/src/containers/create-task-page/create-task-page.tsx`.
  - **Annotation viewer overlay**: show brand label+score on `logo_any` boxes.
    - Files: `cvat-ui/src/components/annotation-page/annotation-page.tsx`,
      `cvat-ui/src/containers/annotation-page/annotation-page.tsx`,
      `cvat-ui/src/actions/annotation-actions.ts`,
      `cvat-ui/src/reducers/annotation-reducer.ts`.
  - **Results dashboard**: new route for pipeline runs (status, logs, metrics).
    - New: `cvat-ui/src/components/pipelines/two-stage-dashboard.tsx`,
      `cvat-ui/src/actions/pipelines-actions.ts`,
      `cvat-ui/src/reducers/pipelines-reducer.ts`.

- **UX**
  - Clear flow: Create task → annotate `logo_any` → “Train two‑stage” → progress → results.
  - Retry/resume: reuse detector to retrain classifier only.
  - Error states: missing annotations, imbalance, no GPU, storage errors.
  - Status updates: polling or WS events for run status.

- **Dependencies**
  - Python: `torch`, `torchvision`, `ultralytics`, `opencv-python`, `scikit-learn`, optional `pytorch-lightning`, `pydantic`.
  - System: CUDA/NVIDIA runtime for GPU.
  - CVAT modules: `engine`, `dataset_manager`, `events`, `redis_handler`, optional `lambda_manager`.
  - DB: new tables + migrations.
  - Config: GPU worker compose service, volumes for datasets/models.

- **Blockers/Risks**
  - Annotation taxonomy alignment: single detection class (`logo_any`).
  - Long‑running jobs in main container → move to GPU worker.
  - Prediction storage separate from GT annotations.
  - Large binary artifacts → need durable storage and quotas.
  - UI performance for dense overlays.

## Map

- **Integration with CVAT**
  - Images → `engine.Task` → human annotations for `logo_any`.
  - Export via `dataset_manager` → training data for detector.
  - Train detector (RQ) → infer on splits to produce crops.
  - Build classification dataset → train classifier.
  - Evaluate both stages + end‑to‑end → store metrics/artifacts.
  - Publish predictions back to task (overlay or separate prediction layer).
  - Persist run metadata (`PipelineRun`) and assets (`ModelArtifact`).

- **Data Flow**
  - Input images → CVAT annotations → YOLO export → Stage1 train (weights+metrics)
    → Stage1 infer (boxes) → crops → Stage2 train (weights+metrics)
    → E2E eval → Predictions+metrics → UI.

- **UI insertion points**
  - Task creation form: enable two‑stage, dataset split, basic hyperparams.
  - Annotation viewer: toggle predictions overlay; color by brand.
  - Results dashboard: reachable from task details (“Pipeline Runs”).

- **Routing**
  - Backend: include `cvat/apps/pipelines/urls.py` in `cvat/urls.py`.
  - Frontend: new route `/tasks/:id/pipelines`.

## Apply

- **Technology choices**
  - Detector: Ultralytics YOLO v8+ (single class `logo_any`).
  - Classifier: Ultralytics classify (e.g., ResNet50) or Lightning.
  - Orchestration: RQ workers (existing CVAT stack).
  - Optional inference serving: Triton later; start with local PyTorch.
  - Storage: local volume (MVP), MinIO/S3 later.

- **Implementation plan**
  1. Backend app skeleton
     - Create `cvat/apps/pipelines/` with `models.py`, `serializers.py`, `views.py`, `urls.py`, `tasks.py`, `permissions.py`, `admin.py`, `migrations/`.
     - Add to `INSTALLED_APPS` in `cvat/settings/base.py`.
     - Include URLs in `cvat/urls.py`.

  2. Models (stubs)
     ```python
     # cvat/apps/pipelines/models.py
     from django.db import models
     from django.conf import settings

     class Pipeline(models.Model):
         TWO_STAGE = 'two_stage'
         TYPE_CHOICES = [(TWO_STAGE, 'Two-Stage Detection+Classification')]
         name = models.CharField(max_length=128)
         type = models.CharField(max_length=32, choices=TYPE_CHOICES, default=TWO_STAGE)
         project = models.ForeignKey('engine.Project', null=True, blank=True, on_delete=models.CASCADE)
         task = models.ForeignKey('engine.Task', null=True, blank=True, on_delete=models.CASCADE)
         created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
         created_at = models.DateTimeField(auto_now_add=True)

     class PipelineRun(models.Model):
         pipeline = models.ForeignKey(Pipeline, related_name='runs', on_delete=models.CASCADE)
         status = models.CharField(max_length=32, default='queued')  # queued|running|failed|completed
         params = models.JSONField(default=dict)
         metrics = models.JSONField(default=dict)
         artifacts = models.JSONField(default=dict)
         created_at = models.DateTimeField(auto_now_add=True)
         started_at = models.DateTimeField(null=True, blank=True)
         finished_at = models.DateTimeField(null=True, blank=True)

     class ModelArtifact(models.Model):
         pipeline = models.ForeignKey(Pipeline, on_delete=models.CASCADE)
         kind = models.CharField(max_length=32)  # detector|classifier
         path = models.CharField(max_length=512)
         metrics = models.JSONField(default=dict)
         created_at = models.DateTimeField(auto_now_add=True)
     ```

  3. API (stubs)
     ```python
     # cvat/apps/pipelines/urls.py
     from django.urls import path, include
     from rest_framework.routers import DefaultRouter
     from .views import TwoStagePipelineViewSet

     router = DefaultRouter()
     router.register('two-stage', TwoStagePipelineViewSet, basename='two-stage')

     urlpatterns = [path('api/pipelines/', include(router.urls))]
     ```

     ```python
     # cvat/apps/pipelines/views.py
     from rest_framework import viewsets, decorators, response, status
     from .models import PipelineRun
     from .serializers import PipelineRunSerializer
     from .tasks import queue_two_stage_train, queue_two_stage_eval

     class TwoStagePipelineViewSet(viewsets.ViewSet):
         @decorators.action(detail=False, methods=['post'])
         def train(self, request):
             run = queue_two_stage_train(request.data, user=request.user)
             return response.Response(PipelineRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)

         @decorators.action(detail=True, methods=['get'])
         def status(self, request, pk=None):
             run = PipelineRun.objects.get(pk=pk)
             return response.Response(PipelineRunSerializer(run).data)

         @decorators.action(detail=True, methods=['post'])
         def evaluate(self, request, pk=None):
             run = queue_two_stage_eval(pk, request.data)
             return response.Response(PipelineRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)
     ```

  4. Workers / tasks (stubs)
     ```python
     # cvat/apps/pipelines/tasks.py
     import subprocess
     from django.utils import timezone
     from .models import PipelineRun

     def _run(cmd):
         proc = subprocess.run(cmd, shell=True, check=True, text=True, capture_output=True)
         return proc.stdout

     def train_two_stage(run_id: int):
         run = PipelineRun.objects.get(pk=run_id)
         run.status, run.started_at = 'running', timezone.now(); run.save()
         # 1) Export dataset (YOLO)
         # 2) Train YOLO detector
         # 3) Infer to generate crops
         # 4) Train classifier
         # 5) Compute metrics and persist artifacts
         run.status, run.finished_at = 'completed', timezone.now()
         run.metrics = {'detector': {}, 'classifier': {}, 'e2e': {}}
         run.artifacts = {'detector': 'runs/logos/.../best.pt', 'classifier': 'runs/logos/.../best.pt'}
         run.save()

     def queue_two_stage_train(payload, user):
         # Create Pipeline/PipelineRun; enqueue RQ job
         ...
     ```

     - Add a GPU worker service in compose (NVIDIA runtime, CUDA, deps). Mount CVAT data volume; set Redis env, CUDA_VISIBLE_DEVICES.

  5. Prediction storage + visualization
     - Store predictions separately (table or JSON). API to fetch by job.
     - UI fetch on annotation viewer open; cache per job.

  6. UI wiring (stubs)
     ```ts
     // cvat-ui/src/actions/pipelines-actions.ts
     export const startTwoStageTraining = (taskId: number, cfg: any) => async (dispatch: any) => {
       const resp = await cvat.server.pipelines.twoStage.train({ task_id: taskId, ...cfg });
       dispatch({ type: 'PIPELINES/RUN_STARTED', payload: resp });
     };
     ```

     ```tsx
     // create-task-content.tsx (add a card/section)
     <Card title="Two-Stage Training (Detector + Classifier)">
       <Switch checked={enableTwoStage} onChange={setEnableTwoStage} />
       { enableTwoStage && <Form>{/* split %, epochs, imgsz, model presets */}</Form> }
     </Card>
     ```

     ```tsx
     // annotation-page.tsx (overlay stub)
     <Toggle checked={showPreds} onChange={setShowPreds} />
     {showPreds && predictions.forEach(p => renderBBoxWithLabel(p.bbox, `${p.brand} (${p.score.toFixed(2)})`))}
     ```

  7. Metrics and dashboards
     - Charts: detector mAP50-95, classifier accuracy/F1, e2e per-brand PR.
     - Confusion matrices for classification (per split).
     - Log viewer (tail run logs).

- **Example config payload**
  ```json
  {
    "task_id": 123,
    "detector": { "model": "yolov8m", "imgsz": 1280, "epochs": 100, "batch": 16 },
    "classifier": { "model": "resnet50", "imgsz": 224, "epochs": 50, "batch": 64 },
    "split": { "train": 0.8, "val": 0.1, "test": 0.1 }
  }
  ```

## Document

- **Developer docs**
  - Repo changes and new app structure: `cvat/apps/pipelines/` layout.
  - API endpoints with request/response examples.
  - Worker/compose instructions (GPU), env vars, volumes.
  - Model artifact storage layout.
  - Reference `Sample_CVAT_Flow_Logos.md` for dataset/taxonomy.

- **Test strategy**
  - Backend unit tests: model creation, export step, task sequencing, API contracts.
  - Worker tests: mock ultralytics; verify artifacts/metrics persisted.
  - Integration tests: trigger run, poll status, fetch predictions, validate overlay schema.
  - E2E (Cypress): create task → annotate → start training → dashboard → overlay.
    - Paths: `tests/cypress/e2e/`.
  - Performance: large task simulation; overlay rendering fps.

- **User-facing docs**
  - Release notes with feature overview.
  - Tutorial: “Logo detection + classification” using two-stage toggle.
  - UI tooltips and in-product help for pipeline screens.

## Prioritized Implementation Roadmap

1. **MVP (Week 1–2)**
   - New Django app + models/migrations + basic API.
   - GPU worker container wired (RQ).
   - Stage 1 detector training + metrics + artifact persistence.
   - Minimal results dashboard (status + detector metrics).
2. **Stage 2 Integration (Week 3)**
   - Cropping pipeline + classifier training + metrics.
   - E2E evaluation + confusion matrices.
   - Prediction fetch endpoint.
3. **UI Overlays (Week 4)**
   - Annotation page prediction overlay + toggles.
   - Task page buttons to run/evaluate pipeline.
4. **Stabilization (Week 5)**
   - Error handling, resume/retry, logs, permissions.
   - Tests (unit/integration/e2e) and CI jobs.
5. **Enhancements (Week 6+)**
   - Model registry UI, per-project defaults.
   - Optional Triton deployment for scalable inference.
   - Active learning loop (send hard examples back to annotation).

## Example Task Workflow (Logos)

- Create task and ensure label taxonomy: single detection class `logo_any`.
- Annotate images in CVAT.
- Start training from task toolbar: enable “Two-Stage” with defaults.
- Monitor progress in “Pipeline Runs” dashboard.
- Review predictions overlay in annotation page (brands + scores).
- Iterate until ≥90% brand accuracy and strong detector mAP.

## Next Actions

- Implement Phase 1 (backend app skeleton + APIs + detector training pipeline) and add GPU worker compose.
- Then add Stage 2 classifier training, E2E metrics, and UI overlays.

## Comprehensive Checklist

- [x] Backend: scaffold new Django app `cvat/apps/pipelines/` with modular structure
  - [x] Created `models.py` with `Pipeline`, `PipelineRun`, `ModelArtifact`
  - [x] Generated initial migration `migrations/0001_initial.py`
  - [x] Registered in admin via `admin.py`
  - [x] Added `serializers.py` (`PipelineRunSerializer`)
  - [x] Implemented `views.py` `TwoStagePipelineViewSet` with `train`, `status` (get), `evaluate`
  - [x] Added `list()` and `retrieve()` handlers for default router GETs
  - [x] Implemented `tasks.py` with `train_two_stage` stub and queuing (`queue_two_stage_train`)
  - [x] RQ integration: enqueue to `annotation` queue when available
  - [x] Fallback: synchronous execution when RQ is missing or enqueue fails
  - [x] Validated `task_id` against `engine.Task` to avoid FK errors (allow global runs if absent)
  - [x] Minor cleanup: removed unused imports
- [x] URLs and settings
  - [x] Added app to `INSTALLED_APPS` in `cvat/settings/base.py`
  - [x] Included routes in `cvat/urls.py` under `/api/pipelines/`
  - [x] Created `cvat/apps/pipelines/urls.py` (router path: `pipelines/two-stage/...`)
- [ ] Migrations applied in runtime environment
  - [ ] Rebuild backend image and restart containers
  - [ ] Run `manage.py migrate` and verify `pipelines` tables exist
- [ ] Backend functionality (Phase 2+)
  - [ ] Stage 1 detector training (Ultralytics YOLO; single-class `logo_any`)
  - [ ] YOLO export hookup using `dataset_manager` for training data
  - [ ] Stage 1 inference to produce detections and crops
  - [ ] Stage 2 classifier training (Ultralytics classify / PyTorch Lightning)
  - [ ] End-to-end evaluation; aggregate metrics (detector, classifier, e2e)
  - [ ] Persist artifacts in `ModelArtifact` and durable storage (`/data/models` or S3/MinIO)
  - [ ] Prediction persistence (table or JSON store) separate from GT
  - [ ] API to fetch predictions per job/task
  - [ ] Permissions/organization scope integration
  - [ ] Structured logging and job log retrieval
  - [ ] Error handling, retries, resume
- [ ] Infrastructure
  - [ ] GPU worker container in compose (NVIDIA runtime, CUDA, deps)
  - [ ] Environment flags: `CVAT_PIPELINES_ENABLED`, `PIPELINES_STORAGE_URI`, `GPU_ENABLED`
  - [ ] Volumes and paths for datasets/models (`DATA_ROOT`, `MODELS_ROOT`)
- [ ] Frontend/UI integration
  - [ ] Add “Two-Stage Training” controls on task creation page
  - [ ] New route: `/tasks/:id/pipelines` (results dashboard)
  - [ ] Actions/reducers/services for pipelines API calls
  - [ ] Annotation viewer overlay: boxes with brand label+score, toggle on/off
  - [ ] Performance tuning for dense overlays
  - [ ] UI tooltips/help content
- [ ] Documentation
  - [ ] Developer docs for app structure, API contracts, worker/compose
  - [ ] User tutorial “Logo detection + classification”
  - [ ] Link this plan from `README.dev.md` and/or `README.md`
- [ ] Testing and CI
  - [ ] Backend unit tests (models, API contracts)
  - [ ] Worker tests (mock Ultralytics; artifacts/metrics persistence)
  - [ ] Integration tests (enqueue → poll → results → predictions fetch)
  - [ ] Cypress E2E for end-user workflow
  - [ ] Performance tests (large tasks, overlay FPS)
- [ ] Analytics and dashboards
  - [ ] Detector mAP50–95, classifier accuracy/F1, e2e per-brand PR charts
  - [ ] Confusion matrices for classification
  - [ ] Minimal log viewer for run logs
- [ ] Enhancements (post-MVP)
  - [ ] Model registry UI and per-project defaults
  - [ ] Optional Triton deployment for scalable inference
  - [ ] Active learning loop (send hard examples back to annotation)

