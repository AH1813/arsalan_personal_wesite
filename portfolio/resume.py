"""Résumé content, built from the same database as the public website.

Both the HTML résumé page and the generated PDF read this module, so a change
made in Django Admin (site settings, skills, timeline entries, projects, social
links) shows up in the next download without a second copy to maintain.

Nothing is invented here: every string comes from the models, and sections
whose data does not exist are simply left out (an English/persian CV never
claims a job, degree, GPA or certification that was not entered).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from django.conf import settings
from django.utils.text import slugify
from django.utils.translation import override

from .i18n import language_direction, translate
from .models import Experience, Project, SiteSettings, Skill

# How many projects fit comfortably on a one or two page CV.
PROJECT_LIMIT = 6

#: How many bullet points one project may contribute.
PROJECT_BULLETS = 4

#: Chat and photo platforms stay off the CV: a recruiter needs code and work
#: profiles, not a personal social feed.
RESUME_LINK_PLATFORMS = (
    "github",
    "gitlab",
    "linkedin",
    "stackoverflow",
    "behance",
    "dribbble",
    "website",
    "email",
)

# The biography and the homepage teaser ship with clearly marked placeholder
# copy.  A résumé must never print that copy as if it were the owner's story,
# so the first real paragraph wins and placeholders are skipped.
PLACEHOLDER_MARKERS = (
    "Replace this",
    "Your biography goes here",
    "این معرفی کوتاه",
    "زندگی\u200cنامه\u200cتان اینجا",
    "زندگی\u200cنامه شما اینجا",
)


@dataclass(frozen=True)
class ResumeEntry:
    title: str
    meta: str = ""
    lines: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResumeGroup:
    title: str
    items: tuple[str, ...]


@dataclass(frozen=True)
class ResumeSection:
    key: str
    heading: str
    paragraphs: tuple[str, ...] = ()
    groups: tuple[ResumeGroup, ...] = ()
    entries: tuple[ResumeEntry, ...] = ()


@dataclass(frozen=True)
class ResumeContact:
    label: str
    value: str
    url: str = ""
    is_mail: bool = False


@dataclass(frozen=True)
class Resume:
    language: str
    direction: str
    name: str
    headline: str
    filename: str
    sections: tuple[ResumeSection, ...]
    contact: tuple[ResumeContact, ...]
    links: tuple[ResumeContact, ...] = field(default=())

    @property
    def is_rtl(self) -> bool:
        return self.direction == "rtl"


def _t(key: str, language: str, **kwargs) -> str:
    return translate(key, language, **kwargs)


def _paragraphs(text: str) -> list[str]:
    return [chunk.strip() for chunk in re.split(r"\n\s*\n", text or "") if chunk.strip()]


def _lines(text: str) -> list[str]:
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _is_placeholder(text: str) -> bool:
    value = (text or "").strip()
    return not value or value.startswith(PLACEHOLDER_MARKERS)


def _printable_url(url: str) -> str:
    """A short, readable form of a configured link (no scheme, no tracking)."""
    url = (url or "").strip()
    if url.startswith("mailto:"):
        return url[len("mailto:") :]
    parts = urlsplit(url)
    if not parts.scheme and not parts.netloc:
        return url.split("?", 1)[0]
    return f"{parts.netloc}{parts.path}".rstrip("/").split("?", 1)[0]


def _summary_paragraphs(site: SiteSettings) -> list[str]:
    for candidate in (
        site.display_biography,
        site.display_about_short,
        site.display_hero_lead,
    ):
        if not _is_placeholder(candidate):
            return _paragraphs(candidate)
    return []


def _contact(site: SiteSettings, language: str) -> list[ResumeContact]:
    # An unsaved instance only carries the model's default strings, which are
    # not details the owner entered. Printing "Remote · worldwide" on a CV
    # because the settings row was never saved would be invented information,
    # so an unconfigured site shows no contact block at all.
    if not site.pk:
        return []
    items: list[ResumeContact] = []
    if site.email:
        items.append(
            ResumeContact(
                label=_t("contact.email_label", language),
                value=site.email,
                url=f"mailto:{site.email}",
            )
        )
    if site.phone:
        items.append(
            ResumeContact(
                label=_t("contact.phone_label", language), value=site.phone
            )
        )
    if site.display_location:
        items.append(
            ResumeContact(
                label=_t("contact.location_label", language),
                value=site.display_location,
            )
        )
    if site.display_availability_status:
        items.append(
            ResumeContact(
                label=_t("contact.availability_label", language),
                value=site.display_availability_status,
            )
        )
    return items


def _links(site: SiteSettings) -> list[ResumeContact]:
    # ``SiteSettings.load()`` intentionally returns an unsaved instance when the
    # singleton row does not exist yet (a fresh database, or a deployment where
    # the settings were never saved). An unsaved model instance has no primary
    # key, so touching its reverse relation raises
    # ValueError: "'SiteSettings' instance needs to have a primary key value
    # before this relationship can be used."
    # A CV with no links is the honest result until the row exists, so this is
    # guarded rather than allowed to 500 the page and the PDF download.
    if not site.pk:
        return []
    return [
        ResumeContact(
            label=link.display_label,
            value=_printable_url(link.url),
            url="" if link.is_mail else link.url,
            is_mail=link.is_mail,
        )
        for link in site.social_links.filter(
            is_visible=True, platform__in=RESUME_LINK_PLATFORMS
        )
        if (link.url or "").strip()
    ]


def _skill_groups(language: str) -> list[ResumeGroup]:
    grouped: dict[str, list[Skill]] = {}
    # Spoken languages get their own section below; listing them as technical
    # skills would put no score next to them and read like a mistake.
    for skill in Skill.objects.exclude(category="spoken"):
        grouped.setdefault(skill.category, []).append(skill)

    groups = []
    for code, _label in Skill.CATEGORY_CHOICES:
        items = grouped.get(code)
        if not items:
            continue
        groups.append(
            ResumeGroup(
                title=_t(f"skills.cat_{code}", language),
                items=tuple(skill.display_name for skill in items),
            )
        )
    return groups


def _spoken_languages(language: str) -> list[ResumeEntry]:
    """Human languages, printed with the level the owner entered."""
    return [
        ResumeEntry(title=skill.display_name, meta=skill.display_level)
        for skill in Skill.objects.filter(category="spoken")
    ]


def _selected_projects(language: str) -> list[Project]:
    """Featured projects are the owner's selection; fall back to the newest."""
    base = Project.objects.published().prefetch_related("technologies")
    featured = list(base.filter(featured=True).order_by("order", "-published_at")[:PROJECT_LIMIT])
    if featured:
        return featured
    return list(base.order_by("order", "-published_at")[:PROJECT_LIMIT])


def _timeline_entries(kinds: tuple[str, ...], language: str) -> list[ResumeEntry]:
    entries = []
    for item in Experience.objects.filter(is_visible=True, kind__in=kinds):
        # The section heading already names the kind, so repeating it in every
        # entry ("Education · …" under “Education”) only adds noise.
        meta = " · ".join(
            part for part in (item.display_organization, item.period) if part
        )
        entries.append(
            ResumeEntry(
                title=item.display_role,
                meta=meta,
                lines=tuple(_paragraphs(item.display_description)),
            )
        )
    return entries


def build_resume(language: str) -> Resume:
    """Assemble the résumé for ``language`` from the live database."""
    with override(language):
        site = SiteSettings.load()
        summary = _summary_paragraphs(site)
        sections: list[ResumeSection] = []

        if summary:
            sections.append(
                ResumeSection(
                    key="summary",
                    heading=_t("resume.summary", language),
                    paragraphs=tuple(summary),
                )
            )

        groups = _skill_groups(language)
        if groups:
            sections.append(
                ResumeSection(
                    key="skills",
                    heading=_t("resume.skills", language),
                    groups=tuple(groups),
                )
            )

        work = _timeline_entries(("work",), language)
        if work:
            sections.append(
                ResumeSection(
                    key="experience",
                    heading=_t("resume.experience", language),
                    entries=tuple(work),
                )
            )

        projects = []
        for project in _selected_projects(language):
            technology_names = " · ".join(
                tech.display_name for tech in project.technologies.all()
            )
            meta = technology_names
            if project.display_status:
                meta = " · ".join(
                    part
                    for part in (
                        technology_names,
                        f"{_t('resume.status_label', language)}: {project.display_status}",
                    )
                    if part
                )
            # Bullet points are the substance of a project entry. A project
            # without them falls back to its first paragraph.
            lines = project.feature_lines[:PROJECT_BULLETS]
            if not lines:
                lines = project.description_paragraphs[:1]
            projects.append(
                ResumeEntry(
                    title=project.display_title,
                    meta=meta,
                    lines=tuple(line for line in lines if line),
                )
            )
        if projects:
            sections.append(
                ResumeSection(
                    key="projects",
                    heading=_t("resume.projects", language),
                    entries=tuple(projects),
                )
            )

        # Education is only what the owner entered as education: self-directed
        # learning stays on the About page instead of blurring a CV.
        study = _timeline_entries(("education",), language)
        if study:
            sections.append(
                ResumeSection(
                    key="education",
                    heading=_t("resume.education", language),
                    entries=tuple(study),
                )
            )

        certificates = _timeline_entries(("certificate",), language)
        if certificates:
            sections.append(
                ResumeSection(
                    key="certificates",
                    heading=_t("resume.certificates", language),
                    entries=tuple(certificates),
                )
            )

        languages = _spoken_languages(language)
        if languages:
            sections.append(
                ResumeSection(
                    key="languages",
                    heading=_t("resume.languages", language),
                    entries=tuple(languages),
                )
            )

        achievements = _timeline_entries(("achievement",), language)
        if achievements:
            sections.append(
                ResumeSection(
                    key="achievements",
                    heading=_t("resume.achievements", language),
                    entries=tuple(achievements),
                )
            )

        base_name = slugify((site.full_name or "").strip()) or "resume"
        return Resume(
            language=language,
            direction=language_direction(language),
            name=site.display_full_name.strip() or site.brand_name.strip() or "ARSALAN",
            headline=site.display_job_title.strip(),
            filename=f"{base_name}-resume-{language}.pdf",
            sections=tuple(sections),
            contact=tuple(_contact(site, language)),
            links=tuple(_links(site)),
        )
