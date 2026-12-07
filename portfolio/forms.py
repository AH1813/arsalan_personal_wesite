"""Forms for the public site."""

from __future__ import annotations

import time

from django import forms
from django.conf import settings
from django.core import signing
from django.core.validators import MaxLengthValidator, MinLengthValidator

from .i18n import current_language, translate
from .models import ContactMessage

CONTACT_TIMESTAMP_SALT = "portfolio.contact.timestamp"


class ContactForm(forms.ModelForm):
    """Validated, spam-resistant contact form.

    Protection layers (no external service required):

    * a honeypot field that is hidden from real visitors,
    * a signed timestamp that rejects instant submissions and stale forms,
    * server-side length validation,
    * session based rate limiting in the view.
    """

    # Honeypot: hidden with CSS, never ``type="hidden"`` so bots still fill it.
    website = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "hp-field",
                "tabindex": "-1",
                "autocomplete": "off",
                "aria-hidden": "true",
            }
        ),
    )
    timestamp = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = ContactMessage
        fields = ("name", "email", "subject", "message")

    def __init__(self, *args, lang: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        lang = lang or current_language()
        self.lang = lang

        def tr(key, **kwargs):
            return translate(key, lang, **kwargs)

        self.fields["name"].label = tr("form.name")
        self.fields["name"].error_messages["required"] = tr("form.name_required")
        # Length limits are validators: setting ``min_length`` after the field is
        # built would not register any validation.
        self.fields["name"].validators = [
            MaxLengthValidator(100, message=tr("form.name_long"))
        ]
        self.fields["name"].widget.attrs.update(
            {
                "placeholder": tr("form.name_placeholder"),
                "autocomplete": "name",
                "maxlength": 100,
                "class": "field-input",
            }
        )

        self.fields["email"].label = tr("form.email")
        self.fields["email"].error_messages["required"] = tr("form.email_invalid")
        self.fields["email"].error_messages["invalid"] = tr("form.email_invalid")
        self.fields["email"].widget.attrs.update(
            {
                "placeholder": tr("form.email_placeholder"),
                "autocomplete": "email",
                "inputmode": "email",
                "class": "field-input",
            }
        )

        self.fields["subject"].label = tr("form.subject")
        self.fields["subject"].required = False
        self.fields["subject"].validators = [
            MaxLengthValidator(160, message=tr("form.subject_long"))
        ]
        self.fields["subject"].widget.attrs.update(
            {
                "placeholder": tr("form.subject_placeholder"),
                "maxlength": 160,
                "class": "field-input",
            }
        )

        self.fields["message"].label = tr("form.message")
        self.fields["message"].error_messages["required"] = tr("form.message_required")
        self.fields["message"].validators = [
            MinLengthValidator(10, message=tr("form.message_short")),
            MaxLengthValidator(5000, message=tr("form.message_long")),
        ]
        self.fields["message"].widget.attrs.update(
            {
                "placeholder": tr("form.message_placeholder"),
                "rows": 6,
                "maxlength": 5000,
                "class": "field-input",
            }
        )

        self.fields["timestamp"].initial = signing.dumps(
            time.time(), salt=CONTACT_TIMESTAMP_SALT
        )

    # -- validation ---------------------------------------------------------
    @property
    def is_spam(self) -> bool:
        return bool((self.data.get("website") or "").strip())

    def clean_timestamp(self) -> str:
        value = self.cleaned_data.get("timestamp") or ""
        if not value:
            raise forms.ValidationError(translate("form.expired", self.lang))
        try:
            submitted_at = signing.loads(
                value,
                salt=CONTACT_TIMESTAMP_SALT,
                max_age=settings.CONTACT_MAX_FORM_AGE,
            )
        except signing.SignatureExpired:
            raise forms.ValidationError(translate("form.expired", self.lang))
        except signing.BadSignature:
            raise forms.ValidationError(translate("form.expired", self.lang))

        if time.time() - float(submitted_at) < settings.CONTACT_MIN_FILL_SECONDS:
            raise forms.ValidationError(translate("form.too_fast", self.lang))
        return value

    def mark_invalid_fields(self) -> None:
        """Expose validation state to assistive technology.

        Called once a bound form has failed validation: every invalid input is
        marked ``aria-invalid`` and linked to its error message with
        ``aria-describedby``, so a screen reader reads the reason with the
        field instead of leaving the visitor with an unannounced red border.
        The first invalid field also receives focus, which puts a keyboard
        user exactly where the correction is needed.
        """
        first = True
        for name in self.fields:
            if not self.errors.get(name):
                continue
            attrs = self.fields[name].widget.attrs
            attrs["aria-invalid"] = "true"
            attrs["aria-describedby"] = f"{self[name].id_for_label}_error"
            if first:
                attrs["autofocus"] = "autofocus"
                first = False

    def clean_message(self) -> str:
        return (self.cleaned_data.get("message") or "").strip()

    def clean_name(self) -> str:
        return (self.cleaned_data.get("name") or "").strip()

    def clean_subject(self) -> str:
        return (self.cleaned_data.get("subject") or "").strip()

    def save(self, commit: bool = True) -> ContactMessage:
        instance = super().save(commit=False)
        instance.name = self.cleaned_data["name"]
        instance.email = self.cleaned_data["email"]
        instance.subject = self.cleaned_data.get("subject", "")
        instance.message = self.cleaned_data["message"]
        if commit:
            instance.save()
        return instance
