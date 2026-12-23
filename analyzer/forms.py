import os

from django import forms
from django.conf import settings

from .models import Resume


def validate_resume_file(uploaded_file):
    """Validate uploaded resume file extension and maximum allowed size."""
    if not uploaded_file:
        raise forms.ValidationError("Please choose a PDF or DOCX resume file to upload.")

    _, ext = os.path.splitext(uploaded_file.name)
    if ext.lower() not in settings.ALLOWED_RESUME_EXTENSIONS:
        raise forms.ValidationError(
            "Unsupported file type. Please upload a PDF (.pdf) or Word (.docx) document."
        )

    if uploaded_file.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise forms.ValidationError(
            f"File size exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB limit. "
            "Please upload a smaller file."
        )

    return uploaded_file


class ResumeUploadForm(forms.ModelForm):
    """Form for uploading and titling a PDF or DOCX resume."""

    class Meta:
        model = Resume
        fields = ("title", "file")
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g., Backend Python Developer Resume",
                }
            ),
            "file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                }
            ),
        }
        help_texts = {
            "title": "Give this resume version a clear label so you can compare versions easily.",
            "file": "Accepted formats: PDF (.pdf) or Word (.docx). Max size: 5 MB.",
        }

    def clean_file(self):
        return validate_resume_file(self.cleaned_data.get("file"))


class AnalyzeResumeForm(forms.Form):
    """Compare either an existing resume or a newly uploaded file against a job description."""

    existing_resume = forms.ModelChoiceField(
        queryset=Resume.objects.none(),
        required=False,
        empty_label="-- Select a previously uploaded resume --",
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Choose Saved Resume",
    )
    new_resume_title = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Optional label (defaults to filename)"}
        ),
        label="Resume Label (for new upload)",
    )
    new_resume_file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        ),
        label="Or Upload a New Resume (PDF / DOCX)",
    )
    job_title = forms.CharField(
        max_length=180,
        required=True,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "e.g., Junior Django Developer"}
        ),
        label="Target Job Title",
    )
    company = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "e.g., Acme Software Labs (optional)"}
        ),
        label="Company Name",
    )
    job_description = forms.CharField(
        required=True,
        min_length=40,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 9,
                "placeholder": (
                    "Paste the full job description here including required skills, "
                    "responsibilities, tools, and qualifications..."
                ),
            }
        ),
        label="Job Description",
        error_messages={
            "min_length": "Please paste a more detailed job description (at least 40 characters) for accurate NLP matching."
        },
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and user.is_authenticated:
            self.fields["existing_resume"].queryset = Resume.objects.filter(user=user)

    def clean_new_resume_file(self):
        uploaded = self.cleaned_data.get("new_resume_file")
        if uploaded:
            return validate_resume_file(uploaded)
        return uploaded

    def clean(self):
        cleaned = super().clean()
        existing = cleaned.get("existing_resume")
        new_file = cleaned.get("new_resume_file")
        if not existing and not new_file:
            raise forms.ValidationError(
                "Please either select a previously uploaded resume or upload a new PDF/DOCX file."
            )
        return cleaned
