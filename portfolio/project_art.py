"""Cover artwork that ships with the five seeded projects.

The résumé command (``manage.py seed_resume``) creates five projects but no
images, so a fresh checkout showed monogram placeholders.  These files live in
``static/img/projects/`` — not in ``media/`` — so ``git pull`` plus
``collectstatic`` is enough to publish them, exactly like the hero artwork.

Only the ARSALAN cover is a real screenshot of this website.  The other four
are illustrations, and their alt text says so in both languages.  Nothing here
pretends to be a capture of an application that does not exist yet.

An image uploaded in Django Admin (``Project.cover_image``) always wins, so the
owner can replace any cover without touching code.
"""

from __future__ import annotations

#: Every cover has the same size, so the cards never jump while loading.
COVER_SIZE = (1600, 900)

#: Keyed by ``Project.slug``; the slugs come from ``seed_resume``.
PROJECT_ART: dict[str, dict[str, str]] = {
    "arsalan-personal-portfolio-website": {
        "file": "img/projects/arsalan-portfolio.webp",
        "alt": (
            "Screenshot of the ARSALAN website home page: the large white name "
            "ARSALAN on a dark page, a portrait on the right and gold light "
            "streaks, with the main navigation above."
        ),
        "alt_fa": (
            "تصویر صفحهٔ اصلی وب‌سایت آرسالان: نام «ARSALAN» با حروف بزرگ سفید "
            "روی زمینهٔ تیره، پرتره در سمت راست و خطوط نور طلایی، همراه با "
            "منوی اصلی در بالا."
        ),
    },
    "city-market-online-grocery-store": {
        "file": "img/projects/city-market.webp",
        "alt": (
            "Illustration for City Market: photographs of tomatoes, fresh mint, "
            "orange slices and a pomegranate on a dark slate board."
        ),
        "alt_fa": (
            "تصویرسازی برای سایت مارکت: عکس گوجه‌فرنگی، نعناع تازه، برش‌های "
            "پرتقال و یک انار روی تختهٔ سنگی تیره."
        ),
    },
    "face-recognition-ai": {
        "file": "img/projects/face-recognition.webp",
        "alt": (
            "Illustration for Face Recognition AI: a human head in profile drawn "
            "as a mesh of gold dots and lines inside a thin gold frame."
        ),
        "alt_fa": (
            "تصویرسازی برای تشخیص چهره: نمای نیم‌رخ سر انسان که با شبکه‌ای از "
            "نقطه‌ها و خطوط طلایی درون یک کادر طلایی باریک رسم شده است."
        ),
    },
    "personal-ai-chatbot": {
        "file": "img/projects/ai-chatbot.webp",
        "alt": (
            "Illustration for the Personal AI Chatbot: two large speech bubbles "
            "outlined in gold on a dark background."
        ),
        "alt_fa": (
            "تصویرسازی برای چت‌بات شخصی: دو حباب بزرگ گفت‌وگو با خط طلایی روی "
            "زمینهٔ تیره."
        ),
    },
    "arduino-sensor-experiments": {
        "file": "img/projects/arduino-sensors.webp",
        "alt": (
            "Illustration of an Arduino experiment: a small board on a white "
            "breadboard with a light sensor, a motion sensor module and jumper "
            "wires, lit by warm light on a dark table."
        ),
        "alt_fa": (
            "تصویرسازی از آزمایش آردوینو: یک برد کوچک روی بردبورد سفید همراه با "
            "حس‌گر نور، ماژول حس‌گر حرکت و سیم‌های رابط، زیر نور گرم روی میز تیره."
        ),
    },
}
