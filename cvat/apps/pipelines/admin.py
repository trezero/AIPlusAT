# SPDX-License-Identifier: MIT
from django.contrib import admin
from .models import Pipeline, PipelineRun, ModelArtifact


@admin.register(Pipeline)
class PipelineAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "type", "project", "task", "created_by", "created_at")
    list_filter = ("type",)
    search_fields = ("name",)


@admin.register(PipelineRun)
class PipelineRunAdmin(admin.ModelAdmin):
    list_display = ("id", "pipeline", "status", "created_at", "started_at", "finished_at")
    list_filter = ("status",)


@admin.register(ModelArtifact)
class ModelArtifactAdmin(admin.ModelAdmin):
    list_display = ("id", "pipeline", "kind", "path", "created_at")
    list_filter = ("kind",)
