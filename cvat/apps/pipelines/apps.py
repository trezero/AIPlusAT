# SPDX-License-Identifier: MIT
from django.apps import AppConfig


class PipelinesConfig(AppConfig):
    name = "cvat.apps.pipelines"
    label = "pipelines"
    verbose_name = "Pipelines"
    default_auto_field = "django.db.models.AutoField"
