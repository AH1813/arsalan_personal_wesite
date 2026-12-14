"""Content models for the ARSALAN personal website.

Design notes
------------
* Every piece of visitor-facing text can be edited from Django Admin; nothing
  personal is invented in code.  Missing facts fall back to clearly marked
  placeholder copy stored as field defaults.
* User generated content is bilingual: a base (English) field plus a ``_fa``
  companion.  ``display_*`` properties pick the right variant for the active
  language and gracefully fall back to the base value.
"""

from __future__ import annotations

import math
import re
from urllib.parse import quote

from django.conf import settings
from django.core.exceptions import FieldDoesNotExist
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import ProtectedError
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import slugify
from django.utils.translation import get_language

from .i18n import current_language, translate
from .langtools import localize_number
from .project_art import COVER_SIZE, PROJECT_ART
from .validators import (
    validate_image_content,
    validate_image_extension,
    validate_image_size,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _slug_max_length(model: type[models.Model], field: str = "slug") -> int:
    """Length of the model's slug column, so a generated slug always fits."""
    try:
        return model._meta.get_field(field).max_length or 50
    except FieldDoesNotExist:  # pragma: no cover - defensive
        return 50


def _unique_slug(model: type[models.Model], value: str, field: str = "slug") -> str:
    """Return a slug that fits the column and is unique for ``model``.

    ``Project`` allows 160 characters, ``Article`` 200 and the taxonomy models
    90; truncating to a single hard-coded length would produce a value the
    database (or PostgreSQL in particular) rejects.
    """
    max_length = _slug_max_length(model, field)
    base = slugify(value, allow_unicode=True)[:max_length].strip("-") or "item"
    candidate = base
    counter = 2
    queryset = model._default_manager.all()
    while queryset.filter(**{field: candidate}).exists():
        suffix = f"-{counter}"
        candidate = f"{base[: max_length - len(suffix)].rstrip('-')}{suffix}"
        counter += 1
    return candidate


def _paragraphs(text: str) -> list[str]:
    """Split editable prose on blank lines, dropping empty chunks."""
    return [chunk.strip() for chunk in re.split(r"\n\s*\n", text or "") if chunk.strip()]


class LocalizedContentMixin:
    """Pick the translation for the active language with a safe fallback."""

    def localized(self, field_name: str) -> str:
        base = getattr(self, field_name, "") or ""
        lang = get_language() or settings.LANGUAGE_CODE
        if lang == settings.LANGUAGE_CODE:
            return base
        translated = getattr(self, f"{field_name}_{lang}", "") or ""
        return translated or base

    def localized_language(self, field_name: str) -> str:
        """Language actually used by ``localized`` for this field.

        Persian pages fall back to English when a translation is empty; the
        templates mark those blocks with ``lang``/``dir`` so English text is
        never presented as if it were Persian.
        """
        lang = (get_language() or settings.LANGUAGE_CODE).split("-")[0]
        if lang != settings.LANGUAGE_CODE and (
            getattr(self, f"{field_name}_{lang}", "") or ""
        ).strip():
            return lang
        return settings.LANGUAGE_CODE


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("created", auto_now_add=True)
    updated_at = models.DateTimeField("updated", auto_now=True)

    class Meta:
        abstract = True


class PublishQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True, published_at__lte=timezone.now())


class PublishManager(models.Manager.from_queryset(PublishQuerySet)):
    pass


class PublishableModel(TimeStampedModel):
    """Shared publishing workflow for projects and articles."""

    is_published = models.BooleanField("published", default=True)
    published_at = models.DateTimeField("publication date", default=timezone.now)

    objects = PublishManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        ordering = ["-published_at", "-created_at"]

    def save(self, *args, **kwargs):
        """Keep ``published_at`` honest across the draft → published change.

        * a new item without a date gets one,
        * publishing a draft that carried a past date (for example the default
          value it received while it was still a draft) stamps “now”,
        * intentionally scheduled future dates are preserved,
        * editing an already published item never rewrites its date.
        """
        now = timezone.now()
        if self.is_published:
            was_draft = False
            if self.pk and not self._state.adding:
                previous = (
                    type(self)
                    .all_objects.filter(pk=self.pk)
                    .values_list("is_published", flat=True)
                    .first()
                )
                was_draft = previous is False
            if not self.published_at or (was_draft and self.published_at <= now):
                self.published_at = now
        super().save(*args, **kwargs)

    @classmethod
    def publish(cls, queryset):
        """Publish drafts in bulk, preserving schedules and existing dates."""
        now = timezone.now()
        drafts = queryset.filter(is_published=False)
        updated = drafts.filter(published_at__lte=now).update(
            is_published=True, published_at=now
        )
        updated += drafts.filter(published_at__gt=now).update(is_published=True)
        return updated


# ---------------------------------------------------------------------------
# Site identity
# ---------------------------------------------------------------------------
class SiteSettings(TimeStampedModel, LocalizedContentMixin):
    """Singleton holding every editable, site-wide piece of copy."""

    brand_name = models.CharField(max_length=60, default="ARSALAN")
    full_name = models.CharField(
        max_length=120,
        default="Arsalan",
        help_text="Shown in the hero, footer and page metadata.",
    )
    full_name_fa = models.CharField(max_length=120, blank=True, default="ارسلان")
    job_title = models.CharField(
        max_length=140,
        default="Software Developer",
        help_text="Short professional label, e.g. “Full-stack Django developer”.",
    )
    job_title_fa = models.CharField(
        max_length=140,
        blank=True,
        default="توسعه‌دهنده نرم‌افزار",
    )

    hero_eyebrow = models.CharField(
        max_length=120, default="Personal website · Portfolio"
    )
    hero_eyebrow_fa = models.CharField(
        max_length=120, blank=True, default="وب‌سایت شخصی · نمونه‌کارها"
    )
    hero_title = models.CharField(max_length=120, default="Turning Ideas Into Reality")
    hero_title_fa = models.CharField(
        max_length=120, blank=True, default="ایده‌ها را به واقعیت تبدیل می‌کنم"
    )
    hero_title_accent = models.CharField(
        max_length=120,
        blank=True,
        default="",
        help_text="Optional highlighted (gold) part of the headline.",
    )
    hero_title_accent_fa = models.CharField(max_length=120, blank=True, default="")
    hero_lead = models.TextField(
        default=(
            "With modern technologies and creative mind, I build digital "
            "experiences that make a difference."
        )
    )
    hero_lead_fa = models.TextField(
        blank=True,
        default=(
            "با فناوری‌های مدرن و نگاهی خلاق، تجربه‌های دیجیتالی می‌سازم که "
            "تفاوت ایجاد می‌کنند."
        ),
    )

    about_short = models.TextField(
        default=(
            "Replace this short introduction with a few lines about what you build "
            "and what you are curious about right now."
        ),
        help_text="Homepage “About” teaser (2–3 sentences).",
    )
    about_short_fa = models.TextField(
        blank=True,
        default=(
            "این معرفی کوتاه را با چند خط درباره آنچه می‌سازید و آنچه اکنون "
            "کنجکاوتان کرده است جایگزین کنید."
        ),
    )
    biography = models.TextField(
        default=(
            "Your biography goes here. Use Django Admin → Site settings to tell "
            "your story: where you started, what you focus on today, and the kind "
            "of work you want to be known for. This paragraph is a clearly marked "
            "placeholder so the layout stays complete until you write it."
        ),
        help_text="Full biography shown on the About page.",
    )
    biography_fa = models.TextField(
        blank=True,
        default=(
            "زندگی‌نامه‌تان اینجا قرار می‌گیرد. با استفاده از پنل مدیریت → "
            "تنظیمات سایت داستان خود را بگویید: از کجا شروع کردید، امروز روی "
            "چه چیزی تمرکز دارید و می‌خواهید به چه کاری شناخته شوید. این "
            "پاراگراف جایگزین موقتی است تا پیش از نوشتن متن واقعی، چیدمان "
            "صفحه کامل بماند."
        ),
    )
    philosophy_quote = models.TextField(
        default="Stay curious.\nMake things that matter.",
        help_text="Short personal motto. Line breaks are preserved.",
    )
    philosophy_quote_fa = models.TextField(
        blank=True, default="کنجکاو بمانید.\nچیزهایی بسازید که اهمیت دارند."
    )

    availability_status = models.CharField(
        max_length=120,
        default="Open to new projects",
        help_text="E.g. “Available from March”, “Not taking new work”.",
    )
    availability_status_fa = models.CharField(
        max_length=120, blank=True, default="آماده همکاری در پروژه‌های جدید"
    )
    location = models.CharField(
        max_length=120, default="Remote · worldwide", blank=True
    )
    location_fa = models.CharField(
        max_length=120, blank=True, default="دورکاری · سراسر جهان"
    )

    email = models.EmailField(
        blank=True, help_text="Public contact address. Leave empty to hide it."
    )
    phone = models.CharField(max_length=40, blank=True)
    resume_url = models.URLField(
        blank=True, help_text="Link to a hosted PDF résumé (https://…)."
    )

    footer_note = models.CharField(
        max_length=160,
        default="Designed with intention. Built for what’s next.",
    )
    footer_note_fa = models.CharField(
        max_length=160, blank=True, default="با نیت طراحی شده. برای آینده ساخته شده."
    )

    meta_description = models.CharField(
        max_length=200,
        default=(
            "The personal website of Arsalan — selected projects, writing and a "
            "direct way to get in touch."
        ),
        help_text="Default meta description / social preview text (max 200 chars).",
    )
    meta_description_fa = models.CharField(
        max_length=200,
        blank=True,
        default="وب‌سایت شخصی ارسلان — پروژه‌های منتخب، نوشته‌ها و راهی مستقیم برای تماس.",
    )
    og_image = models.ImageField(
        "social preview image",
        upload_to="site/",
        blank=True,
        validators=[
            validate_image_extension,
            validate_image_size,
            validate_image_content,
        ],
        help_text="Optional 1200×630 image used for link previews.",
    )

    class Meta:
        verbose_name = "site settings"
        verbose_name_plural = "site settings"

    def __str__(self) -> str:
        return "Site settings"

    def save(self, *args, **kwargs):
        self.pk = 1  # enforce the singleton
        if self._state.adding and not self.created_at:
            # A second in-memory instance that claims pk=1 is saved with an
            # UPDATE, which would otherwise write NULL into created_at.
            existing_created = (
                type(self).objects.filter(pk=1).values_list("created_at", flat=True).first()
            )
            if existing_created:
                self.created_at = existing_created
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # pragma: no cover - admin protection
        """The singleton must never disappear: deleting it would drop every
        editable piece of site copy along with its social links."""
        raise ProtectedError(
            "Site settings are a singleton and cannot be deleted.", [self]
        )

    @classmethod
    def load(cls) -> "SiteSettings":
        """Return the singleton, using in-memory defaults when it is absent."""
        instance = cls.objects.filter(pk=1).first()
        return instance or cls()

    # -- localized accessors ------------------------------------------------
    @property
    def display_full_name(self) -> str:
        return self.localized("full_name")

    @property
    def display_job_title(self) -> str:
        return self.localized("job_title")

    @property
    def display_hero_eyebrow(self) -> str:
        return self.localized("hero_eyebrow")

    @property
    def display_hero_title(self) -> str:
        return self.localized("hero_title")

    @property
    def display_hero_title_accent(self) -> str:
        return self.localized("hero_title_accent")

    @property
    def display_hero_lead(self) -> str:
        return self.localized("hero_lead")

    @property
    def display_about_short(self) -> str:
        return self.localized("about_short")

    @property
    def display_biography(self) -> str:
        return self.localized("biography")

    @property
    def display_philosophy_quote(self) -> str:
        return self.localized("philosophy_quote")

    @property
    def display_availability_status(self) -> str:
        return self.localized("availability_status")

    @property
    def display_location(self) -> str:
        return self.localized("location")

    @property
    def display_footer_note(self) -> str:
        return self.localized("footer_note")

    @property
    def display_meta_description(self) -> str:
        return self.localized("meta_description")

    @property
    def biography_is_placeholder(self) -> bool:
        """True while the biography still carries the clearly marked placeholder
        copy, so the About page can keep the layout honest instead of presenting
        placeholder text as the owner's real story."""
        text = self.display_biography
        return text.startswith(
            (
                "Your biography goes here",
                "زندگی\u200cنامه شما اینجا",
                "زندگی\u200cنامه\u200cتان اینجا",
            )
        )

    @property
    def biography_paragraphs(self) -> list[str]:
        return [chunk.strip() for chunk in re.split(r"\n\s*\n", self.display_biography) if chunk.strip()]

    @property
    def philosophy_lines(self) -> list[str]:
        return [line for line in self.display_philosophy_quote.splitlines() if line.strip()]


class SocialLink(models.Model):
    ICON_CHOICES = [
        ("github", "GitHub"),
        ("gitlab", "GitLab"),
        ("linkedin", "LinkedIn"),
        ("x", "X / Twitter"),
        ("instagram", "Instagram"),
        ("facebook", "Facebook"),
        ("telegram", "Telegram"),
        ("youtube", "YouTube"),
        ("dribbble", "Dribbble"),
        ("behance", "Behance"),
        ("stackoverflow", "Stack Overflow"),
        ("whatsapp", "WhatsApp"),
        ("website", "Website"),
        ("email", "Email"),
    ]

    site = models.ForeignKey(
        SiteSettings, related_name="social_links", on_delete=models.CASCADE
    )
    platform = models.CharField(max_length=40, choices=ICON_CHOICES, default="github")
    label = models.CharField(
        max_length=60, blank=True, help_text="Optional custom label."
    )
    url = models.CharField(
        max_length=300,
        help_text="Full URL (https://…) or mailto: address.",
    )
    order = models.PositiveSmallIntegerField(default=0)
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "social link"

    def __str__(self) -> str:
        return self.label or self.get_platform_display()

    @property
    def display_label(self) -> str:
        return self.label or self.get_platform_display()

    @property
    def is_mail(self) -> bool:
        return self.url.startswith("mailto:")


class Skill(LocalizedContentMixin, models.Model):
    CATEGORY_CHOICES = [
        ("languages", "Languages"),
        ("backend", "Backend"),
        ("frontend", "Frontend"),
        ("database", "Databases"),
        ("tools", "Tools & DevOps"),
        ("design", "Design"),
        ("other", "Other"),
        # Human languages, not programming languages: they carry a written
        # level ("Native", "Good working proficiency") instead of a score.
        ("spoken", "Languages spoken"),
    ]

    name = models.CharField(max_length=60)
    name_fa = models.CharField(max_length=60, blank=True)
    level = models.CharField(
        max_length=60,
        blank=True,
        help_text=(
            "Optional honest level, e.g. “Native” or “Practical experience”. "
            "The résumé prints it next to the name when it is set."
        ),
    )
    level_fa = models.CharField(max_length=60, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="backend")
    proficiency = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="0–100. Leave 0 to show the skill without a progress bar.",
    )
    order = models.PositiveSmallIntegerField(default=0)
    is_featured = models.BooleanField(
        default=False, help_text="Featured skills appear on the homepage."
    )

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "skill"

    def __str__(self) -> str:
        return self.name

    @property
    def display_name(self) -> str:
        return self.localized("name")

    @property
    def display_level(self) -> str:
        return self.localized("level")

    def save(self, *args, **kwargs):
        self.proficiency = max(0, min(100, int(self.proficiency or 0)))
        super().save(*args, **kwargs)


class Experience(LocalizedContentMixin, models.Model):
    KIND_CHOICES = [
        ("work", "Work experience"),
        ("learning", "Learning & development"),
        ("education", "Education"),
        ("project", "Personal project"),
        ("achievement", "Achievement"),
        ("certificate", "Course / certificate"),
    ]

    KIND_LABEL = {
        "work": "about.kind_work",
        "learning": "about.kind_learning",
        "education": "about.kind_education",
        "project": "about.kind_project",
        "achievement": "about.kind_achievement",
        "certificate": "about.kind_certificate",
    }

    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="work")
    role = models.CharField(max_length=140, help_text="Job title, degree or award.")
    role_fa = models.CharField(max_length=140, blank=True)
    organization = models.CharField(max_length=140, blank=True)
    organization_fa = models.CharField(max_length=140, blank=True)
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(
        blank=True, null=True, help_text="Leave empty when this is ongoing."
    )
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    description_fa = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    seed_key = models.CharField(
        max_length=60,
        blank=True,
        null=True,
        unique=True,
        editable=False,
    )

    class Meta:
        ordering = ["order", "-start_date", "-pk"]
        verbose_name = "timeline entry"
        verbose_name_plural = "timeline entries"

    def __str__(self) -> str:
        return f"{self.role} — {self.organization}" if self.organization else self.role

    @property
    def display_role(self) -> str:
        return self.localized("role")

    @property
    def display_organization(self) -> str:
        return self.localized("organization")

    @property
    def display_description(self) -> str:
        return self.localized("description")

    @property
    def display_kind(self) -> str:
        """Localized category label ("Learning", "Personal project", …)."""
        return translate(self.KIND_LABEL.get(self.kind, "about.kind_work"), current_language())

    @property
    def period(self) -> str:
        """Human readable range in the active language (admin + templates)."""
        lang = current_language()
        pattern = "Y/m" if lang == "fa" else "M Y"

        def fmt(value) -> str:
            if not value:
                return ""
            return localize_number(date_format(value, pattern), lang)

        start = fmt(self.start_date)
        if self.is_current:
            end = translate("common.present", lang)
        elif self.end_date:
            end = fmt(self.end_date)
        else:
            # A finished entry with no recorded end date must not claim to be
            # ongoing: an empty range is honest, "Present" is not.
            end = ""
        if start and end:
            return f"{start} — {end}"
        return start or end


# ---------------------------------------------------------------------------
# Taxonomy
# ---------------------------------------------------------------------------
class OrderedNamedModel(models.Model):
    name = models.CharField(max_length=80)
    name_fa = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["order", "name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(type(self), self.name)
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        return self.localized("name")


class ProjectCategory(OrderedNamedModel, LocalizedContentMixin):
    class Meta(OrderedNamedModel.Meta):
        verbose_name = "project category"
        verbose_name_plural = "project categories"

    def get_absolute_url(self) -> str:
        return f"{reverse('project_list')}?category={quote(self.slug)}"


class ArticleCategory(OrderedNamedModel, LocalizedContentMixin):
    class Meta(OrderedNamedModel.Meta):
        verbose_name = "article category"
        verbose_name_plural = "article categories"

    def get_absolute_url(self) -> str:
        return f"{reverse('blog_list')}?category={quote(self.slug)}"


class Technology(OrderedNamedModel, LocalizedContentMixin):
    class Meta(OrderedNamedModel.Meta):
        verbose_name = "technology"
        verbose_name_plural = "technologies"


class Tag(OrderedNamedModel, LocalizedContentMixin):
    class Meta(OrderedNamedModel.Meta):
        verbose_name = "tag"


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
class Project(PublishableModel, LocalizedContentMixin):
    title = models.CharField(max_length=140)
    title_fa = models.CharField(max_length=140, blank=True)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    summary = models.CharField(
        max_length=240, help_text="One-line description used on cards and previews."
    )
    summary_fa = models.CharField(max_length=240, blank=True)
    description = models.TextField(
        blank=True,
        help_text="Longer case study shown on the project page. Line breaks are kept.",
    )
    description_fa = models.TextField(blank=True)

    # Optional case-study sections.  Every field is blank by default so an
    # existing project keeps rendering exactly as before; nothing is invented
    # to fill them in.
    problem = models.TextField(
        blank=True,
        help_text=(
            "Optional: the problem or purpose behind the project. Leave blank "
            "to hide the section. A blank line starts a new paragraph."
        ),
    )
    problem_fa = models.TextField(blank=True)
    features = models.TextField(
        blank=True,
        help_text=(
            "Optional: one implemented feature per line; each line becomes a "
            "list item. Leave blank to hide the section."
        ),
    )
    features_fa = models.TextField(blank=True)
    challenges = models.TextField(
        blank=True,
        help_text=(
            "Optional: real development challenges and how they were solved. "
            "Leave blank to hide the section. A blank line starts a new paragraph."
        ),
    )
    challenges_fa = models.TextField(blank=True)
    status = models.CharField(
        max_length=160,
        blank=True,
        help_text=(
            "Optional: the verified outcome or current status, e.g. “Live” or "
            "“In development”. Leave blank when it is not known."
        ),
    )
    status_fa = models.CharField(max_length=160, blank=True)

    cover_image = models.ImageField(
        upload_to="projects/",
        blank=True,
        validators=[
            validate_image_extension,
            validate_image_size,
            validate_image_content,
        ],
    )
    category = models.ForeignKey(
        ProjectCategory,
        related_name="projects",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    technologies = models.ManyToManyField(
        Technology, related_name="projects", blank=True
    )
    live_url = models.URLField("live demo URL", blank=True)
    source_url = models.URLField("source code URL", blank=True)

    featured = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta(PublishableModel.Meta):
        verbose_name = "project"
        indexes = [
            models.Index(fields=["is_published", "-published_at"]),
            models.Index(fields=["featured"]),
        ]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(Project, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("project_detail", kwargs={"slug": self.slug})

    @property
    def display_title(self) -> str:
        return self.localized("title")

    @property
    def display_summary(self) -> str:
        return self.localized("summary")

    @property
    def display_description(self) -> str:
        return self.localized("description")

    @property
    def description_paragraphs(self) -> list[str]:
        return _paragraphs(self.display_description)

    @property
    def display_problem(self) -> str:
        return self.localized("problem")

    @property
    def problem_paragraphs(self) -> list[str]:
        return _paragraphs(self.display_problem)

    @property
    def display_features(self) -> str:
        return self.localized("features")

    @property
    def feature_lines(self) -> list[str]:
        """One list item per non-empty line (leading bullets are ignored)."""
        lines = []
        for raw in self.display_features.splitlines():
            text = raw.strip().lstrip("-•*").strip()
            if text:
                lines.append(text)
        return lines

    @property
    def display_challenges(self) -> str:
        return self.localized("challenges")

    @property
    def challenge_paragraphs(self) -> list[str]:
        return _paragraphs(self.display_challenges)

    @property
    def display_status(self) -> str:
        return self.localized("status")

    @property
    def initial(self) -> str:
        return (self.display_title or "?")[:1].upper()

    @property
    def cover(self) -> dict | None:
        """Cover image for the cards and the detail hero, or ``None``.

        An uploaded ``cover_image`` wins.  Otherwise the seeded projects use
        the artwork that ships in ``static/img/projects/`` (see
        ``portfolio.project_art``), so a fresh database shows real images
        without a media upload.  ``width``/``height`` are known only for that
        artwork; the CSS reserves the same space for uploads.
        """
        if self.cover_image:
            return {"url": self.cover_image.url, "alt": self.display_title}

        art = PROJECT_ART.get(self.slug)
        if not art:
            return None

        alt = art["alt"] if current_language() == "en" else art["alt_fa"]
        return {
            "url": static(art["file"]),
            "alt": alt,
            "width": COVER_SIZE[0],
            "height": COVER_SIZE[1],
        }


class ProjectImage(TimeStampedModel, LocalizedContentMixin):
    """Optional gallery image for a project, with its own bilingual caption."""

    project = models.ForeignKey(
        Project, related_name="gallery_images", on_delete=models.CASCADE
    )
    image = models.ImageField(
        upload_to="projects/gallery/",
        validators=[
            validate_image_extension,
            validate_image_size,
            validate_image_content,
        ],
    )
    alt_text = models.CharField(
        max_length=160,
        blank=True,
        help_text=(
            "Describes the image for screen readers. Falls back to the caption, "
            "then to the project title."
        ),
    )
    alt_text_fa = models.CharField(max_length=160, blank=True)
    caption = models.CharField(max_length=200, blank=True)
    caption_fa = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "project image"
        verbose_name_plural = "project images"

    def __str__(self) -> str:
        return self.display_caption or f"{self.project.title} — image {self.pk or 'new'}"

    @property
    def display_caption(self) -> str:
        return self.localized("caption")

    @property
    def display_alt_text(self) -> str:
        return (
            self.localized("alt_text")
            or self.display_caption
            or self.project.display_title
        )


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------
class Article(PublishableModel, LocalizedContentMixin):
    title = models.CharField(max_length=180)
    title_fa = models.CharField(max_length=180, blank=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    excerpt = models.CharField(
        max_length=300, help_text="Short teaser shown in listings and previews."
    )
    excerpt_fa = models.CharField(max_length=300, blank=True)
    body = models.TextField(help_text="Article body. Blank lines separate paragraphs.")
    body_fa = models.TextField(blank=True)
    cover_image = models.ImageField(
        upload_to="articles/",
        blank=True,
        validators=[
            validate_image_extension,
            validate_image_size,
            validate_image_content,
        ],
    )
    category = models.ForeignKey(
        ArticleCategory,
        related_name="articles",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    tags = models.ManyToManyField(Tag, related_name="articles", blank=True)

    is_published = models.BooleanField("published", default=False)
    featured = models.BooleanField(default=False)

    class Meta(PublishableModel.Meta):
        verbose_name = "article"
        indexes = [
            models.Index(fields=["is_published", "-published_at"]),
            models.Index(fields=["featured"]),
        ]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(Article, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("article_detail", kwargs={"slug": self.slug})

    @property
    def display_title(self) -> str:
        return self.localized("title")

    @property
    def display_excerpt(self) -> str:
        return self.localized("excerpt")

    @property
    def display_body(self) -> str:
        return self.localized("body")

    @property
    def body_paragraphs(self) -> list[str]:
        return [p.strip() for p in re.split(r"\n\s*\n", self.display_body) if p.strip()]

    @property
    def reading_minutes(self) -> int:
        words = len(re.findall(r"\S+", self.display_body))
        return max(1, math.ceil(words / 200))

    @property
    def initial(self) -> str:
        return (self.display_title or "?")[:1].upper()


# ---------------------------------------------------------------------------
# Contact
# ---------------------------------------------------------------------------
class ContactMessage(models.Model):
    name = models.CharField("name", max_length=100)
    email = models.EmailField("email")
    subject = models.CharField("subject", max_length=160, blank=True)
    message = models.TextField("message")
    created_at = models.DateTimeField("submitted", auto_now_add=True)
    is_read = models.BooleanField("read", default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "contact message"
        verbose_name_plural = "contact messages"
        indexes = [models.Index(fields=["is_read", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.name} — {self.created_at:%Y-%m-%d}" if self.created_at else self.name

    @property
    def short_message(self) -> str:
        text = " ".join(self.message.split())
        return text if len(text) <= 80 else f"{text[:77]}…"
