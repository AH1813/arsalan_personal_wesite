"""Spell the framework name «جنگو» everywhere, matching the rest of the site.

Two earlier spellings slipped into the seeded "My Journey" entries
(«دجانگو» and «دیجانتو»).  Only values that still match the text the seed
migration wrote are rewritten, so an entry the owner has edited keeps its
own wording; the English copy and every fact stay untouched.

Reversing the migration restores the previous spelling under the same
guard.
"""

from __future__ import annotations

from django.db import migrations

# (seed_key, field, previous text, corrected text)
SPELLING = [
    (
        'journey-python-django',
        'role_fa',
        'یادگیری پایتون و دجانگو',
        'یادگیری پایتون و جنگو',
    ),
    (
        'journey-python-django',
        'description_fa',
        'شناخت زبان پایتون و فریم\u200cورک دجانگو و تقویت تدریجی دانش بک\u200cاند و مهارت\u200cهای عملی برنامه\u200cنویسی.',
        'شناخت زبان پایتون و فریم\u200cورک جنگو و تقویت تدریجی دانش بک\u200cاند و مهارت\u200cهای عملی برنامه\u200cنویسی.',
    ),
    (
        'journey-city-market',
        'description_fa',
        'یک پروژه شخصی: توسعه یک فروشگاه آنلاین فارسی و راست\u200cچین برای مواد غذایی با دیجانتو و پایتون.',
        'یک پروژه شخصی: توسعه یک فروشگاه آنلاین فارسی و راست\u200cچین برای مواد غذایی با جنگو و پایتون.',
    ),
    (
        'journey-arsalan-portfolio',
        'description_fa',
        'ساخت وب\u200cسایت پرتفولیوی شخصی\u200cام با دیجانتو، شامل زبان\u200cهای انگلیسی و فارسی، پشتیبانی راست\u200cچین و یک طراحی بصری مجلتی.',
        'ساخت وب\u200cسایت پرتفولیوی شخصی\u200cام با جنگو، شامل زبان\u200cهای انگلیسی و فارسی، پشتیبانی راست\u200cچین و یک طراحی بصری مجلتی.',
    ),
]


def forwards(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    for seed_key, field, old, new in SPELLING:
        Experience.objects.filter(seed_key=seed_key, **{field: old}).update(
            **{field: new}
        )


def backwards(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    for seed_key, field, old, new in reversed(SPELLING):
        Experience.objects.filter(seed_key=seed_key, **{field: new}).update(
            **{field: old}
        )


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0012_persian_default_copy"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
