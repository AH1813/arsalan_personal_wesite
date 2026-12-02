"""Stable identifier for journey entries created by data migrations.

Editable journey entries have no natural key: titles, order and copy can all be
changed in Django Admin.  A nullable, unique marker lets the seeding migration
recognise what it already created (and adopt hand-entered rows) without
touching any content.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0007_hero_reference_headline"),
    ]

    operations = [
        migrations.AddField(
            model_name="experience",
            name="seed_key",
            field=models.CharField(
                blank=True,
                editable=False,
                max_length=60,
                null=True,
                unique=True,
            ),
        ),
    ]
