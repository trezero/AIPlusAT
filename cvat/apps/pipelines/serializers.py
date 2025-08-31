# SPDX-License-Identifier: MIT
from rest_framework import serializers
from .models import PipelineRun


class PipelineRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = PipelineRun
        fields = (
            "id",
            "pipeline",
            "status",
            "params",
            "metrics",
            "artifacts",
            "created_at",
            "started_at",
            "finished_at",
        )
