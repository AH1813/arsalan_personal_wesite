"""Seed the six real "My Journey" entries.

The entries are the ones published on the About page: studies, self-directed
learning and personal projects.  Nothing here invents an employer, date or
degree, so no dates are set.

The migration is deliberately conservative:

* an entry is only created when no row already carries its ``seed_key``;
* a matching row entered by hand (same English or Persian title, no
  ``seed_key``) is *adopted* — the key is stamped on it and every field the
  owner may have edited stays exactly as it is;
* reversing only clears the keys, it never deletes rows.
"""

from __future__ import annotations

from django.db import migrations
from django.db.models import Q

JOURNEY_ENTRIES = [
    {
        "seed_key": "journey-education-computer-technology",
        "kind": "education",
        "order": 10,
        "role": "Computer & Technology Studies",
        "role_fa": "مطالعات رایانه و فناوری",
        "description": (
            "An academic journey through computer and technology, building the "
            "technical foundation and interest that led toward software "
            "development."
        ),
        "description_fa": (
            "مسیری تحصیلی در حوزه رایانه و فناوری که پایه فنی و علاقه‌ای را ساخت "
            "که به سمت توسعه نرم‌افزار ادامه یافت."
        ),
    },
    {
        "seed_key": "journey-python-django",
        "kind": "learning",
        "order": 20,
        "role": "Learning Python & Django",
        "role_fa": "یادگیری پایتون و دجانگو",
        "description": (
            "Studying Python programming and Django, gradually building real "
            "backend knowledge and practical coding skills."
        ),
        "description_fa": (
            "شناخت زبان پایتون و فریم‌ورک دجانگو و تقویت تدریجی دانش بک‌اند و "
            "مهارت‌های عملی برنامه‌نویسی."
        ),
    },
    {
        "seed_key": "journey-frontend-development",
        "kind": "learning",
        "order": 30,
        "role": "Frontend Development",
        "role_fa": "توسعه فرانت‌اند",
        "description": (
            "Learning and applying HTML, CSS and JavaScript to build interfaces "
            "that are responsive, readable and comfortable to use."
        ),
        "description_fa": (
            "یادگیری و کاربرد HTML، CSS و JavaScript برای ساخت رابط‌های پاسخگو، "
            "خوانا و دلچسب."
        ),
    },
    {
        "seed_key": "journey-city-market",
        "kind": "project",
        "order": 40,
        "role": "City Market",
        "role_fa": "سایت مارکت",
        "description": (
            "A personal project: developing a Persian RTL online grocery "
            "storefront with Django and Python."
        ),
        "description_fa": (
            "یک پروژه شخصی: توسعه یک فروشگاه آنلاین فارسی و راست‌چین برای مواد "
            "غذایی با دیجانتو و پایتون."
        ),
    },
    {
        "seed_key": "journey-face-recognition",
        "kind": "project",
        "order": 50,
        "role": "Face Recognition AI",
        "role_fa": "هوش مصنوعی تشخیص چهره",
        "description": (
            "A personal project using Python and OpenCV to develop a "
            "face-recognition application."
        ),
        "description_fa": (
            "یک پروژه شخصی با پایتون و کتابخانه‌های متن‌باز برای ساخت برنامه‌ای "
            "برای تشخیص چهره."
        ),
    },
    {
        "seed_key": "journey-arsalan-portfolio",
        "kind": "project",
        "order": 60,
        "role": "ARSALAN Personal Portfolio",
        "role_fa": "پرتفولیو شخصی آرشلن",
        "description": (
            "Building a personal portfolio website with Django, including English "
            "and Persian, RTL support, and a premium editorial design."
        ),
        "description_fa": (
            "ساخت وب‌سایت پرتفولیوی شخصی‌ام با دیجانتو، شامل زبان‌های انگلیسی و "
            "فارسی، پشتیبانی راست‌چین و یک طراحی بصری مجلتی."
        ),
    },
]


def seed_journey_entries(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    for spec in JOURNEY_ENTRIES:
        if Experience.objects.filter(seed_key=spec["seed_key"]).exists():
            continue
        adopted = (
            Experience.objects.filter(seed_key__isnull=True)
            .filter(Q(role__iexact=spec["role"]) | Q(role_fa__iexact=spec["role_fa"]))
            .order_by("pk")
            .first()
        )
        if adopted is not None:
            # Never rewrite content the owner may have customised: only the
            # hidden marker changes, so later runs recognise this row.
            adopted.seed_key = spec["seed_key"]
            adopted.save(update_fields=["seed_key"])
            continue
        Experience.objects.create(**spec)


def unseed_journey_entries(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    Experience.objects.filter(
        seed_key__in=[spec["seed_key"] for spec in JOURNEY_ENTRIES]
    ).update(seed_key=None)


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0008_experience_seed_key"),
    ]

    operations = [
        migrations.RunPython(seed_journey_entries, unseed_journey_entries),
    ]
