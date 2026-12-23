from django.contrib import admin

from .models import JobDescription, Resume, ResumeAnalysis


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "file_type", "word_count", "uploaded_at")
    list_filter = ("file_type", "uploaded_at")
    search_fields = ("title", "original_filename", "user__username")
    readonly_fields = ("uploaded_at",)


@admin.register(JobDescription)
class JobDescriptionAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "user", "required_years_experience", "created_at")
    list_filter = ("created_at",)
    search_fields = ("title", "company", "user__username")
    readonly_fields = ("created_at",)


@admin.register(ResumeAnalysis)
class ResumeAnalysisAdmin(admin.ModelAdmin):
    list_display = (
        "resume",
        "job_description",
        "user",
        "overall_score",
        "skill_match_score",
        "keyword_match_score",
        "analyzed_at",
    )
    list_filter = ("analyzed_at",)
    search_fields = ("resume__title", "job_description__title", "user__username")
    readonly_fields = ("analyzed_at",)
