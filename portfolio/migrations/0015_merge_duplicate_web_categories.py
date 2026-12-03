"""Merge the duplicate “Web applications” project categories.

The site grew two categories with the same visible name: the canonical
``web-applications`` record and a second, manually created ``web`` record.
Both appeared as separate filter pills on the projects page and split the
archive in two.

This migration moves every project of the duplicate into the canonical
category and removes the duplicate.  It is deliberately conservative:

* only a category named “Web applications” whose slug is *not* the canonical
  slug is considered a duplicate,
* projects are reassigned with a single ``UPDATE`` (content, technologies,
  images, links, publication state and ordering are untouched),
* the duplicate is deleted only after it is verifiably empty,
* on a fresh database (no categories yet) the migration is a no-op.

Reversing it re-creates the empty duplicate category record; projects are not
moved back automatically, because they legitimately belong to the canonical
category now and moving them back would restore the very defect being fixed.
"""

from __future__ import annotations

from django.db import migrations

CANONICAL_SLUG = "web-applications"
DUPLICATE_NAME = "Web applications"
DUPLICATE_SLUG = "web"
DUPLICATE_NAME_FA = "برنامه‌های وب"
DUPLICATE_ORDER = 1


def _alias(schema_editor) -> str:
    return schema_editor.connection.alias


def merge_categories(apps, schema_editor):
    ProjectCategory = apps.get_model("portfolio", "ProjectCategory")
    Project = apps.get_model("portfolio", "Project")
    db = _alias(schema_editor)

    canonical = (
        ProjectCategory.objects.using(db).filter(slug=CANONICAL_SLUG).first()
    )
    duplicates = (
        ProjectCategory.objects.using(db)
        .filter(name__iexact=DUPLICATE_NAME)
        .exclude(slug=CANONICAL_SLUG)
    )

    for duplicate in duplicates:
        if canonical is None:
            # No canonical record: promote the existing one instead of losing
            # its projects to a brand new, empty category.
            duplicate.slug = CANONICAL_SLUG
            duplicate.save(update_fields=["slug"])
            canonical = duplicate
            continue

        Project.objects.using(db).filter(category=duplicate).update(
            category=canonical
        )
        if not Project.objects.using(db).filter(category=duplicate).exists():
            duplicate.delete()


def restore_category(apps, schema_editor):
    """Re-create the empty duplicate category so the migration can be undone."""
    ProjectCategory = apps.get_model("portfolio", "ProjectCategory")
    db = _alias(schema_editor)

    if not ProjectCategory.objects.using(db).filter(slug=CANONICAL_SLUG).exists():
        return
    if ProjectCategory.objects.using(db).filter(slug=DUPLICATE_SLUG).exists():
        return
    ProjectCategory.objects.using(db).create(
        name=DUPLICATE_NAME,
        name_fa=DUPLICATE_NAME_FA,
        slug=DUPLICATE_SLUG,
        order=DUPLICATE_ORDER,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0014_fix_city_market_copy"),
    ]

    operations = [
        migrations.RunPython(merge_categories, restore_category),
    ]
