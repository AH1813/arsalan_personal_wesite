"""Record the improved Persian default copy in the model state.

Only field defaults change here; stored rows are handled by ``0011`` and are
never overwritten when the owner has edited them.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0011_persian_copy_polish"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="about_short_fa",
            field=models.TextField(
                blank=True,
                default=(
                    "این معرفی کوتاه را با چند خط درباره آنچه می‌سازید و آنچه "
                    "اکنون کنجکاوتان کرده است جایگزین کنید."
                ),
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="biography_fa",
            field=models.TextField(
                blank=True,
                default=(
                    "زندگی‌نامه‌تان اینجا قرار می‌گیرد. با استفاده از پنل مدیریت → "
                    "تنظیمات سایت داستان خود را بگویید: از کجا شروع کردید، امروز "
                    "روی چه چیزی تمرکز دارید و می‌خواهید به چه کاری شناخته شوید. "
                    "این پاراگراف جایگزین موقتی است تا پیش از نوشتن متن واقعی، "
                    "چیدمان صفحه کامل بماند."
                ),
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="footer_note_fa",
            field=models.CharField(
                blank=True,
                default="با نیت طراحی شده. برای آینده ساخته شده.",
                max_length=160,
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="hero_lead_fa",
            field=models.TextField(
                blank=True,
                default=(
                    "با فناوری‌های مدرن و نگاهی خلاق، تجربه‌های دیجیتالی می‌سازم "
                    "که تفاوت ایجاد می‌کنند."
                ),
            ),
        ),
    ]
