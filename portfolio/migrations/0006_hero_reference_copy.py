"""Reference hero introduction, backfilled only over the previous default."""

from __future__ import annotations

from django.db import migrations, models

OLD_TO_NEW = {
    "hero_lead": (
        "I’m Arsalan. This is my corner of the internet — a place for my work, "
        "thoughts and experiments.",
        "With modern technologies and creative mind, I build digital "
        "experiences that make a difference.",
    ),
    "hero_lead_fa": (
        "من ارسلان هستم. این گوشه‌ای از اینترنت است — جایی برای کار، "
        "اندیشه و آزمایش‌هایم.",
        "با فناوری‌های مدرن و ذهنی خلاق، تجربه‌های دیجیتالی می‌سازم که "
        "تفاوت ایجاد می‌کنند.",
    ),
}


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    for field, (old, new) in OLD_TO_NEW.items():
        SiteSettings.objects.filter(**{field: old}).update(**{field: new})


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0005_geometric_hero_copy"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_lead",
            field=models.TextField(
                default=(
                    "With modern technologies and creative mind, I build digital "
                    "experiences that make a difference."
                )
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_lead_fa",
            field=models.TextField(
                blank=True,
                default=(
                    "با فناوری‌های مدرن و ذهنی خلاق، تجربه‌های دیجیتالی می‌سازم که "
                    "تفاوت ایجاد می‌کنند."
                ),
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
