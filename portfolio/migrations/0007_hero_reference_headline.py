"""Reference hero headline, backfilled only over the previous default."""

from __future__ import annotations

from django.db import migrations, models


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    SiteSettings.objects.filter(
        hero_title="Turning ideas into", hero_title_accent="reality."
    ).update(hero_title="Turning Ideas Into Reality", hero_title_accent="")
    SiteSettings.objects.filter(
        hero_title_fa="ایده‌ها را به",
        hero_title_accent_fa="واقعیت تبدیل می‌کنم.",
    ).update(
        hero_title_fa="ایده‌ها را به واقعیت تبدیل می‌کنم",
        hero_title_accent_fa="",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0006_hero_reference_copy"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title",
            field=models.CharField(default="Turning Ideas Into Reality", max_length=120),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_fa",
            field=models.CharField(
                blank=True,
                default="ایده‌ها را به واقعیت تبدیل می‌کنم",
                max_length=120,
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_accent",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Optional highlighted (gold) part of the headline.",
                max_length=120,
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_accent_fa",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
