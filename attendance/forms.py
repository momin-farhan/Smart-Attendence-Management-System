from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import ContactMessage, Lecture


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "We couldn't sign you in with that username and password. Please check both fields and try again.",
        "inactive": "This account is inactive. Please contact the admin for access.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].error_messages["required"] = "Enter your username to continue."
        self.fields["password"].error_messages["required"] = "Enter your password to continue."
        self.fields["username"].widget.attrs.update(
            {"placeholder": "Enter your username", "autocomplete": "username"}
        )
        self.fields["password"].widget.attrs.update(
            {"placeholder": "Enter your password", "autocomplete": "current-password"}
        )

    def get_invalid_login_error(self):
        return ValidationError(
            "We couldn't sign you in with that username and password. Please check both fields and try again.",
            code="invalid_login",
        )


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=False)
    error_messages = {
        "password_mismatch": "The two password fields did not match. Enter the same password twice.",
    }

    class Meta:
        model = get_user_model()
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""
        self.fields["username"].error_messages.update(
            {
                "required": "Choose a username for the student account.",
                "unique": "That username is already in use. Try another one.",
            }
        )
        self.fields["email"].help_text = "Optional. Add an email if you want support replies tied to this account."
        self.fields["email"].error_messages["invalid"] = "Enter a valid email address."
        self.fields["password1"].error_messages["required"] = "Create a password for this account."
        self.fields["password2"].error_messages["required"] = "Confirm the password to finish registration."
        self.fields["username"].widget.attrs.update(
            {"placeholder": "Choose a username", "autocomplete": "username"}
        )
        self.fields["email"].widget.attrs.update(
            {"placeholder": "Email address (optional)", "autocomplete": "email"}
        )
        self.fields["password1"].widget.attrs.update(
            {"placeholder": "Create a password", "autocomplete": "new-password"}
        )
        self.fields["password2"].widget.attrs.update(
            {"placeholder": "Confirm your password", "autocomplete": "new-password"}
        )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class LectureForm(forms.ModelForm):
    valid_minutes = forms.IntegerField(
        min_value=1,
        max_value=180,
        initial=2,
        label="QR valid for (minutes)",
        help_text="Choose how long the QR code should stay active. Allowed range: 1 to 180 minutes.",
        error_messages={
            "required": "Enter how many minutes the QR should stay active.",
            "min_value": "The QR validity must be at least 1 minute.",
            "max_value": "The QR validity cannot be longer than 180 minutes.",
            "invalid": "Enter a whole number of minutes.",
        },
    )
    latitude = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
    )
    longitude = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
    )
    allowed_radius_meters = forms.IntegerField(
        min_value=1,
        max_value=5000,
        initial=100,
        label="Allowed radius (meters)",
        help_text="Students must be inside this distance from the lecture point to mark attendance.",
        error_messages={
            "required": "Enter the allowed attendance radius in meters.",
            "min_value": "The allowed radius must be at least 1 meter.",
            "max_value": "The allowed radius cannot exceed 5000 meters.",
            "invalid": "Enter a whole number of meters.",
        },
    )

    class Meta:
        model = Lecture
        fields = ("subject", "latitude", "longitude", "allowed_radius_meters")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].help_text = "Use a clear lecture name such as Physics Lab, Maths A1, or Attendance Demo."
        self.fields["subject"].error_messages.update(
            {
                "required": "Enter a lecture subject before generating the QR code.",
                "max_length": "Keep the lecture subject within 100 characters.",
            }
        )
        self.fields["subject"].widget.attrs.update({"placeholder": "Lecture subject"})

    def clean(self):
        cleaned_data = super().clean()
        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")

        if latitude is None or longitude is None:
            raise ValidationError(
                "Allow location access or click the map to choose the lecture point before generating the QR."
            )

        return cleaned_data


class AttendanceLocationForm(forms.Form):
    latitude = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
    )
    longitude = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def clean(self):
        cleaned_data = super().clean()
        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")

        if latitude is None or longitude is None:
            raise ValidationError(
                "Allow location access on your device before marking attendance, then try again."
            )

        return cleaned_data


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ("name", "email", "subject", "message")
        widgets = {
            "message": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Tell us what happened or what help you need"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs.update({"placeholder": "Your name"})
        self.fields["email"].widget.attrs.update({"placeholder": "Your email address"})
        self.fields["subject"].widget.attrs.update({"placeholder": "Subject"})
        self.fields["name"].error_messages["required"] = "Enter your name so we know who is contacting us."
        self.fields["email"].error_messages.update(
            {
                "required": "Enter an email address so we can identify the message.",
                "invalid": "Enter a valid email address.",
            }
        )
        self.fields["subject"].error_messages["required"] = "Enter a short subject for your message."
        self.fields["message"].error_messages["required"] = "Write a short message so we can help you."
