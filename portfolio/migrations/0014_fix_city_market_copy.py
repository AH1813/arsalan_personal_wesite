"""Correct the Persian copy of the City Market project description.

The stored text said "اسایت" and ran two sentences together
("است.کاتالوگ").  Only the value that still matches that text is rewritten,
so a description the owner has since edited keeps its own wording.  The
English copy, the summaries and every other project stay untouched, and
reversing the migration restores the previous text under the same guard.
"""

from __future__ import annotations

from django.db import migrations

# (slug, field, text with the typos, corrected text)
PROJECT_COPY = [
    (
        "city-market",
        "description_fa",
        'فروشگاه اینترنتی سوپرمارکت با جنگو.\n\nاسایت فارسی و راست\u200cبه\u200cچپ است.کاتالوگ محصولات با مشخصات محصول، برای تجربه خریدی مدرن سازماندهی شده است.',
        'فروشگاه اینترنتی سوپرمارکت با جنگو.\n\nسایت فارسی و راست\u200cبه\u200cچپ است. کاتالوگ محصولات همراه با مشخصات هر محصول، برای تجربه خریدی مدرن سازماندهی شده است.',
    ),
]


def forwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    for slug, field, old, new in PROJECT_COPY:
        Project.objects.filter(slug=slug, **{field: old}).update(**{field: new})


def backwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    for slug, field, old, new in reversed(PROJECT_COPY):
        Project.objects.filter(slug=slug, **{field: new}).update(**{field: old})


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0013_fix_django_spelling"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
