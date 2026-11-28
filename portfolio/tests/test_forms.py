from django.test import TestCase, override_settings

from portfolio.forms import ContactForm

from .factories import SiteTestCase, contact_payload


@override_settings(CONTACT_MIN_FILL_SECONDS=0)
class ContactFormTests(SiteTestCase):
    def test_valid_form(self):
        form = ContactForm(data=contact_payload())
        self.assertTrue(form.is_valid(), form.errors)

    def test_labels_are_localized(self):
        form = ContactForm(lang="fa")
        self.assertEqual(form.fields["name"].label, "نام شما")
        self.assertEqual(form.fields["message"].label, "پیام شما")

    def test_english_labels(self):
        form = ContactForm(lang="en")
        self.assertEqual(form.fields["name"].label, "Your name")

    def test_required_fields(self):
        form = ContactForm(data=contact_payload(name="", message=""))
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)
        self.assertIn("message", form.errors)

    def test_email_validation(self):
        form = ContactForm(data=contact_payload(email="invalid"))
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_message_minimum_length(self):
        form = ContactForm(data=contact_payload(message="short"))
        self.assertFalse(form.is_valid())
        self.assertIn("message", form.errors)

    def test_subject_is_optional(self):
        form = ContactForm(data=contact_payload(subject=""))
        self.assertTrue(form.is_valid(), form.errors)

    def test_honeypot_detection(self):
        form = ContactForm(data=contact_payload(website="spam"))
        self.assertTrue(form.is_spam)

    def test_honeypot_empty_by_default(self):
        form = ContactForm(data=contact_payload())
        self.assertFalse(form.is_spam)

    def test_missing_timestamp_is_rejected(self):
        form = ContactForm(data=contact_payload(timestamp=""))
        self.assertFalse(form.is_valid())
        self.assertIn("timestamp", form.errors)

    def test_invalid_signature_is_rejected(self):
        form = ContactForm(data=contact_payload(timestamp="tampered"))
        self.assertFalse(form.is_valid())
        self.assertIn("timestamp", form.errors)

    def test_save_creates_message(self):
        form = ContactForm(data=contact_payload())
        self.assertTrue(form.is_valid(), form.errors)
        message = form.save()
        self.assertEqual(message.name, "A Visitor")
        self.assertFalse(message.is_read)

    def test_timestamp_is_provided_on_render(self):
        form = ContactForm()
        self.assertTrue(form["timestamp"].value())
