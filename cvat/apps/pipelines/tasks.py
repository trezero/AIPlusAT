# SPDX-License-Identifier: MIT
from django.utils import timezone
from typing import Any, Dict
from cvat.apps.engine.models import Task as EngineTask

try:
    import django_rq  # type: ignore
    RQ_AVAILABLE = True
except Exception:  # pragma: no cover - optional in scaffolding
    RQ_AVAILABLE = False

from .models import Pipeline, PipelineRun


def train_two_stage(run_id: int) -> None:
    """Minimal stub worker: immediately marks the run completed.
    Replace with real training/export/infer/crop/classify steps in Phase 2.
    """
    try:
        run = PipelineRun.objects.get(pk=run_id)
    except PipelineRun.DoesNotExist:
        return

    run.status = "running"
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at"])

    # TODO: Implement actual training pipeline in next phase
    run.metrics = {"detector": {}, "classifier": {}, "e2e": {}}
    run.artifacts = {"detector": "", "classifier": ""}
    run.status = "completed"
    run.finished_at = timezone.now()
    run.save(update_fields=["metrics", "artifacts", "status", "finished_at"])


def queue_two_stage_train(payload: Dict[str, Any], user) -> PipelineRun:
    """Create a Pipeline + PipelineRun and (optionally) enqueue an RQ job."""
    task_id = payload.get("task_id")
    # Validate the task FK to avoid integrity errors during scaffolding
    task_fk = None
    if task_id and EngineTask.objects.filter(pk=task_id).exists():
        task_fk = task_id

    pipeline, _ = Pipeline.objects.get_or_create(
        task_id=task_fk,
        defaults={
            "name": f"two-stage-task-{task_fk if task_fk is not None else 'global'}",
            "created_by": user,
        },
    )

    run = PipelineRun.objects.create(pipeline=pipeline, params=payload, status="queued")

    if RQ_AVAILABLE:
        try:
            queue = django_rq.get_queue("annotation")  # use existing queue for scaffolding
            queue.enqueue(train_two_stage, run.id)
        except Exception:
            # Fall back to synchronous execution for local testing
            train_two_stage(run.id)
    else:
        # Synchronous fallback when RQ is not available
        train_two_stage(run.id)

    return run
