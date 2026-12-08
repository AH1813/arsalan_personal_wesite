"""Restore the owner's public social profiles on the settings singleton.

Social links are data, not code: they live in the database, so a fresh local
database — or a new production deployment whose database has never been filled
in — starts with none, and the hero/footer social rows stay hidden.  This
command puts the four verified profiles back in one repeatable step.

It is idempotent.  Links are matched by ``platform`` on the SiteSettings
singleton, so a second run updates the rows it already created instead of
adding duplicates, and a placeholder URL is repaired in place.  Rows for any
other platform, and every other table, are left untouched.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from portfolio.models import SiteSettings, SocialLink

# LinkedIn and YouTube are deliberately absent: those accounts were never
# provided, and a guessed URL would be worse than no link at all.
DEFAULT_PROFILES: tuple[tuple[str, str], ...] = (
    ("instagram", "https://www.instagram.com/arsalan.1813_?jplx=MWZ3M2poNmNxdnR1Yg=="),
    ("github", "https://github.com/AH1813"),
    ("telegram", "https://t.me/sa_h7"),
    ("facebook", "https://www.facebook.com/share/1VFDYRoHcs/"),
)

MANAGED_PLATFORMS = tuple(platform for platform, _url in DEFAULT_PROFILES)


class Command(BaseCommand):
    help = (
        "Create or repair the owner's Instagram, GitHub, Telegram and Facebook "
        "links on the site settings singleton."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would change without writing anything.",
        )
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Delete extra duplicate rows for these four platforms.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        prune = options["prune"]
        self._validate()

        site = SiteSettings.load()
        created = updated = unchanged = pruned = 0

        with transaction.atomic():
            if not site.pk:
                self.stdout.write("Site settings do not exist yet; creating the singleton.")
                if not dry_run:
                    site.save()

            for order, (platform, url) in enumerate(DEFAULT_PROFILES, start=1):
                rows = (
                    list(site.social_links.filter(platform=platform).order_by("pk"))
                    if site.pk
                    else []
                )

                if not rows:
                    created += 1
                    self.stdout.write(f"create     {platform:<10} {url}")
                    if not dry_run:
                        SocialLink.objects.create(
                            site=site,
                            platform=platform,
                            url=url,
                            order=order,
                            is_visible=True,
                        )
                    continue

                link = rows[0]
                if link.url == url and link.order == order and link.is_visible:
                    unchanged += 1
                    self.stdout.write(f"unchanged  {platform:<10} {url}")
                else:
                    updated += 1
                    self.stdout.write(f"update     {platform:<10} {url}")
                    if not dry_run:
                        link.url = url
                        link.order = order
                        link.is_visible = True
                        link.save(update_fields=["url", "order", "is_visible"])

                extras = rows[1:]
                if extras:
                    self.stdout.write(
                        self.style.WARNING(
                            f"duplicate  {platform:<10} {len(extras)} extra row(s): "
                            + ", ".join(f"#{row.pk}" for row in extras)
                        )
                    )
                    if prune and not dry_run:
                        SocialLink.objects.filter(
                            pk__in=[row.pk for row in extras]
                        ).delete()
                        pruned += len(extras)

        if not dry_run:
            self._verify(site)

        summary = (
            f"{created} created, {updated} updated, {unchanged} unchanged, "
            f"{pruned} duplicate(s) removed."
        )
        if dry_run:
            summary = f"Dry run — nothing was written. {summary}"
        self.stdout.write(self.style.SUCCESS(summary))

    def _validate(self) -> None:
        """Fail before touching the database if the dataset itself is wrong."""
        renderable = dict(SocialLink.ICON_CHOICES)
        max_length = SocialLink._meta.get_field("url").max_length
        for platform, url in DEFAULT_PROFILES:
            if platform not in renderable:
                raise CommandError(f"{platform!r} is not an icon the site can render.")
            if not url.startswith("https://") or len(url) > max_length:
                raise CommandError(f"{platform}: {url!r} is not a stored https:// URL.")

    def _verify(self, site: SiteSettings) -> None:
        """Re-read the rows so a silent failure is never reported as success."""
        saved: dict[str, str] = {}
        for platform, url in (
            site.social_links.filter(platform__in=MANAGED_PLATFORMS)
            .order_by("order", "pk")
            .values_list("platform", "url")
        ):
            saved.setdefault(platform, url)
        wrong = [
            f"{platform} → {url}"
            for platform, url in DEFAULT_PROFILES
            if saved.get(platform) != url
        ]
        if wrong:
            raise CommandError("Stored URLs do not match: " + "; ".join(wrong))
