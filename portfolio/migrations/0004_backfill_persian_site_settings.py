"""Fill empty Persian site-settings copy on rows created before the defaults.

New rows receive the Persian defaults from migration 0003, but an existing
singleton keeps its empty strings until an editor fills them in.  This
migration only touches fields that are still empty, so any copy already
written by the site owner is preserved.
"""

from django.db import migrations

PERSIAN_FIELDS = [
    "about_short_fa",
    "availability_status_fa",
    "biography_fa",
    "footer_note_fa",
    "full_name_fa",
    "hero_eyebrow_fa",
    "hero_lead_fa",
    "hero_title_accent_fa",
    "hero_title_fa",
    "job_title_fa",
    "location_fa",
    "meta_description_fa",
    "philosophy_quote_fa",
]


def backfill_persian_settings(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    site = SiteSettings.objects.filter(pk=1).first()
    if site is None:
        return
    filled = []
    for name in PERSIAN_FIELDS:
        if not getattr(site, name, ""):
            setattr(site, name, SiteSettings._meta.get_field(name).default)
            filled.append(name)
    if filled:
        site.save(update_fields=filled)


class Migration(migrations.Migration):

    dependencies = [
        ("portfolio", "0003_alter_sitesettings_about_short_fa_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_persian_settings, migrations.RunPython.noop),
    ]
