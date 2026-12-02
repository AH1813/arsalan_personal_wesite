"""Populate the site with clearly labelled sample content.

The site is designed to look complete even before real personal details are
added: this command fills the portfolio, journal and skills sections with
neutral demo content so the layout can be reviewed.  Replace or delete it from
Django Admin before publishing.
"""

from __future__ import annotations

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from portfolio.models import (
    Article,
    ArticleCategory,
    Project,
    ProjectCategory,
    SiteSettings,
    Skill,
    Tag,
    Technology,
)

# Persian names for the demo tags; technology names keep their usual spelling.
TAG_TRANSLATIONS = {
    "Design": "طراحی",
    "Writing": "نوشتن",
}

PROJECTS = [
    {
        "title": "Aurora — Editorial portfolio engine",
        "title_fa": "اورورا — موتور نمونه‌کار تحریریه‌ای",
        "summary": "A content-first portfolio system with a bilingual publishing workflow.",
        "summary_fa": "یک سامانه نمونه‌کار محتوا‌محور با گردش‌کار انتشار دوزبانه.",
        "category": "web-applications",
        "description": (
            "A portfolio platform built for people who publish often: projects, "
            "long-form writing and a contact pipeline in one place.\n\n"
            "The interesting part is the publishing layer — drafts, scheduled "
            "publication and per-language fields share a single content model, so "
            "editors never fight the interface."
        ),
        "description_fa": (
            "یک بستر نمونه‌کار برای کسانی که زیاد منتشر می‌کنند: پروژه‌ها، "
            "نوشته‌های بلند و مسیر ارتباطی در یک جا.\n\n"
            "بخش جالب ماجرا لایه انتشار است — پیش‌نویس‌ها، انتشار زمان‌بندی‌شده "
            "و فیلدهای هر زبان همگی در یک مدل محتوا شریک‌اند، بنابراین "
            "ویرایشگران هرگز با رابط کاربری درگیر نمی‌شوند."
        ),
        "technologies": ["Django", "Python", "PostgreSQL", "HTMX"],
        "featured": True,
    },
    {
        "title": "Ledger — Invoicing for freelancers",
        "title_fa": "لجر — صورت‌حساب برای فریلنسرها",
        "summary": "Quiet, fast invoicing with clear totals and exportable records.",
        "summary_fa": "صورت‌حساب سریع و ساده با جمع‌بندی شفاف و خروجی قابل ذخیره.",
        "category": "web-applications",
        "description": (
            "Freelancers spend too long on paperwork, so this tool keeps the flow "
            "to three screens: client, line items, send.\n\n"
            "Invoices are immutable once issued, with revisions tracked separately."
        ),
        "description_fa": (
            "فریلنسرها وقت زیادی را صرف کارهای اداری می‌کنند؛ این ابزار جریان "
            "کار را به سه صفحه محدود می‌کند: مشتری، ردیف‌های فاکتور، ارسال.\n\n"
            "صورت‌حساب‌ها پس از صدور تغییرناپذیرند و بازبینی‌ها جداگانه ثبت می‌شوند."
        ),
        "technologies": ["Django", "SQLite", "JavaScript"],
        "featured": True,
    },
    {
        "title": "Northwind — Storefront starter",
        "title_fa": "نورث‌ویند — قالب فروشگاه",
        "summary": "A small, accessible storefront foundation built to be extended.",
        "summary_fa": "پایه‌ای کوچک و دسترس‌پذیر برای فروشگاه که به‌سادگی گسترش می‌یابد.",
        "category": "open-source",
        "description": (
            "A starter storefront with a clear separation between catalogue, cart "
            "and checkout. Ships with sensible defaults for images, SEO and "
            "accessibility.\n\n"
            "The goal was a codebase a single developer can read end to end in an "
            "afternoon."
        ),
        "description_fa": (
            "یک فروشگاه آغازین با تفکیک روشن میان کاتالوگ، سبد خرید و "
            "تسویه‌حساب. همراه با پیش‌فرض‌های منطقی برای تصاویر، سئو و "
            "دسترس‌پذیری.\n\n"
            "هدف، پایگاه کدی بود که یک توسعه‌دهنده بتواند در یک بعدازظهر آن را "
            "از ابتدا تا انتها بخواند."
        ),
        "technologies": ["Django", "Python", "PostgreSQL"],
    },
    {
        "title": "Signal — Design system notes",
        "title_fa": "سیگنال — یادداشت‌های سیستم طراحی",
        "summary": "A documented set of type, colour and spacing decisions.",
        "summary_fa": "مجموعه‌ای مستند از تصمیم‌های تایپوگرافی، رنگ و فاصله‌گذاری.",
        "category": "design",
        "description": (
            "A design system expressed as tokens first and components second: "
            "colour ramps, type scales and spacing that hold up in both themes.\n\n"
            "It doubles as a reference for building interfaces that stay readable "
            "on small screens."
        ),
        "description_fa": (
            "یک سیستم طراحی که ابتدا در قالب توکن‌ها و سپس کامپوننت‌ها بیان "
            "می‌شود: طیف‌های رنگ، مقیاس‌های تایپوگرافی و فاصله‌گذاری‌هایی که در "
            "هر دو پوسته دوام می‌آورند.\n\n"
            "همچنین مرجعی است برای ساختن رابط‌هایی که روی نمایشگرهای کوچک "
            "خوانا می‌مانند."
        ),
        "technologies": ["JavaScript"],
    },
]

ARTICLES = [
    {
        "title": "Designing a bilingual Django site",
        "title_fa": "طراحی یک سایت دوزبانه با جنگو",
        "excerpt": "Keeping two languages, two directions and one codebase honest.",
        "excerpt_fa": "نگه‌داشتن دو زبان، دو جهت و یک پایگاه کد، بدون آشفتگی.",
        "category": "engineering",
        "tags": ["Django", "Design"],
        "body": (
            "A bilingual site is not a translation problem, it is a layout problem. "
            "The moment a right-to-left language enters the design, every margin, "
            "icon and animation becomes a question about direction.\n\n"
            "The approach that has worked best for me is to write CSS with logical "
            "properties from the first line. margin-inline-start instead of "
            "margin-left, inset-inline-end instead of right. When the document "
            "direction flips, the layout follows without a second stylesheet.\n\n"
            "Content needs the same care. Each record keeps a base field and a "
            "translated companion, and the template asks the model for the version "
            "that fits the active language. Missing translations fall back instead "
            "of disappearing.\n\n"
            "Finally, the language belongs in the URL. A visitor who lands on the "
            "Persian version should be able to navigate, share and bookmark it "
            "without the choice resetting on every page."
        ),
        "body_fa": (
            "سایت دوزبانه یک مسئله ترجمه نیست، یک مسئله چیدمان است. همان لحظه "
            "که زبان راست‌به‌چپ وارد طراحی می‌شود، هر حاشیه، آیکون و انیمیشن "
            "به پرسشی درباره جهت تبدیل می‌شود.\n\n"
            "روشی که برای من بهترین نتیجه را داشته این است که CSS را از همان "
            "خط اول با ویژگی‌های منطقی بنویسم: margin-inline-start به جای "
            "margin-left و inset-inline-end به جای right. وقتی جهت سند عوض "
            "می‌شود، چیدمان بدون استایل‌شیت دوم همراهی می‌کند.\n\n"
            "محتوا هم به همین دقت نیاز دارد. هر رکورد یک فیلد پایه و یک همتای "
            "ترجمه‌شده نگه می‌دارد و قالب از مدل نسخه‌ای را می‌خواهد که با زبان "
            "فعال هم‌خوان باشد. ترجمه‌های غایب به جای ناپدید شدن، به نسخه پایه "
            "برمی‌گردند.\n\n"
            "در پایان، زبان باید در نشانی باشد. بازدیدکننده‌ای که به نسخه فارسی "
            "می‌رسد باید بتواند بدون از دست رفتن انتخابش در هر صفحه، حرکت کند، "
            "آن را به اشتراک بگذارد و نشانک کند."
        ),
    },
    {
        "title": "Why I keep a personal website",
        "title_fa": "چرا وب‌سایت شخصی دارم",
        "excerpt": "A quiet place on the internet that I actually control.",
        "excerpt_fa": "جایی آرام در اینترنت که واقعاً در کنترل خودم است.",
        "category": "notes",
        "tags": ["Writing"],
        "body": (
            "Social feeds are rented space. The layout changes, the reach changes, "
            "and the archive is never quite yours.\n\n"
            "A personal site is slower and smaller, but it compounds. A project "
            "write-up still answers the same question three years later. A short "
            "note about a bug becomes the reference you send a colleague.\n\n"
            "The bar is low: one page, clear navigation, work that loads quickly. "
            "Everything else is optional."
        ),
        "body_fa": (
            "شبکه‌های اجتماعی فضایی اجاره‌ای‌اند. چیدمان عوض می‌شود، دسترسی "
            "عوض می‌شود و آرشیو هرگز کاملاً مال شما نیست.\n\n"
            "یک سایت شخصی کندتر و کوچک‌تر است، اما انباشته می‌شود. یک نوشته "
            "درباره پروژه سه سال بعد هم به همان پرسش پاسخ می‌دهد. یک یادداشت "
            "کوتاه درباره یک باگ به مرجعی تبدیل می‌شود که برای همکارتان "
            "می‌فرستید.\n\n"
            "آستانه پایین است: یک صفحه، ناوبری روشن و کاری که سریع بارگذاری "
            "شود. باقی چیزها اختیاری‌اند."
        ),
    },
    {
        "title": "Notes on building a design system",
        "title_fa": "یادداشت‌هایی درباره ساخت سیستم طراحی",
        "excerpt": "Tokens first, components second, documentation always.",
        "excerpt_fa": "ابتدا توکن‌ها، سپس کامپوننت‌ها و همیشه مستندسازی.",
        "category": "design",
        "tags": ["Design", "CSS"],
        "body": (
            "Most design systems fail because they start with components. A button "
            "looks simple until you discover it needs eight variants, two sizes and "
            "a focus state that works on both themes.\n\n"
            "Starting with tokens fixes the order of decisions. Colour, type and "
            "spacing are agreed once, and every component composes them.\n\n"
            "The documentation matters as much as the code. If the reasoning lives "
            "only in a commit message, the next person will re-litigate it."
        ),
        "body_fa": (
            "بیشتر سیستم‌های طراحی شکست می‌خورند چون با کامپوننت‌ها شروع "
            "می‌کنند. یک دکمه ساده به نظر می‌رسد تا وقتی می‌فهمید به هشت گونه، "
            "دو اندازه و حالت فوکوسی نیاز دارد که در هر دو پوسته کار کند.\n\n"
            "شروع با توکن‌ها ترتیب تصمیم‌ها را اصلاح می‌کند. رنگ، تایپوگرافی و "
            "فاصله‌گذاری یک بار توافق می‌شوند و هر کامپوننت آن‌ها را ترکیب "
            "می‌کند.\n\n"
            "مستندسازی به اندازه کد اهمیت دارد. اگر استدلال فقط در پیام یک "
            "کامیت زندگی کند، نفر بعدی دوباره آن را به بحث می‌گذارد."
        ),
    },
]

SKILLS = [
    ("Python", "پایتون", "languages", 90, True),
    ("Django", "جنگو", "backend", 88, True),
    ("PostgreSQL", "پستگرس", "database", 78, True),
    ("JavaScript", "جاوااسکریپت", "frontend", 75, True),
    ("HTML & CSS", "HTML و CSS", "frontend", 85, True),
    ("Git", "گیت", "tools", 82, True),
    ("REST APIs", "ای‌پی‌آی‌های REST", "backend", 80, False),
    ("Accessibility", "دسترس‌پذیری", "design", 70, False),
    ("Figma", "فیگما", "design", 65, False),
]


class Command(BaseCommand):
    help = "Create neutral demo content so every section can be reviewed."

    def handle(self, *args, **options):
        if Project.objects.exists() or Article.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "Content already exists — nothing was created. Delete the demo "
                    "entries in Django Admin first if you want to seed again."
                )
            )
            return

        site = SiteSettings.load()
        site.full_name_fa = "ارسلان"
        site.job_title = "Software Developer"
        site.job_title_fa = "توسعه‌دهنده نرم‌افزار"
        site.hero_eyebrow_fa = "وب‌سایت شخصی · نمونه‌کارها"
        site.hero_title_fa = "ایده‌ها را به"
        site.hero_title_accent_fa = "واقعیت تبدیل می‌کنم."
        site.hero_lead_fa = "من ارسلان هستم. این گوشه‌ای از اینترنت است — جایی برای کار، اندیشه و آزمایش‌هایم."
        site.about_short_fa = "کمی درباره من."
        site.biography_fa = "زندگی‌نامه من."
        site.philosophy_quote_fa = "کنجکاو بمانید."
        site.availability_status_fa = "آماده همکاری"
        site.location_fa = "دورکاری"
        site.footer_note_fa = "با نیت طراحی شده. برای آینده ساخته شده."
        site.meta_description_fa = "وب‌سایت شخصی ارسلان."
        site.save()

        project_categories = {}
        for slug, name, name_fa in [
            ("web-applications", "Web applications", "برنامه‌های وب"),
            ("open-source", "Open source", "متن‌باز"),
            ("design", "Design", "طراحی"),
        ]:
            project_categories[slug] = ProjectCategory.objects.create(
                slug=slug, name=name, name_fa=name_fa
            )

        article_categories = {}
        for slug, name, name_fa in [
            ("engineering", "Engineering", "مهندسی"),
            ("design", "Design", "طراحی"),
            ("notes", "Notes", "یادداشت"),
        ]:
            article_categories[slug] = ArticleCategory.objects.create(
                slug=slug, name=name, name_fa=name_fa
            )

        technologies = {
            name: Technology.objects.create(name=name)
            for name in ["Python", "Django", "PostgreSQL", "SQLite", "JavaScript", "HTMX", "CSS"]
        }

        now = timezone.now()
        for index, data in enumerate(PROJECTS):
            project = Project.objects.create(
                title=data["title"],
                title_fa=data.get("title_fa", ""),
                summary=data["summary"],
                summary_fa=data.get("summary_fa", ""),
                description=data.get("description", ""),
                description_fa=data.get("description_fa", ""),
                category=project_categories[data["category"]],
                featured=data.get("featured", False),
                is_published=True,
                order=index,
                published_at=now - timedelta(days=30 * (index + 1)),
            )
            project.technologies.set(
                [technologies[name] for name in data.get("technologies", [])]
            )

        for index, data in enumerate(ARTICLES):
            article = Article.objects.create(
                title=data["title"],
                title_fa=data.get("title_fa", ""),
                excerpt=data["excerpt"],
                excerpt_fa=data.get("excerpt_fa", ""),
                body=data["body"],
                body_fa=data.get("body_fa", ""),
                category=article_categories[data["category"]],
                is_published=True,
                featured=index == 0,
                published_at=now - timedelta(days=12 * (index + 1)),
            )
            article.tags.set(
                [
                    Tag.objects.get_or_create(
                        name=name,
                        defaults={
                            "slug": name.lower().replace(" ", "-"),
                            "name_fa": TAG_TRANSLATIONS.get(name, ""),
                        },
                    )[0]
                    for name in data.get("tags", [])
                ]
            )

        for index, (name, name_fa, category, proficiency, featured) in enumerate(SKILLS):
            Skill.objects.create(
                name=name,
                name_fa=name_fa,
                category=category,
                proficiency=proficiency,
                is_featured=featured,
                order=index,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(PROJECTS)} projects, {len(ARTICLES)} articles and "
                f"{len(SKILLS)} skills.\n"
                "This is demo content: replace it in Django Admin before publishing."
            )
        )
