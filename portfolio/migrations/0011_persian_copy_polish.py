"""Polish Persian default copy and tag names, without touching edited text.

Only rows that still hold the previous *default* strings are updated, following
the same rule as ``0007``: the owner's own writing is never replaced.  Persian
tag names are filled in only where they are still empty.
"""

from __future__ import annotations

from django.db import migrations

# (field, previous default, improved default)
SITE_COPY = [
    (
        "hero_lead_fa",
        "با فناوری‌های مدرن و ذهنی خلاق، تجربه‌های دیجیتالی می‌سازم که تفاوت ایجاد می‌کنند.",
        "با فناوری‌های مدرن و نگاهی خلاق، تجربه‌های دیجیتالی می‌سازم که تفاوت ایجاد می‌کنند.",
    ),
    (
        "about_short_fa",
        "این معرفی کوتاه را با چند خط درباره آنچه می‌سازید و اکنون به چه چیزی کنجکاوید جایگزین کنید.",
        "این معرفی کوتاه را با چند خط درباره آنچه می‌سازید و آنچه اکنون کنجکاوتان کرده است جایگزین کنید.",
    ),
    (
        "biography_fa",
        "زندگی‌نامه شما اینجا قرار می‌گیرد. با استفاده از پنل مدیریت → تنظیمات سایت داستان خود "
        "را بگویید: از کجا شروع کردید، امروز روی چه چیزی تمرکز دارید و می‌خواهید به چه کاری "
        "شناخته شوید. این پاراگراف یک جایگزین مشخص است تا پیش از نوشتن آن، چیدمان کامل بماند.",
        "زندگی‌نامه‌تان اینجا قرار می‌گیرد. با استفاده از پنل مدیریت → تنظیمات سایت داستان خود "
        "را بگویید: از کجا شروع کردید، امروز روی چه چیزی تمرکز دارید و می‌خواهید به چه کاری "
        "شناخته شوید. این پاراگراف جایگزین موقتی است تا پیش از نوشتن متن واقعی، چیدمان صفحه "
        "کامل بماند.",
    ),
    (
        "footer_note_fa",
        "با نیت طراحی شده. برای آنچه در پیش است.",
        "با نیت طراحی شده. برای آینده ساخته شده.",
    ),
]

TAG_NAMES = {"design": "طراحی", "writing": "نوشتن"}


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    for field, old, new in SITE_COPY:
        SiteSettings.objects.filter(**{field: old}).update(**{field: new})

    Tag = apps.get_model("portfolio", "Tag")
    for slug, name_fa in TAG_NAMES.items():
        Tag.objects.filter(slug=slug, name_fa="").update(name_fa=name_fa)


def backwards(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    for field, old, new in SITE_COPY:
        SiteSettings.objects.filter(**{field: new}).update(**{field: old})

    Tag = apps.get_model("portfolio", "Tag")
    for slug, name_fa in TAG_NAMES.items():
        Tag.objects.filter(slug=slug, name_fa=name_fa).update(name_fa="")


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0010_align_choice_fields"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
