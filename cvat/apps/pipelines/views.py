# SPDX-License-Identifier: MIT
from rest_framework import viewsets, decorators, response, status
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from .models import PipelineRun
from .serializers import PipelineRunSerializer
from .tasks import queue_two_stage_train


class TwoStagePipelineViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def list(self, request):
        # Optional: list recent runs (empty for now)
        return response.Response([])

    def retrieve(self, request, pk=None):
        # Mirror status to support default GET /two-stage/{id}
        run = get_object_or_404(PipelineRun, pk=pk)
        return response.Response(PipelineRunSerializer(run).data)

    @decorators.action(detail=False, methods=["post"], url_path="train")
    def train(self, request):
        """Start a two-stage training run (scaffold)."""
        run = queue_two_stage_train(request.data, user=request.user)
        data = PipelineRunSerializer(run).data
        return response.Response(data, status=status.HTTP_202_ACCEPTED)

    @decorators.action(detail=True, methods=["get"], url_path="status")
    def get_status(self, request, pk=None):
        run = get_object_or_404(PipelineRun, pk=pk)
        return response.Response(PipelineRunSerializer(run).data)

    @decorators.action(detail=True, methods=["post"], url_path="evaluate")
    def evaluate(self, request, pk=None):
        run = get_object_or_404(PipelineRun, pk=pk)
        # Scaffold: echo request as metrics placeholder
        run.metrics = request.data.get("metrics", run.metrics)
        run.save(update_fields=["metrics"])
        return response.Response(PipelineRunSerializer(run).data)
