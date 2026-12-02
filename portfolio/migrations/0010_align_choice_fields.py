"""Align field choices with the models; no schema or data changes.

``Experience.kind`` gained ``learning`` and ``project`` for the journey entries,
and ``SocialLink.platform`` already offered ``facebook`` and ``x`` that the
initial migration never recorded.  Choices live in application state only, so
this migration rewrites no rows and needs no backfill.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0009_seed_journey_entries"),
    ]

    operations = [
        migrations.AlterField(
            model_name="experience",
            name="kind",
            field=models.CharField(
                choices=[
                    ("work", "Work experience"),
                    ("learning", "Learning & development"),
                    ("education", "Education"),
                    ("project", "Personal project"),
                    ("achievement", "Achievement"),
                ],
                default="work",
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="sociallink",
            name="platform",
            field=models.CharField(
                choices=[
                    ("github", "GitHub"),
                    ("gitlab", "GitLab"),
                    ("linkedin", "LinkedIn"),
                    ("x", "X / Twitter"),
                    ("instagram", "Instagram"),
                    ("facebook", "Facebook"),
                    ("telegram", "Telegram"),
                    ("youtube", "YouTube"),
                    ("dribbble", "Dribbble"),
                    ("behance", "Behance"),
                    ("stackoverflow", "Stack Overflow"),
                    ("whatsapp", "WhatsApp"),
                    ("website", "Website"),
                    ("email", "Email"),
                ],
                default="github",
                max_length=40,
            ),
        ),
    ]
