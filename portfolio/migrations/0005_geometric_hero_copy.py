"""Hero copy for the geometric design, with a non-destructive data backfill."""

from __future__ import annotations

from django.db import migrations, models

# Only rows that still hold the previous *placeholder* copy are updated, so any
# sentence the owner wrote in Django Admin is never overwritten.
OLD_TO_NEW = {
    "job_title": (
        "Software developer — add your title in Site settings",
        "Software Developer",
    ),
    "job_title_fa": (
        "توسعه‌دهنده نرم‌افزار — عنوان خود را در تنظیمات سایت اضافه کنید",
        "توسعه‌دهنده نرم‌افزار",
    ),
    "hero_title": ("Ideas into", "Turning ideas into"),
    "hero_title_fa": ("ایده‌ها به", "ایده‌ها را به"),
    "hero_title_accent": ("experiences.", "reality."),
    "hero_title_accent_fa": ("تجربه تبدیل می‌شوند.", "واقعیت تبدیل می‌کنم."),
    "hero_lead": (
        "I’m Arsalan. This is my corner of the internet — a place for my work, "
        "thoughts and experiments. Edit this introduction in Django Admin → "
        "Site settings.",
        "I’m Arsalan. This is my corner of the internet — a place for my work, "
        "thoughts and experiments.",
    ),
    "hero_lead_fa": (
        "من ارسلان هستم. این گوشه‌ای از اینترنت است — جایی برای کار، "
        "اندیشه و آزمایش‌هایم. این معرفی را در پنل مدیریت → تنظیمات سایت "
        "ویرایش کنید.",
        "من ارسلان هستم. این گوشه‌ای از اینترنت است — جایی برای کار، "
        "اندیشه و آزمایش‌هایم.",
    ),
}


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    for field, (old, new) in OLD_TO_NEW.items():
        SiteSettings.objects.filter(**{field: old}).update(**{field: new})


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0004_backfill_persian_site_settings"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="job_title",
            field=models.CharField(
                default="Software Developer",
                help_text="Short professional label, e.g. “Full-stack Django developer”.",
                max_length=140,
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="job_title_fa",
            field=models.CharField(blank=True, default="توسعه‌دهنده نرم‌افزار", max_length=140),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title",
            field=models.CharField(default="Turning ideas into", max_length=120),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_fa",
            field=models.CharField(blank=True, default="ایده‌ها را به", max_length=120),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_accent",
            field=models.CharField(
                default="reality.",
                help_text="The highlighted (gold) part of the headline.",
                max_length=120,
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_title_accent_fa",
            field=models.CharField(
                blank=True, default="واقعیت تبدیل می‌کنم.", max_length=120
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_lead",
            field=models.TextField(
                default=(
                    "I’m Arsalan. This is my corner of the internet — a place for "
                    "my work, thoughts and experiments."
                )
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_lead_fa",
            field=models.TextField(
                blank=True,
                default=(
                    "من ارسلان هستم. این گوشه‌ای از اینترنت است — جایی برای کار، "
                    "اندیشه و آزمایش‌هایم."
                ),
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
