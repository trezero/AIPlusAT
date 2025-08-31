# SPDX-License-Identifier: MIT
from django.urls import include, path
from rest_framework import routers
from .views import TwoStagePipelineViewSet

router = routers.DefaultRouter(trailing_slash=False)
router.register("two-stage", TwoStagePipelineViewSet, basename="two_stage")

urlpatterns = [
    # entry point for API
    path("pipelines/", include(router.urls)),
]
