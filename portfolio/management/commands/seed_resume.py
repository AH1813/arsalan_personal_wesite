"""Enter the owner's real résumé content into the database.

The résumé page and both PDFs are built from the database, so the CV can only
be complete when the facts are stored there.  This command adds them once, in
both languages, and can be run again safely.

Rules:

* a site-settings field is only written while it still holds the shipped
  default (or is empty), so any customisation by the owner is kept;
* rows are matched by their hidden ``seed_key`` or by their exact name/title,
  so a second run never duplicates content;
* the generic education entry that migration ``0009`` seeded is rewritten only
  while it still carries exactly the text that migration wrote;
* nothing is invented: no employer, no graduation year, no unconfirmed link,
  and the chatbot project is marked as still in development.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from ...models import (
    Experience,
    Project,
    ProjectCategory,
    SiteSettings,
    Skill,
    SocialLink,
    Technology,
)

GITHUB_URL = "https://github.com/AH1813"

IDENTITY = {
    "full_name": ("Arsalan", "Arsalan Hussaini"),
    "full_name_fa": ("ارسلان", "ارسلان حسینی"),
    "job_title": (
        "Software Developer",
        "Computer Engineering Student | Python & Django Developer",
    ),
    "job_title_fa": (
        "توسعه‌دهنده نرم‌افزار",
        "دانشجوی مهندسی کامپیوتر | توسعه‌دهنده پایتون و جنگو",
    ),
    "location": ("Remote · worldwide", "Mashhad, Iran"),
    "location_fa": ("دورکاری · سراسر جهان", "مشهد، ایران"),
    "availability_status": (
        "Open to new projects",
        "Currently studying computer engineering",
    ),
    "availability_status_fa": (
        "آماده همکاری در پروژه‌های جدید",
        "در حال تحصیل در مهندسی کامپیوتر",
    ),
    "email": ("", "arsalanhossain255@gmail.com"),
    "phone": ("", "+98 901 117 5806"),
}

BIOGRAPHY = (
    "I am a Computer Engineering student at Imam Reza International "
    "University in Mashhad, Iran. I study how software is built, and I spend "
    "much of my free time writing code.\n\n"
    "Python and Django are my main tools. I have used them for a few personal "
    "projects: this website, a Persian online grocery store, and a small face "
    "recognition application built with OpenCV. I also test simple ideas with "
    "Arduino sensors.\n\n"
    "My interests are artificial intelligence, computer vision and web "
    "technologies. I am still learning, and I learn best by building something "
    "real and then improving it."
)

BIOGRAPHY_FA = (
    "دانشجوی مهندسی کامپیوتر در دانشگاه بین‌المللی امام رضای مشهد هستم. "
    "دربارهٔ ساخت نرم‌افزار می‌خوانم و بیشتر وقت آزادم را به نوشتن کد "
    "می‌گذرانم.\n\n"
    "پایتون و جنگو ابزارهای اصلی من هستند. با آن‌ها چند پروژهٔ شخصی ساخته‌ام: "
    "همین وب‌سایت، یک فروشگاه آنلاین فارسی و یک برنامهٔ کوچک تشخیص چهره با "
    "OpenCV. ایده‌های ساده را هم با حس‌گرهای آردوینو آزمایش می‌کنم.\n\n"
    "به هوش مصنوعی، بینایی ماشین و فناوری‌های وب علاقه دارم. هنوز در حال "
    "یادگیری هستم و بهترین شکل یادگیری برای من ساختن یک چیز واقعی و سپس "
    "بهتر کردن آن است."
)

ABOUT_SHORT = (
    "Computer Engineering student in Mashhad, Iran. I build web projects with "
    "Python and Django, and I am interested in AI, computer vision and the web."
)

ABOUT_SHORT_FA = (
    "دانشجوی مهندسی کامپیوتر در مشهد. با پایتون و جنگو پروژه‌های وب می‌سازم و "
    "به هوش مصنوعی، بینایی ماشین و وب علاقه دارم."
)

#: Start of the placeholder copy that ships with the model.
BIOGRAPHY_PLACEHOLDER = ("Your biography goes here", "زندگی\u200cنامه")
ABOUT_SHORT_PLACEHOLDER = ("Replace this short introduction", "این معرفی کوتاه")

EDUCATION = [
    {
        "seed_key": "resume-education-imam-reza",
        "kind": "education",
        "order": 5,
        "is_current": True,
        "role": "Bachelor's Degree in Computer Engineering",
        "role_fa": "کارشناسی مهندسی کامپیوتر",
        "organization": "Imam Reza International University, Mashhad, Iran",
        "organization_fa": "دانشگاه بین‌المللی امام رضا، مشهد، ایران",
        "description": (
            "Started in 1403 Solar Hijri (2024–2025). I am still studying; the "
            "degree is not finished."
        ),
        "description_fa": (
            "شروع در سال ۱۴۰۳ (۲۰۲۴–۲۰۲۵). هنوز در حال تحصیل هستم و مدرک را "
            "نگرفته‌ام."
        ),
    },
    {
        "seed_key": "resume-education-bamyan",
        "kind": "education",
        "order": 10,
        "is_current": False,
        "role": "Technical and Vocational Diploma in Civil Engineering",
        "role_fa": "دیپلم فنی و حرفه‌ای عمران",
        "organization": "Bamyan Technical and Vocational Institute, Bamyan, Afghanistan",
        "organization_fa": "انستیتوت فنی و حرفه‌ای بامیان، افغانستان",
        "description": "Graduated. The diploma programme is complete.",
        "description_fa": "فارغ‌التحصیل. دورهٔ دیپلم را به پایان رسانده‌ام.",
    },
]

CERTIFICATE = {
    "seed_key": "resume-certificate-python-ferdowsi",
    "kind": "certificate",
    "order": 20,
    "role": "Python Programming",
    "role_fa": "برنامه‌نویسی پایتون",
    "organization": "Ferdowsi University of Mashhad — Computer Engineering & Robotics, 2025",
    "organization_fa": "دانشگاه فردوسی مشهد — مهندسی کامپیوتر و رباتیک، ۲۰۲۵",
    "description": "Completed the course and received a Certificate of Completion.",
    "description_fa": "دوره را کامل کردم و گواهی‌نامهٔ پایان دوره را دریافت کردم.",
}

#: The generic education row seeded by migration 0009. It describes the same
#: fact as the university entry, so it is upgraded in place, but only while it
#: still carries exactly the text 0009 wrote.
GENERIC_EDUCATION = {
    "seed_key": "journey-education-computer-technology",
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
}

# name, name_fa, category, level, level_fa, order
SKILLS = [
    ("Python", "پایتون", "languages", "Practical experience", "تجربهٔ عملی", 10),
    ("Django", "جنگو", "backend", "Practical experience", "تجربهٔ عملی", 20),
    ("HTML & CSS", "HTML و CSS", "frontend", "Practical experience", "تجربهٔ عملی", 30),
    ("JavaScript", "جاوااسکریپت", "frontend", "Basic familiarity", "آشنایی مقدماتی", 40),
    ("Git & GitHub", "گیت و گیت‌هاب", "tools", "Practical experience", "تجربهٔ عملی", 50),
    ("OpenCV", "OpenCV", "other", "Project experience", "تجربه در پروژه", 60),
    ("Arduino", "آردوینو", "other", "Basic practical experience", "تجربهٔ عملی مقدماتی", 70),
    ("AI tools", "ابزارهای هوش مصنوعی", "other", "Familiarity", "آشنایی", 80),
]

SPOKEN_LANGUAGES = [
    ("Persian (Farsi)", "فارسی", "Native", "زبان مادری", 90),
    ("Dari", "دری", "Native", "زبان مادری", 100),
    ("English", "انگلیسی", "Good working proficiency", "تسلط کاری خوب", 110),
]

CATEGORIES = {
    "web": ("Web development", "توسعهٔ وب"),
    "ai": ("AI & computer vision", "هوش مصنوعی و بینایی ماشین"),
    "hardware": ("Hardware & sensors", "سخت‌افزار و حس‌گرها"),
}

TECHNOLOGIES = ["Python", "Django", "HTML & CSS", "JavaScript", "OpenCV", "Arduino"]

PROJECTS = [
    {
        "title": "ARSALAN — Personal Portfolio Website",
        "title_fa": "آرسالان — وب‌سایت شخصی",
        "summary": "A bilingual English and Persian portfolio built with Python and Django.",
        "summary_fa": "وب‌سایت شخصی دوزبانهٔ انگلیسی و فارسی که با پایتون و جنگو ساخته شده است.",
        "description": (
            "This is my personal website. It runs on Django and serves the same "
            "content in English and Persian."
        ),
        "description_fa": (
            "این وب‌سایت شخصی من است. با جنگو ساخته شده و همان محتوا را به "
            "انگلیسی و فارسی نمایش می‌دهد."
        ),
        "features": "\n".join(
            [
                "Built with Python and Django",
                "Bilingual English and Persian interface",
                "Responsive layouts with right-to-left support",
                "Dark and light themes",
            ]
        ),
        "features_fa": "\n".join(
            [
                "ساخته‌شده با پایتون و جنگو",
                "رابط دوزبانهٔ انگلیسی و فارسی",
                "چیدمان واکنش‌گرا با پشتیبانی راست‌به‌چپ",
                "پوستهٔ روشن و تاریک",
            ]
        ),
        "category": "web",
        "technologies": ["Python", "Django", "HTML & CSS", "JavaScript"],
        "source_url": "https://github.com/AH1813/arsalan_personal_wesite",
        "order": 10,
    },
    {
        "title": "City Market — Online Grocery Store",
        "title_fa": "سایت مارکت — فروشگاه آنلاین مواد غذایی",
        "summary": "A Persian online grocery store built with Django, with products, a cart and orders.",
        "summary_fa": "فروشگاه آنلاین فارسی مواد غذایی با جنگو، شامل محصولات، سبد خرید و سفارش.",
        "description": (
            "A demonstration grocery storefront for Persian-speaking users. It "
            "runs on PythonAnywhere."
        ),
        "description_fa": (
            "یک فروشگاه نمونه برای کاربران فارسی‌زبان. این پروژه روی "
            "PythonAnywhere اجرا شده است."
        ),
        "features": "\n".join(
            [
                "Python and Django backend",
                "Product and category management",
                "Shopping cart and order flow",
                "Right-to-left Persian interface",
            ]
        ),
        "features_fa": "\n".join(
            [
                "بک‌اند پایتون و جنگو",
                "مدیریت محصولات و دسته‌بندی‌ها",
                "سبد خرید و ثبت سفارش",
                "رابط فارسی و راست‌به‌چپ",
            ]
        ),
        "status": "Demo project; no payment gateway or SMS integration.",
        "status_fa": "پروژهٔ نمونه؛ بدون درگاه پرداخت یا پیامک.",
        "category": "web",
        "technologies": ["Python", "Django", "HTML & CSS"],
        "source_url": "https://github.com/AH1813/SabzMarket",
        "order": 20,
    },
    {
        "title": "Face Recognition AI",
        "title_fa": "تشخیص چهره با هوش مصنوعی",
        "summary": "A Python and OpenCV application that finds faces and names registered people.",
        "summary_fa": "برنامه‌ای با پایتون و OpenCV که چهره‌ها را پیدا می‌کند و نام افراد ثبت‌شده را نشان می‌دهد.",
        "description": (
            "A personal project that recognises registered people and displays "
            "their names. The project is complete and works."
        ),
        "description_fa": (
            "یک پروژهٔ شخصی که افراد ثبت‌شده را تشخیص می‌دهد و نامشان را نشان "
            "می‌دهد. پروژه کامل شده و کار می‌کند."
        ),
        "features": "\n".join(
            [
                "Face detection with OpenCV",
                "Recognition of registered people",
                "Name of the recognised person shown on screen",
            ]
        ),
        "features_fa": "\n".join(
            [
                "تشخیص چهره با OpenCV",
                "تشخیص افراد ثبت‌شده",
                "نمایش نام فرد شناسایی‌شده روی صفحه",
            ]
        ),
        # No source_url: the repository is not confirmed, so no link is shown.
        "category": "ai",
        "technologies": ["Python", "OpenCV"],
        "source_url": "",
        "order": 30,
    },
    {
        "title": "Personal AI Chatbot",
        "title_fa": "چت‌بات شخصی هوش مصنوعی",
        "summary": "A personal chatbot project focused on conversation. It is still in development.",
        "summary_fa": "پروژهٔ شخصی چت‌بات با تمرکز بر گفت‌وگو. هنوز در حال توسعه است.",
        "description": (
            "The project is not complete. It currently focuses on conversational "
            "interaction."
        ),
        "description_fa": "این پروژه کامل نشده است و فعلاً روی گفت‌وگوی متنی تمرکز دارد.",
        "features": "",
        "features_fa": "",
        "status": "In development",
        "status_fa": "در حال توسعه",
        "category": "ai",
        "technologies": ["Python"],
        "source_url": "",
        "order": 40,
    },
    {
        "title": "Arduino Sensor Experiments",
        "title_fa": "آزمایش‌های حس‌گر با آردوینو",
        "summary": "Practical Arduino experiments with an LDR light sensor and a PIR motion sensor.",
        "summary_fa": "آزمایش‌های عملی با آردوینو، حس‌گر نور LDR و حس‌گر حرکت PIR.",
        "description": (
            "Academic and personal experiments with simple sensors. They are not "
            "a finished smart-home product."
        ),
        "description_fa": (
            "آزمایش‌های درسی و شخصی با حس‌گرهای ساده. این‌ها یک محصول تجاری "
            "خانهٔ هوشمند نیستند."
        ),
        "features": "\n".join(
            [
                "LDR light sensor experiments",
                "PIR motion sensor experiments",
                "Sensor values read in the Arduino Serial Monitor",
                "Basic sensor-based automation tests",
            ]
        ),
        "features_fa": "\n".join(
            [
                "آزمایش با حس‌گر نور LDR",
                "آزمایش با حس‌گر حرکت PIR",
                "خواندن مقدار حس‌گرها در Serial Monitor آردوینو",
                "آزمایش‌های سادهٔ خودکارسازی بر پایهٔ حس‌گر",
            ]
        ),
        "category": "hardware",
        "technologies": ["Arduino"],
        "source_url": "",
        "order": 50,
    },
]


def _is_placeholder(value: str, prefixes: tuple[str, ...]) -> bool:
    text = (value or "").strip()
    return not text or text.startswith(prefixes)


def _fill_identity(site: SiteSettings) -> list[str]:
    """Write identity fields that still hold their shipped default."""
    changed = []
    for field, (default, value) in IDENTITY.items():
        if (getattr(site, field) or "").strip() in ("", default):
            setattr(site, field, value)
            changed.append(field)
    if _is_placeholder(site.biography, BIOGRAPHY_PLACEHOLDER):
        site.biography = BIOGRAPHY
        changed.append("biography")
    if _is_placeholder(site.biography_fa, BIOGRAPHY_PLACEHOLDER):
        site.biography_fa = BIOGRAPHY_FA
        changed.append("biography_fa")
    if _is_placeholder(site.about_short, ABOUT_SHORT_PLACEHOLDER):
        site.about_short = ABOUT_SHORT
        changed.append("about_short")
    if _is_placeholder(site.about_short_fa, ABOUT_SHORT_PLACEHOLDER):
        site.about_short_fa = ABOUT_SHORT_FA
        changed.append("about_short_fa")
    site.save()
    return changed


def _upgrade_generic_education() -> bool:
    """Turn the seeded generic row into the real university record, in place."""
    entry = Experience.objects.filter(seed_key=GENERIC_EDUCATION["seed_key"]).first()
    if entry is None:
        return False
    untouched = all(
        (getattr(entry, field) or "").strip() == value.strip()
        for field, value in (
            ("role", GENERIC_EDUCATION["role"]),
            ("role_fa", GENERIC_EDUCATION["role_fa"]),
            ("description", GENERIC_EDUCATION["description"]),
            ("description_fa", GENERIC_EDUCATION["description_fa"]),
        )
    )
    if not untouched:
        return False
    for field, value in EDUCATION[0].items():
        if field != "seed_key":
            setattr(entry, field, value)
    entry.save()
    return True


def _seed_education() -> int:
    created = 1 if _upgrade_generic_education() else 0
    for spec in EDUCATION + [CERTIFICATE]:
        if Experience.objects.filter(seed_key=spec["seed_key"]).exists():
            continue
        if Experience.objects.filter(role__iexact=spec["role"]).exists():
            continue
        if Experience.objects.filter(role_fa__iexact=spec["role_fa"]).exists():
            continue
        Experience.objects.create(is_visible=True, **spec)
        created += 1
    return created


def _seed_skills() -> int:
    created = 0
    rows = SKILLS + [(name, name_fa, "spoken", level, level_fa, order)
                     for name, name_fa, level, level_fa, order in SPOKEN_LANGUAGES]
    for name, name_fa, category, level, level_fa, order in rows:
        if Skill.objects.filter(name__iexact=name).exists():
            continue
        Skill.objects.create(
            name=name,
            name_fa=name_fa,
            category=category,
            level=level,
            level_fa=level_fa,
            order=order,
            is_featured=category != "spoken",
        )
        created += 1
    return created


def _seed_projects() -> int:
    categories = {}
    for key, (name, name_fa) in CATEGORIES.items():
        category, _ = ProjectCategory.objects.get_or_create(
            name=name, defaults={"name_fa": name_fa, "slug": f"resume-{key}"}
        )
        categories[key] = category

    technologies = {}
    for name in TECHNOLOGIES:
        technology, _ = Technology.objects.get_or_create(
            name=name, defaults={"slug": slugify(name)}
        )
        technologies[name] = technology

    created = 0
    for spec in PROJECTS:
        if Project.all_objects.filter(title__iexact=spec["title"]).exists():
            continue
        if Project.all_objects.filter(title_fa__iexact=spec["title_fa"]).exists():
            continue
        data = {
            key: value
            for key, value in spec.items()
            if key not in ("category", "technologies")
        }
        project = Project.objects.create(
            **data,
            category=categories[spec["category"]],
            featured=True,
            is_published=True,
        )
        project.technologies.set([technologies[name] for name in spec["technologies"]])
        created += 1
    return created


def _seed_github_link(site: SiteSettings) -> bool:
    if not site.pk:
        return False
    if SocialLink.objects.filter(url__iexact=GITHUB_URL).exists():
        return False
    SocialLink.objects.create(
        site=site, platform="github", label="GitHub", url=GITHUB_URL, order=10
    )
    return True


class Command(BaseCommand):
    help = "Add the owner's verified résumé content: identity, studies, skills and projects."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would change without writing anything.",
        )

    def handle(self, *args, **options):
        site = SiteSettings.load()
        if options["dry_run"]:
            self.stdout.write(
                "Dry run: the command would fill the site identity, two education "
                "entries, the certificate, the skills, the spoken languages and "
                f"{len(PROJECTS)} projects."
            )
            return

        with transaction.atomic():
            fields = _fill_identity(site)
            studies = _seed_education()
            skills = _seed_skills()
            projects = _seed_projects()
            github = _seed_github_link(SiteSettings.load())

        self.stdout.write(f"Site identity updated: {len(fields)} field(s).")
        self.stdout.write(f"Education and certificate entries created: {studies}.")
        self.stdout.write(f"Skills and languages created: {skills}.")
        self.stdout.write(f"Projects created: {projects}.")
        self.stdout.write(
            "GitHub link added." if github else "GitHub link already present."
        )
        self.stdout.write(self.style.SUCCESS("Résumé content is in place."))
