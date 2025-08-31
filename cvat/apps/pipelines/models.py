# SPDX-License-Identifier: MIT
from django.db import models
from django.conf import settings


class Pipeline(models.Model):
    TWO_STAGE = "two_stage"
    TYPE_CHOICES = [
        (TWO_STAGE, "Two-Stage Detection+Classification"),
    ]

    name = models.CharField(max_length=128)
    type = models.CharField(max_length=32, choices=TYPE_CHOICES, default=TWO_STAGE)
    project = models.ForeignKey("engine.Project", null=True, blank=True, on_delete=models.CASCADE)
    task = models.ForeignKey("engine.Task", null=True, blank=True, on_delete=models.CASCADE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pipelines_pipeline"


class PipelineRun(models.Model):
    STATUS_CHOICES = [
        ("queued", "queued"),
        ("running", "running"),
        ("failed", "failed"),
        ("completed", "completed"),
    ]

    pipeline = models.ForeignKey(Pipeline, related_name="runs", on_delete=models.CASCADE)
    status = models.CharField(max_length=32, default="queued", choices=STATUS_CHOICES)
    params = models.JSONField(default=dict)
    metrics = models.JSONField(default=dict)
    artifacts = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "pipelines_run"


class ModelArtifact(models.Model):
    KIND_CHOICES = [
        ("detector", "detector"),
        ("classifier", "classifier"),
    ]

    pipeline = models.ForeignKey(Pipeline, on_delete=models.CASCADE)
    kind = models.CharField(max_length=32, choices=KIND_CHOICES)
    path = models.CharField(max_length=512)
    metrics = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pipelines_artifact"
