import os
import uuid

from django.conf import settings
from django.db import models


def resume_upload_path(instance, filename):
    """Store uploaded resumes under a collision-free path scoped per user."""
    _, ext = os.path.splitext(filename)
    safe_ext = ext.lower() if ext.lower() in (".pdf", ".docx") else ".bin"
    return f"resumes/user_{instance.user_id}/{uuid.uuid4().hex}{safe_ext}"


class Resume(models.Model):
    """Uploaded resume file and NLP-extracted structured contents."""

    FILE_TYPE_CHOICES = [
        ("pdf", "PDF Document"),
        ("docx", "Word Document (DOCX)"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resumes",
    )
    title = models.CharField(max_length=150)
    original_filename = models.CharField(max_length=255)
    file = models.FileField(upload_to=resume_upload_path)
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)
    file_size_bytes = models.PositiveIntegerField(default=0)
    extracted_text = models.TextField(blank=True)
    word_count = models.PositiveIntegerField(default=0)

    # Structured NLP extraction fields stored as JSON in MySQL 8+
    extracted_skills = models.JSONField(default=list, blank=True)
    categorized_skills = models.JSONField(default=dict, blank=True)
    extracted_education = models.JSONField(default=list, blank=True)
    extracted_experience = models.JSONField(default=list, blank=True)
    extracted_projects = models.JSONField(default=list, blank=True)
    extracted_certifications = models.JSONField(default=list, blank=True)
    contact_info = models.JSONField(default=dict, blank=True)
    estimated_years_experience = models.FloatField(null=True, blank=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Resume"
        verbose_name_plural = "Resumes"

    def __str__(self):
        return f"{self.title} ({self.user.username})"

    @property
    def file_size_kb(self):
        return round(self.file_size_bytes / 1024, 1)


class JobDescription(models.Model):
    """Target job description submitted by the user for comparison."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_descriptions",
    )
    title = models.CharField(max_length=180)
    company = models.CharField(max_length=150, blank=True)
    raw_text = models.TextField()
    extracted_skills = models.JSONField(default=list, blank=True)
    categorized_skills = models.JSONField(default=dict, blank=True)
    extracted_keywords = models.JSONField(default=list, blank=True)
    required_years_experience = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Job Description"
        verbose_name_plural = "Job Descriptions"

    def __str__(self):
        label = f"{self.title} at {self.company}" if self.company else self.title
        return label


class ResumeAnalysis(models.Model):
    """Complete analysis report comparing a Resume against a JobDescription."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resume_analyses",
    )
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="analyses",
    )
    job_description = models.ForeignKey(
        JobDescription,
        on_delete=models.CASCADE,
        related_name="analyses",
    )

    # Transparent scoring components (0-100 scale)
    overall_score = models.FloatField(default=0.0)
    skill_match_score = models.FloatField(default=0.0)
    keyword_match_score = models.FloatField(default=0.0)
    similarity_score = models.FloatField(default=0.0)
    section_score = models.FloatField(default=0.0)

    # Skill and keyword comparison outputs
    matched_skills = models.JSONField(default=list, blank=True)
    missing_skills = models.JSONField(default=list, blank=True)
    extra_skills = models.JSONField(default=list, blank=True)
    matched_keywords = models.JSONField(default=list, blank=True)
    missing_keywords = models.JSONField(default=list, blank=True)
    resume_keywords = models.JSONField(default=list, blank=True)
    jd_keywords = models.JSONField(default=list, blank=True)

    # Category breakdown, scoring metadata, and grounded recommendations
    score_breakdown = models.JSONField(default=dict, blank=True)
    category_comparison = models.JSONField(default=list, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    section_feedback = models.JSONField(default=list, blank=True)

    analyzed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-analyzed_at"]
        verbose_name = "Resume Analysis"
        verbose_name_plural = "Resume Analyses"

    def __str__(self):
        return f"{self.resume.title} vs {self.job_description.title} ({self.overall_score:.1f}%)"

    @property
    def match_label(self):
        if self.overall_score >= 80:
            return "Strong Match"
        if self.overall_score >= 60:
            return "Good Match"
        if self.overall_score >= 40:
            return "Partial Match"
        return "Needs Improvement"

    @property
    def badge_class(self):
        if self.overall_score >= 80:
            return "success"
        if self.overall_score >= 60:
            return "primary"
        if self.overall_score >= 40:
            return "warning"
        return "danger"
