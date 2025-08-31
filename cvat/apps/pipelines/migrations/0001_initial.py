# SPDX-License-Identifier: MIT
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("engine", "0092_labeledimageattributeval_job_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="Pipeline",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=128)),
                (
                    "type",
                    models.CharField(
                        choices=[("two_stage", "Two-Stage Detection+Classification")],
                        default="two_stage",
                        max_length=32,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "created_by",
                    models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL),
                ),
                (
                    "project",
                    models.ForeignKey(
                        blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to="engine.project"
                    ),
                ),
                (
                    "task",
                    models.ForeignKey(
                        blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to="engine.task"
                    ),
                ),
            ],
            options={
                "db_table": "pipelines_pipeline",
            },
        ),
        migrations.CreateModel(
            name="PipelineRun",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "status",
                    models.CharField(
                        choices=[("queued", "queued"), ("running", "running"), ("failed", "failed"), ("completed", "completed")],
                        default="queued",
                        max_length=32,
                    ),
                ),
                ("params", models.JSONField(default=dict)),
                ("metrics", models.JSONField(default=dict)),
                ("artifacts", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                (
                    "pipeline",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="runs", to="pipelines.pipeline"),
                ),
            ],
            options={
                "db_table": "pipelines_run",
            },
        ),
        migrations.CreateModel(
            name="ModelArtifact",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "kind",
                    models.CharField(choices=[("detector", "detector"), ("classifier", "classifier")], max_length=32),
                ),
                ("path", models.CharField(max_length=512)),
                ("metrics", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "pipeline",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="pipelines.pipeline"),
                ),
            ],
            options={
                "db_table": "pipelines_artifact",
            },
        ),
    ]
