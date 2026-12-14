"""The owner's résumé content is real, bilingual and never exaggerated."""

from __future__ import annotations

from django.core.management import call_command
from django.utils import translation

from portfolio.models import Experience, Project, SiteSettings, Skill, SocialLink
from portfolio.resume import build_resume
from portfolio.resume_pdf import build_resume_pdf, build_story, text_runs

from .factories import SiteTestCase


def run_seed(*args: str) -> None:
    call_command("seed_resume", *args, verbosity=0)


def section(resume, key):
    return next((item for item in resume.sections if item.key == key), None)


class SeedResumeCommandTests(SiteTestCase):
    def test_command_fills_the_identity(self):
        run_seed()
        site = SiteSettings.load()
        self.assertEqual(site.full_name, "Arsalan Hussaini")
        self.assertEqual(
            site.job_title,
            "Computer Engineering Student | Python & Django Developer",
        )
        self.assertEqual(site.email, "arsalanhossain255@gmail.com")
        self.assertEqual(site.phone, "+98 901 117 5806")
        self.assertEqual(site.location, "Mashhad, Iran")
        self.assertNotIn("Your biography goes here", site.biography)
        self.assertTrue(site.biography_fa)
        self.assertTrue(site.job_title_fa)

    def test_command_keeps_text_the_owner_already_wrote(self):
        site = SiteSettings.load()
        site.job_title = "My own headline"
        site.biography = "A story I wrote myself."
        site.save()
        run_seed()
        site.refresh_from_db()
        self.assertEqual(site.job_title, "My own headline")
        self.assertEqual(site.biography, "A story I wrote myself.")

    def test_command_can_run_twice(self):
        run_seed()
        counts = (
            Experience.objects.count(),
            Skill.objects.count(),
            Project.objects.count(),
        )
        run_seed()
        self.assertEqual(
            counts,
            (
                Experience.objects.count(),
                Skill.objects.count(),
                Project.objects.count(),
            ),
        )
        self.assertEqual(SocialLink.objects.filter(url__contains="github.com").count(), 1)

    def university(self) -> Experience:
        return Experience.objects.get(role__icontains="Bachelor's Degree")

    def institute(self) -> Experience:
        return Experience.objects.get(role__icontains="Diploma in Civil Engineering")

    def test_university_and_institute_are_separate_records(self):
        run_seed()
        university = self.university()
        institute = self.institute()
        self.assertNotEqual(university.pk, institute.pk)
        self.assertEqual(university.kind, "education")
        self.assertEqual(institute.kind, "education")
        self.assertIn("Imam Reza", university.organization)
        self.assertIn("Bamyan", institute.organization)
        self.assertIn("Civil Engineering", institute.role)

    def test_bachelor_is_current_and_diploma_is_finished(self):
        run_seed()
        university = self.university()
        institute = self.institute()
        self.assertTrue(university.is_current)
        self.assertIsNone(university.end_date)
        self.assertFalse(institute.is_current)
        self.assertIsNone(institute.end_date)
        self.assertIn("1403", university.description)
        self.assertIn("not finished", university.description)
        self.assertIn("Graduated", institute.description)

    def test_no_work_experience_is_invented(self):
        run_seed()
        self.assertFalse(Experience.objects.filter(kind="work").exists())
        self.assertFalse(Experience.objects.filter(kind="achievement").exists())

    def test_certificate_is_recorded_without_invented_details(self):
        run_seed()
        certificate = Experience.objects.get(seed_key="resume-certificate-python-ferdowsi")
        self.assertEqual(certificate.kind, "certificate")
        self.assertEqual(certificate.role, "Python Programming")
        self.assertIn("Ferdowsi", certificate.organization)
        self.assertIn("2025", certificate.organization)
        self.assertIn("Certificate of Completion", certificate.description)
        self.assertIsNone(certificate.start_date)
        self.assertIsNone(certificate.end_date)

    def test_skills_match_the_confirmed_levels(self):
        run_seed()
        expected = {
            "Python": "Practical experience",
            "Django": "Practical experience",
            "HTML & CSS": "Practical experience",
            "JavaScript": "Basic familiarity",
            "Git & GitHub": "Practical experience",
            "OpenCV": "Project experience",
            "Arduino": "Basic practical experience",
            "AI tools": "Familiarity",
        }
        for name, level in expected.items():
            with self.subTest(skill=name):
                self.assertEqual(Skill.objects.get(name=name).level, level)
        self.assertFalse(Skill.objects.filter(name__icontains="expert").exists())

    def test_spoken_languages_are_separate_from_technical_skills(self):
        run_seed()
        spoken = Skill.objects.filter(category="spoken")
        self.assertEqual(
            list(spoken.values_list("name", "level")),
            [
                ("Persian (Farsi)", "Native"),
                ("Dari", "Native"),
                ("English", "Good working proficiency"),
            ],
        )

    def test_projects_carry_only_confirmed_links(self):
        run_seed()
        face = Project.objects.get(title="Face Recognition AI")
        self.assertEqual(face.source_url, "")
        self.assertIn("OpenCV", face.features)
        portfolio = Project.objects.get(title__startswith="ARSALAN")
        self.assertEqual(
            portfolio.source_url, "https://github.com/AH1813/arsalan_personal_wesite"
        )
        market = Project.objects.get(title__startswith="City Market")
        self.assertEqual(market.source_url, "https://github.com/AH1813/SabzMarket")
        self.assertIn("no payment gateway", market.status)

    def test_chatbot_is_marked_as_in_development(self):
        run_seed()
        chatbot = Project.objects.get(title="Personal AI Chatbot")
        self.assertEqual(chatbot.status, "In development")
        self.assertEqual(chatbot.status_fa, "در حال توسعه")
        for word in ("voice", "voice command", "computer control"):
            self.assertNotIn(word, chatbot.description.lower())

    def test_generic_seeded_education_is_upgraded_in_place(self):
        # Migration 0009 already seeded a generic education row; the command
        # must recognise it instead of adding a second, vaguer record.
        generic = Experience.objects.get(
            seed_key="journey-education-computer-technology"
        )
        run_seed()
        generic.refresh_from_db()
        self.assertIn("Imam Reza", generic.organization)
        self.assertTrue(generic.is_current)
        self.assertEqual(
            Experience.objects.filter(role__icontains="Bachelor's Degree").count(), 1
        )

    def test_customised_journey_entry_is_not_overwritten(self):
        generic = Experience.objects.get(
            seed_key="journey-education-computer-technology"
        )
        generic.role = "My own study note"
        generic.save()
        run_seed()
        generic.refresh_from_db()
        self.assertEqual(generic.role, "My own study note")
        self.assertTrue(Experience.objects.filter(role__icontains="Bachelor's").exists())

    def test_dry_run_writes_nothing(self):
        before = Experience.objects.count()
        run_seed("--dry-run")
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Experience.objects.count(), before)
        self.assertEqual(SiteSettings.load().full_name, "Arsalan")


class ResumeContentTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        run_seed()
        self.resume = build_resume("en")

    def test_sections_are_the_expected_ones(self):
        keys = [item.key for item in self.resume.sections]
        self.assertEqual(
            keys,
            ["summary", "skills", "projects", "education", "certificates", "languages"],
        )
        self.assertNotIn("experience", keys, "no employment was confirmed")

    def test_education_only_lists_real_education(self):
        education = section(self.resume, "education")
        titles = [entry.title for entry in education.entries]
        self.assertEqual(len(titles), 2)
        self.assertIn("Bachelor's Degree in Computer Engineering", titles)
        self.assertIn("Technical and Vocational Diploma in Civil Engineering", titles)
        self.assertTrue(any("Present" in entry.meta for entry in education.entries))

    def test_spoken_languages_are_not_repeated_as_technical_skills(self):
        skills = section(self.resume, "skills")
        items = [item for group in skills.groups for item in group.items]
        self.assertNotIn("English", items)
        self.assertIn("Python", items)

    def test_chat_details_reach_both_languages(self):
        persian = build_resume("fa")
        self.assertEqual(persian.name, "ارسلان حسینی")
        self.assertIn("پایتون", [i for g in section(persian, "skills").groups for i in g.items])
        languages = section(persian, "languages")
        self.assertEqual(languages.heading, "زبان‌ها")
        self.assertEqual([entry.title for entry in languages.entries], ["فارسی", "دری", "انگلیسی"])

    def test_cv_links_stay_professional(self):
        labels = [link.label for link in self.resume.links]
        self.assertIn("GitHub", labels)
        for social in ("Instagram", "Telegram", "Facebook"):
            self.assertNotIn(social, labels)

    def test_pdf_contains_the_real_cv(self):
        pdf = build_resume_pdf(build_resume("en"))
        self.assertTrue(pdf.startswith(b"%PDF"))
        story = text_runs(build_story(build_resume("en")))
        text = " ".join(story)
        self.assertIn("Arsalan Hussaini", text)
        self.assertIn("Imam Reza International University", text)
        self.assertIn("Bamyan Technical and Vocational Institute", text)
        self.assertIn("Python Programming", text)
        self.assertIn("Face Recognition AI", text)
        self.assertIn("Native", text)

    def test_persian_pdf_contains_the_persian_content(self):
        with translation.override("fa"):
            story = text_runs(build_story(build_resume("fa")))
        text = " ".join(story)
        self.assertTrue(text)
        # Shaped Persian text keeps the presentation forms, never raw letters.
        self.assertTrue(any("\ufe70" <= char <= "\ufeff" for char in text))

    def test_both_formats_are_available_from_the_website(self):
        self.assertContains(self.client.get("/resume/"), "/resume/download/")
        self.assertContains(self.client.get("/fa/resume/"), "/fa/resume/download/")
        self.assertEqual(self.client.get("/resume/download/").status_code, 200)
        self.assertEqual(self.client.get("/fa/resume/download/").status_code, 200)

    def test_english_page_shows_the_new_sections(self):
        page = self.client.get("/resume/")
        self.assertContains(page, "Courses &amp; certificates")
        self.assertContains(page, "Ferdowsi University of Mashhad")
        self.assertContains(page, "Good working proficiency")
        self.assertNotContains(page, "Work experience")

    def test_persian_page_shows_the_new_sections(self):
        page = self.client.get("/fa/resume/")
        self.assertContains(page, "دوره‌ها و گواهی‌نامه‌ها")
        self.assertContains(page, "زبان‌ها")
        self.assertContains(page, "زبان مادری")
        self.assertNotContains(page, "تجربهٔ کاری")
