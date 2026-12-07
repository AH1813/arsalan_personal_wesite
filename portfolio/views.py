"""Public views for the ARSALAN personal website."""

from __future__ import annotations

import logging
import time
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import ContactForm
from .i18n import current_language, language_direction, translate
from .resume import build_resume
from .models import (
    Article,
    ArticleCategory,
    Experience,
    Project,
    ProjectCategory,
    SiteSettings,
    Skill,
    Tag,
)

logger = logging.getLogger(__name__)

PAGE_SIZE = 6


def t(key: str, **kwargs) -> str:
    return translate(key, current_language(), **kwargs)


def _published_projects():
    return (
        Project.objects.published()
        .select_related("category")
        .prefetch_related("technologies", "gallery_images")
        .order_by("-featured", "order", "-published_at")
    )


def _published_articles():
    return (
        Article.objects.published()
        .select_related("category")
        .prefetch_related("tags")
        .order_by("-published_at")
    )


def _paginate(request, queryset, per_page: int = PAGE_SIZE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------
def home(request):
    projects = list(_published_projects()[:3])
    articles = list(_published_articles()[:3])
    skills = list(Skill.objects.filter(is_featured=True)[:8]) or list(Skill.objects.all()[:8])

    context = {
        "projects": projects,
        "articles": articles,
        "skills": skills,
        "stats": {
            "projects": Project.objects.published().count(),
            "articles": Article.objects.published().count(),
            "skills": Skill.objects.count(),
        },
    }
    return render(request, "portfolio/home.html", context)


# ---------------------------------------------------------------------------
# About
# ---------------------------------------------------------------------------
def about(request):
    # One query for every skill, grouped in Python: the page used to run a
    # separate query per category just to skip the empty ones.
    grouped: dict[str, list[Skill]] = {}
    for skill in Skill.objects.all():
        grouped.setdefault(skill.category, []).append(skill)

    skills_by_category = []
    for code, _label in Skill.CATEGORY_CHOICES:
        items = grouped.get(code)
        if items:
            # The heading is translated at render time so the label follows the
            # active language instead of the model's English choice label.
            skills_by_category.append(
                {"code": code, "label_key": f"skills.cat_{code}", "skills": items}
            )

    context = {
        "skills_by_category": skills_by_category,
        "experiences": Experience.objects.filter(is_visible=True),
        "project_count": Project.objects.published().count(),
    }
    return render(request, "portfolio/about.html", context)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
def project_list(request):
    queryset = _published_projects()

    category_slug = (request.GET.get("category") or "").strip()
    query = (request.GET.get("q") or "").strip()[:100]
    active_category = None

    if category_slug:
        active_category = ProjectCategory.objects.filter(slug=category_slug).first()
        if active_category:
            queryset = queryset.filter(category=active_category)
        else:
            queryset = queryset.none()

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(title_fa__icontains=query)
            | Q(summary__icontains=query)
            | Q(summary_fa__icontains=query)
            | Q(description__icontains=query)
            | Q(technologies__name__icontains=query)
        ).distinct()

    # The featured lead introduces the archive, so it only makes sense while
    # browsing. On a search result page it would show a project that does not
    # match the query and repeat it next to its own card.
    featured_project = None
    if not query:
        featured_qs = Project.objects.published().filter(featured=True)
        if active_category:
            featured_qs = featured_qs.filter(category=active_category)
        featured_project = featured_qs.order_by("-published_at").first()

    # Keep the featured lead visually distinct: it is shown above the grid, so
    # never repeat it inside the grid (whatever position it has in the results).
    grid_qs = queryset
    if featured_project:
        grid_qs = queryset.exclude(pk=featured_project.pk)

    context = {
        "page_obj": _paginate(request, grid_qs),
        "featured_project": featured_project,
        "categories": ProjectCategory.objects.annotate(
            total=Count("projects", filter=Q(projects__is_published=True))
        )
        .filter(total__gt=0)
        .order_by("order", "name"),
        "active_category": active_category,
        "search_query": query,
        "total": queryset.count(),
    }
    return render(request, "portfolio/project_list.html", context)


def project_detail(request, slug: str):
    project = get_object_or_404(_published_projects(), slug=slug)

    related = (
        _published_projects()
        .exclude(pk=project.pk)
        .filter(category=project.category)
        .distinct()[:3]
        if project.category_id
        else _published_projects().exclude(pk=project.pk)[:3]
    )

    technologies = list(project.technologies.all())
    context = {
        "project": project,
        "related_projects": list(related),
        "technologies": technologies,
        "gallery": list(project.gallery_images.all()),
        # Joined once here so the JSON-LD block stays simple and escaped.
        "tech_keywords": ", ".join(tech.display_name for tech in technologies),
    }
    return render(request, "portfolio/project_detail.html", context)


# ---------------------------------------------------------------------------
# Résumé
# ---------------------------------------------------------------------------
def resume(request):
    """Bilingual résumé page; the document itself is built from the database."""
    return render(
        request,
        "portfolio/resume.html",
        {"resume": build_resume(current_language())},
    )


def resume_pdf(request):
    """Generate the PDF for the current language on every request.

    Nothing is stored on disk and no response is cached, so editing a skill, a
    project or a contact detail in Django Admin is visible in the very next
    download.
    """
    # Imported lazily so a missing PDF dependency only affects this endpoint
    # (``manage.py check`` reports it as portfolio.E003).
    from .resume_pdf import build_resume_pdf

    language = current_language()
    data = build_resume(language)
    pdf = build_resume_pdf(data)

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{data.filename}"'
    response["Content-Length"] = str(len(pdf))
    response["Content-Language"] = language
    response["Cache-Control"] = "no-store, max-age=0"
    response["Pragma"] = "no-cache"
    response["X-Robots-Tag"] = "noindex"
    return response


# ---------------------------------------------------------------------------
# Blog
# ---------------------------------------------------------------------------
def blog_list(request):
    queryset = _published_articles()

    category_slug = (request.GET.get("category") or "").strip()
    tag_slug = (request.GET.get("tag") or "").strip()
    query = (request.GET.get("q") or "").strip()[:100]

    active_category = None
    active_tag = None

    if category_slug:
        active_category = ArticleCategory.objects.filter(slug=category_slug).first()
        queryset = queryset.filter(category=active_category) if active_category else queryset.none()

    if tag_slug:
        active_tag = Tag.objects.filter(slug=tag_slug).first()
        queryset = queryset.filter(tags=active_tag) if active_tag else queryset.none()

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(title_fa__icontains=query)
            | Q(excerpt__icontains=query)
            | Q(excerpt_fa__icontains=query)
            | Q(body__icontains=query)
            | Q(tags__name__icontains=query)
        ).distinct()

    context = {
        "page_obj": _paginate(request, queryset),
        "categories": ArticleCategory.objects.annotate(
            total=Count("articles", filter=Q(articles__is_published=True))
        )
        .filter(total__gt=0)
        .order_by("order", "name"),
        "tags": Tag.objects.annotate(
            total=Count("articles", filter=Q(articles__is_published=True))
        )
        .filter(total__gt=0)
        .order_by("name"),
        "active_category": active_category,
        "active_tag": active_tag,
        "search_query": query,
        "total": queryset.count(),
    }
    return render(request, "portfolio/blog_list.html", context)


def article_detail(request, slug: str):
    article = get_object_or_404(_published_articles(), slug=slug)
    published = Article.objects.published()

    related_filter = Q(tags__in=article.tags.all())
    if article.category_id:
        related_filter |= Q(category=article.category)
    related = (
        published.exclude(pk=article.pk)
        .filter(related_filter)
        .distinct()
        .order_by("-published_at")[:3]
    )

    previous_article = (
        published.filter(published_at__lt=article.published_at)
        .order_by("-published_at")
        .first()
    )
    next_article = (
        published.filter(published_at__gt=article.published_at).order_by("published_at").first()
    )

    absolute_url = request.build_absolute_uri(article.get_absolute_url())
    share_title = article.display_title
    context = {
        "article": article,
        "related_articles": list(related),
        "previous_article": previous_article,
        "next_article": next_article,
        "share_links": {
            "x": f"https://twitter.com/intent/tweet?text={quote(share_title)}&url={quote(absolute_url)}",
            "linkedin": f"https://www.linkedin.com/sharing/share-offsite/?url={quote(absolute_url)}",
            "whatsapp": f"https://wa.me/?text={quote(f'{share_title} {absolute_url}')}",
            "email": f"mailto:?subject={quote(share_title)}&body={quote(absolute_url)}",
        },
        "absolute_url": absolute_url,
    }
    return render(request, "portfolio/article_detail.html", context)


# ---------------------------------------------------------------------------
# Contact
# ---------------------------------------------------------------------------
def _contact_form(request) -> ContactForm:
    """Bound form that keeps the visitor's input whenever the page is re-shown."""
    if request.method == "POST":
        return ContactForm(request.POST, lang=current_language())
    return ContactForm(lang=current_language())


def _rate_limited(request) -> bool:
    now = time.time()
    window = max(60, settings.CONTACT_RATE_WINDOW)
    stamps = [ts for ts in request.session.get("contact_submissions", []) if now - ts < window]
    request.session["contact_submissions"] = stamps
    return len(stamps) >= max(1, settings.CONTACT_RATE_LIMIT)


def _record_submission(request) -> None:
    stamps = list(request.session.get("contact_submissions", []))
    stamps.append(time.time())
    request.session["contact_submissions"] = stamps[-20:]


def _notify_new_message(message_obj) -> None:
    """Optional email notification; failures never break the request."""
    recipient = getattr(settings, "CONTACT_NOTIFY_EMAIL", "")
    if not recipient:
        return
    try:
        from django.core.mail import send_mail

        send_mail(
            subject=f"New website message: {message_obj.subject or 'no subject'}",
            message=(
                f"From: {message_obj.name} <{message_obj.email}>\n\n"
                f"{message_obj.message}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            # Failures are caught below and logged: staying silent here would
            # hide a broken mailbox forever while the site looks healthy.
            fail_silently=False,
        )
    except Exception:  # pragma: no cover - notification must never 500
        logger.warning("Contact notification email could not be sent.", exc_info=True)


def contact(request):
    if request.method == "POST":
        if _rate_limited(request):
            messages.error(request, t("form.too_many"))
            return render(
                request,
                "portfolio/contact.html",
                {"form": _contact_form(request), "rate_limited": True},
                status=429,
            )

        form = _contact_form(request)
        if form.is_spam:
            logger.info("Contact form honeypot triggered; submission discarded.")
            messages.success(request, t("contact.success"))
            return redirect("contact")

        if form.is_valid():
            message_obj = form.save()
            _record_submission(request)
            _notify_new_message(message_obj)
            logger.info("New contact message stored (id=%s).", message_obj.pk)
            messages.success(request, t("contact.success"))
            return redirect("contact")

        # The form is re-shown with the visitor's input: mark the fields that
        # need fixing so the errors are announced and focus lands on the first.
        form.mark_invalid_fields()
        messages.error(request, t("contact.error"))

    else:
        form = _contact_form(request)

    return render(request, "portfolio/contact.html", {"form": form})


# ---------------------------------------------------------------------------
# SEO helpers
# ---------------------------------------------------------------------------
def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    from .sitemaps import render_sitemap

    return render_sitemap(request)


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------
def _error_response(request, status: int, template: str):
    return render(
        request,
        template,
        {
            "status_code": status,
            "language_direction": language_direction(current_language()),
        },
        status=status,
    )


def error_400(request, exception=None):
    return _error_response(request, 400, "400.html")


def error_403(request, exception=None):
    return _error_response(request, 403, "403.html")


def error_404(request, exception=None):
    return _error_response(request, 404, "404.html")


def error_500(request):
    return _error_response(request, 500, "500.html")
