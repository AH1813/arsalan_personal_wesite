"""Admin configuration: a calm, organised content studio for the site owner."""

from __future__ import annotations

from django.contrib import admin, messages
from django.db.models import Count
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    Article,
    ArticleCategory,
    ContactMessage,
    Experience,
    Project,
    ProjectCategory,
    ProjectImage,
    SiteSettings,
    Skill,
    SocialLink,
    Tag,
    Technology,
)


class StyledAdminMixin:
    """Loads the small branded stylesheet for every model page."""

    class Media:
        css = {"all": ("css/admin.css",)}


class ImagePreviewMixin:
    preview_field = "cover_image"

    @admin.display(description="preview")
    def image_preview(self, obj):
        image = getattr(obj, self.preview_field, None)
        if not image:
            return format_html('<span class="admin-muted">—</span>')
        try:
            url = image.url
        except ValueError:
            return format_html('<span class="admin-muted">—</span>')
        return format_html(
            '<img src="{}" alt="" class="admin-thumb" loading="lazy">', url
        )


# ---------------------------------------------------------------------------
# Site identity
# ---------------------------------------------------------------------------
class SocialLinkInline(StyledAdminMixin, admin.TabularInline):
    model = SocialLink
    extra = 1
    fields = ("platform", "label", "url", "order", "is_visible")
    ordering = ("order",)


@admin.register(SiteSettings)
class SiteSettingsAdmin(StyledAdminMixin, admin.ModelAdmin):
    inlines = [SocialLinkInline]
    save_on_top = True
    readonly_fields = ("og_image_preview", "updated_at")

    fieldsets = (
        (
            "Brand identity",
            {
                "fields": (
                    ("brand_name", "full_name", "full_name_fa"),
                    ("job_title", "job_title_fa"),
                    "og_image",
                    "og_image_preview",
                ),
                "description": "The name and short professional label used across the site.",
            },
        ),
        (
            "Homepage hero",
            {
                "fields": (
                    ("hero_eyebrow", "hero_eyebrow_fa"),
                    ("hero_title", "hero_title_fa"),
                    ("hero_title_accent", "hero_title_accent_fa"),
                    ("hero_lead", "hero_lead_fa"),
                ),
                "description": (
                    "The headline is split in two: the plain part and the highlighted "
                    "(gold) part, which is what makes the hero feel designed."
                ),
            },
        ),
        (
            "About & biography",
            {
                "fields": (
                    ("about_short", "about_short_fa"),
                    ("biography", "biography_fa"),
                    ("philosophy_quote", "philosophy_quote_fa"),
                ),
                "description": "Separate paragraphs with a blank line. Persian fields fall back to English when empty.",
            },
        ),
        (
            "Availability & contact",
            {
                "fields": (
                    ("availability_status", "availability_status_fa"),
                    ("location", "location_fa"),
                    ("email", "phone"),
                    "resume_url",
                ),
                "description": (
                    "These details appear on the contact page and in the header of the "
                    "generated PDF résumé. Leave a field empty to hide it; nothing is "
                    "invented. The PDF is rebuilt from this content on every download, "
                    "so resume_url is only needed for an external copy."
                ),
            },
        ),
        (
            "Footer & SEO",
            {
                "fields": (
                    ("footer_note", "footer_note_fa"),
                    ("meta_description", "meta_description_fa"),
                ),
                "classes": ("collapse",),
            },
        ),
        ("Meta", {"fields": ("updated_at",), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="social preview")
    def og_image_preview(self, obj):
        image = obj.og_image
        if not image:
            return format_html('<span class="admin-muted">—</span>')
        try:
            return format_html(
                '<img src="{}" alt="" class="admin-thumb admin-thumb-wide" loading="lazy">',
                image.url,
            )
        except ValueError:
            return format_html('<span class="admin-muted">—</span>')

    def changelist_view(self, request, extra_context=None):
        # There is exactly one settings object; go straight to it.
        obj = SiteSettings.objects.filter(pk=1).first()
        if obj is None and self.has_add_permission(request):
            return super().changelist_view(request, extra_context)
        if obj is not None:
            from django.shortcuts import redirect

            return redirect("admin:portfolio_sitesettings_change", obj.pk)
        return super().changelist_view(request, extra_context)


# ---------------------------------------------------------------------------
# Taxonomy
# ---------------------------------------------------------------------------
class NamedTaxonomyAdmin(StyledAdminMixin, admin.ModelAdmin):
    list_display = ("name", "name_fa", "slug", "order")
    list_editable = ("order",)
    search_fields = ("name", "name_fa", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ProjectCategory)
class ProjectCategoryAdmin(NamedTaxonomyAdmin):
    list_display = ("name", "name_fa", "slug", "total_projects", "order")
    list_editable = ()

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total_projects=Count("projects"))

    @admin.display(description="projects", ordering="total_projects")
    def total_projects(self, obj):
        return obj.total_projects


@admin.register(ArticleCategory)
class ArticleCategoryAdmin(NamedTaxonomyAdmin):
    list_display = ("name", "name_fa", "slug", "total_articles", "order")
    list_editable = ()

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total_articles=Count("articles"))

    @admin.display(description="articles", ordering="total_articles")
    def total_articles(self, obj):
        return obj.total_articles


@admin.register(Technology)
class TechnologyAdmin(NamedTaxonomyAdmin):
    pass


@admin.register(Tag)
class TagAdmin(NamedTaxonomyAdmin):
    pass


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
class ProjectImageInline(StyledAdminMixin, admin.TabularInline):
    """Optional gallery for a project; every image becomes a case-study figure."""

    model = ProjectImage
    extra = 1
    fields = (
        "image",
        "thumbnail",
        "alt_text",
        "alt_text_fa",
        "caption",
        "caption_fa",
        "order",
    )
    readonly_fields = ("thumbnail",)
    ordering = ("order", "pk")

    @admin.display(description="preview")
    def thumbnail(self, obj):
        if not obj or not obj.pk or not obj.image:
            return format_html('<span class="admin-muted">—</span>')
        try:
            url = obj.image.url
        except ValueError:
            return format_html('<span class="admin-muted">—</span>')
        return format_html(
            '<img src="{}" alt="" class="admin-thumb" loading="lazy">', url
        )


@admin.register(Project)
class ProjectAdmin(StyledAdminMixin, ImagePreviewMixin, admin.ModelAdmin):
    inlines = [ProjectImageInline]
    list_display = (
        "image_preview",
        "title",
        "category",
        "technology_list",
        "image_count",
        "featured",
        "is_published",
        "published_at",
    )
    list_display_links = ("title",)
    list_editable = ("featured", "is_published")
    list_filter = ("is_published", "featured", "category", "technologies")
    search_fields = ("title", "title_fa", "summary", "summary_fa", "description")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("category", "technologies")
    date_hierarchy = "published_at"
    save_on_top = True
    actions = ("make_published", "make_draft", "mark_featured", "unmark_featured")
    readonly_fields = ("image_preview", "created_at", "updated_at")

    fieldsets = (
        (
            "Overview",
            {
                "fields": (
                    "title",
                    "title_fa",
                    "slug",
                    ("category", "featured"),
                    ("summary", "summary_fa"),
                    "technologies",
                )
            },
        ),
        (
            "Case study (all optional)",
            {
                "fields": (
                    ("description", "description_fa"),
                    ("problem", "problem_fa"),
                    ("features", "features_fa"),
                    ("challenges", "challenges_fa"),
                    ("status", "status_fa"),
                ),
                "description": (
                    "Every section is optional and only appears on the page when it "
                    "has text. Leave a field empty instead of guessing: an empty "
                    "Persian field falls back to the English text, and the page "
                    "marks that block as English. Add one feature per line."
                ),
            },
        ),
        (
            "Media",
            {
                "fields": ("cover_image", "image_preview"),
                "description": (
                    "The cover is shown at the top of the case study. Extra "
                    "screenshots are added in the Project images gallery below; "
                    "each one needs alt text (falls back to its caption)."
                ),
            },
        ),
        ("Links", {"fields": (("live_url", "source_url"),)}),
        (
            "Publishing",
            {
                "fields": (("is_published", "published_at"), "order"),
                "description": "Drafts never appear on the public site.",
            },
        ),
        ("Timestamps", {"classes": ("collapse",), "fields": ("created_at", "updated_at")}),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(gallery_total=Count("gallery_images"))
        )

    @admin.display(description="technologies")
    def technology_list(self, obj):
        names = [tech.display_name for tech in obj.technologies.all()[:4]]
        return ", ".join(names) if names else "—"

    @admin.display(description="gallery", ordering="gallery_total")
    def image_count(self, obj):
        return obj.gallery_total

    @admin.action(description="Publish selected projects")
    def make_published(self, request, queryset):
        updated = Project.publish(queryset)
        self.message_user(request, f"{updated} project(s) published.", messages.SUCCESS)

    @admin.action(description="Move selected projects to drafts")
    def make_draft(self, request, queryset):
        updated = queryset.update(is_published=False)
        self.message_user(request, f"{updated} project(s) moved to drafts.", messages.SUCCESS)

    @admin.action(description="Mark selected projects as featured")
    def mark_featured(self, request, queryset):
        updated = queryset.update(featured=True)
        self.message_user(request, f"{updated} project(s) featured.", messages.SUCCESS)

    @admin.action(description="Remove featured flag")
    def unmark_featured(self, request, queryset):
        updated = queryset.update(featured=False)
        self.message_user(request, f"{updated} project(s) updated.", messages.SUCCESS)


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------
@admin.register(Article)
class ArticleAdmin(StyledAdminMixin, ImagePreviewMixin, admin.ModelAdmin):
    list_display = (
        "image_preview",
        "title",
        "category",
        "featured",
        "is_published",
        "published_at",
    )
    list_display_links = ("title",)
    list_editable = ("featured", "is_published")
    list_filter = ("is_published", "featured", "category", "tags")
    search_fields = ("title", "title_fa", "excerpt", "body", "tags__name")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("category", "tags")
    date_hierarchy = "published_at"
    save_on_top = True
    actions = ("make_published", "make_draft", "mark_featured")
    readonly_fields = ("image_preview", "created_at", "updated_at", "reading_time")

    fieldsets = (
        (
            "Article",
            {
                "fields": (
                    "title",
                    "title_fa",
                    "slug",
                    ("category", "featured"),
                    ("excerpt", "excerpt_fa"),
                )
            },
        ),
        (
            "Content",
            {
                "fields": (
                    "cover_image",
                    "image_preview",
                    ("body", "body_fa"),
                    "tags",
                ),
                "description": "Use a blank line between paragraphs.",
            },
        ),
        (
            "Publishing",
            {
                "fields": (("is_published", "published_at"), "reading_time"),
                "description": "Keep the article as a draft until it is ready.",
            },
        ),
        ("Timestamps", {"classes": ("collapse",), "fields": ("created_at", "updated_at")}),
    )

    @admin.display(description="reading time")
    def reading_time(self, obj):
        if not obj or not obj.pk:
            return "—"
        return f"{obj.reading_minutes} min"

    @admin.action(description="Publish selected articles")
    def make_published(self, request, queryset):
        updated = Article.publish(queryset)
        self.message_user(request, f"{updated} article(s) published.", messages.SUCCESS)

    @admin.action(description="Move selected articles to drafts")
    def make_draft(self, request, queryset):
        updated = queryset.update(is_published=False)
        self.message_user(request, f"{updated} article(s) moved to drafts.", messages.SUCCESS)

    @admin.action(description="Mark selected articles as featured")
    def mark_featured(self, request, queryset):
        updated = queryset.update(featured=True)
        self.message_user(request, f"{updated} article(s) featured.", messages.SUCCESS)


# ---------------------------------------------------------------------------
# Skills & timeline
# ---------------------------------------------------------------------------
@admin.register(Skill)
class SkillAdmin(StyledAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "name_fa",
        "category",
        "proficiency_bar",
        "is_featured",
        "order",
    )
    list_editable = ("category", "is_featured", "order")
    list_filter = ("category", "is_featured")
    search_fields = ("name", "name_fa")
    list_per_page = 40

    @admin.display(description="proficiency", ordering="proficiency")
    def proficiency_bar(self, obj):
        if not obj.proficiency:
            return format_html('<span class="admin-muted">—</span>')
        return format_html(
            '<span class="admin-bar"><span class="admin-bar-fill" style="width:{}%"></span></span>'
            '<span class="admin-bar-value">{}%</span>',
            obj.proficiency,
            obj.proficiency,
        )


@admin.register(Experience)
class ExperienceAdmin(StyledAdminMixin, admin.ModelAdmin):
    list_display = ("role", "organization", "kind", "period", "is_current", "is_visible", "order")
    list_editable = ("is_visible", "order")
    list_filter = ("kind", "is_visible", "is_current")
    search_fields = ("role", "role_fa", "organization", "description")
    fieldsets = (
        ("Entry", {"fields": (("kind", "is_current"), ("role", "role_fa"), ("organization", "organization_fa"))}),
        ("Dates", {"fields": (("start_date", "end_date"),)}),
        ("Details", {"fields": (("description", "description_fa"), ("order", "is_visible"))}),
    )



# ---------------------------------------------------------------------------
# Contact messages
# ---------------------------------------------------------------------------
@admin.register(ContactMessage)
class ContactMessageAdmin(StyledAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "email",
        "subject_preview",
        "message_preview",
        "is_read",
        "created_at",
    )
    list_filter = ("is_read", "created_at")
    search_fields = ("name", "email", "subject", "message")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_per_page = 30
    actions = ("mark_read", "mark_unread")
    readonly_fields = ("name", "email", "subject", "message", "created_at", "is_read")

    fieldsets = (
        ("Message", {"fields": (("name", "email"), "subject", "message", "created_at", "is_read")}),
    )

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        unread = ContactMessage.objects.filter(is_read=False).count()
        extra_context = extra_context or {}
        extra_context["title"] = f"Contact messages — {unread} unread"
        return super().changelist_view(request, extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        if obj is not None and not obj.is_read:
            ContactMessage.objects.filter(pk=obj.pk).update(is_read=True)
            obj.is_read = True
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.display(description="subject")
    def subject_preview(self, obj):
        return obj.subject or "—"

    @admin.display(description="message")
    def message_preview(self, obj):
        return obj.short_message

    @admin.action(description="Mark selected messages as read")
    def mark_read(self, request, queryset):
        updated = queryset.update(is_read=True)
        self.message_user(request, f"{updated} message(s) marked as read.", messages.SUCCESS)

    @admin.action(description="Mark selected messages as unread")
    def mark_unread(self, request, queryset):
        updated = queryset.update(is_read=False)
        self.message_user(request, f"{updated} message(s) marked as unread.", messages.SUCCESS)
