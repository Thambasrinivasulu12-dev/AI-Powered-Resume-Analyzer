import json
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Max, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AnalyzeResumeForm, ResumeUploadForm
from .models import JobDescription, Resume, ResumeAnalysis
from .services import (
    ResumeParsingError,
    analyze_job_description,
    analyze_resume_text,
    compare_resume_and_jd,
    extract_text_from_file,
)


def _create_resume_from_upload(user, title: str, uploaded_file) -> Resume:
    """Parse an uploaded PDF/DOCX file, extract NLP features, and save a Resume record."""
    cleaned_text, file_type = extract_text_from_file(uploaded_file)
    info = analyze_resume_text(cleaned_text)

    if not title:
        title = os.path.splitext(uploaded_file.name)[0].replace("_", " ").replace("-", " ").strip()[:150]
        if not title:
            title = "Uploaded Resume"

    # Reset pointer so Django writes the full file to MEDIA_ROOT
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    resume = Resume.objects.create(
        user=user,
        title=title,
        original_filename=os.path.basename(uploaded_file.name),
        file=uploaded_file,
        file_type=file_type,
        file_size_bytes=uploaded_file.size,
        extracted_text=cleaned_text,
        word_count=info["word_count"],
        extracted_skills=info["skills"],
        categorized_skills=info["categorized_skills"],
        extracted_education=info["education"],
        extracted_experience=info["experience"],
        extracted_projects=info["projects"],
        extracted_certifications=info["certifications"],
        contact_info=info["contact_info"],
        estimated_years_experience=info["estimated_years_experience"],
    )
    return resume


def home_view(request):
    """Public landing page introducing the AI-Powered Resume Analyzer."""
    context = {}
    if request.user.is_authenticated:
        context["user_analysis_count"] = ResumeAnalysis.objects.filter(user=request.user).count()
    return render(request, "analyzer/home.html", context)


@login_required
def dashboard_view(request):
    """User dashboard displaying key metrics, trend chart, recent reports, and resumes."""
    resumes = Resume.objects.filter(user=request.user)
    analyses = ResumeAnalysis.objects.filter(user=request.user).select_related(
        "resume", "job_description"
    )

    stats = analyses.aggregate(
        avg_score=Avg("overall_score"),
        best_score=Max("overall_score"),
    )

    # Trend chart data (last 8 analyses chronologically)
    recent_for_chart = list(analyses[:8])[::-1]
    chart_labels = [
        f"{a.job_description.title[:18]}{'…' if len(a.job_description.title) > 18 else ''}"
        for a in recent_for_chart
    ]
    chart_scores = [round(a.overall_score, 1) for a in recent_for_chart]

    # Compute most common missing skills across user's analyses
    missing_counter = {}
    for analysis in analyses[:20]:
        for skill in analysis.missing_skills:
            missing_counter[skill] = missing_counter.get(skill, 0) + 1
    top_missing_skills = sorted(missing_counter.items(), key=lambda x: (-x[1], x[0]))[:8]

    context = {
        "total_resumes": resumes.count(),
        "total_analyses": analyses.count(),
        "avg_score": round(stats["avg_score"], 1) if stats["avg_score"] is not None else 0.0,
        "best_score": round(stats["best_score"], 1) if stats["best_score"] is not None else 0.0,
        "recent_analyses": analyses[:6],
        "recent_resumes": resumes[:5],
        "top_missing_skills": top_missing_skills,
        "chart_labels_json": json.dumps(chart_labels),
        "chart_scores_json": json.dumps(chart_scores),
    }
    return render(request, "analyzer/dashboard.html", context)


@login_required
def upload_resume_view(request):
    """Upload a PDF or DOCX resume and immediately extract structured NLP insights."""
    if request.method == "POST":
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data["file"]
            title = form.cleaned_data["title"].strip()
            try:
                resume = _create_resume_from_upload(request.user, title, uploaded_file)
            except ResumeParsingError as exc:
                form.add_error("file", str(exc))
                messages.error(request, str(exc))
            except Exception as exc:
                messages.error(request, f"An unexpected error occurred while processing the file: {exc}")
            else:
                messages.success(
                    request,
                    f"Resume '{resume.title}' uploaded and parsed successfully "
                    f"({len(resume.extracted_skills)} skills detected).",
                )
                return redirect("analyzer:resume_detail", pk=resume.pk)
        else:
            messages.error(request, "Please check the errors below before uploading.")
    else:
        form = ResumeUploadForm()

    recent_resumes = Resume.objects.filter(user=request.user)[:6]
    return render(
        request,
        "analyzer/upload_resume.html",
        {"form": form, "recent_resumes": recent_resumes},
    )


@login_required
def resume_detail_view(request, pk):
    """Inspect a user's parsed resume text and extracted NLP sections."""
    resume = get_object_or_404(Resume, pk=pk, user=request.user)
    analyses = resume.analyses.select_related("job_description").all()
    return render(
        request,
        "analyzer/resume_detail.html",
        {"resume": resume, "analyses": analyses},
    )


@login_required
def delete_resume_view(request, pk):
    """Delete a resume belonging to the authenticated user (POST only)."""
    resume = get_object_or_404(Resume, pk=pk, user=request.user)
    if request.method == "POST":
        title = resume.title
        storage = resume.file.storage if resume.file else None
        file_name = resume.file.name if resume.file else None
        resume.delete()
        if storage and file_name and storage.exists(file_name):
            storage.delete(file_name)
        messages.success(request, f"Resume '{title}' and its associated reports were deleted.")
        return redirect("analyzer:history")
    return redirect("analyzer:resume_detail", pk=resume.pk)


@login_required
def analyze_view(request):
    """Compare a resume against a pasted job description and store the analysis report."""
    initial = {}
    resume_id = request.GET.get("resume")
    if resume_id and resume_id.isdigit():
        selected = Resume.objects.filter(pk=int(resume_id), user=request.user).first()
        if selected:
            initial["existing_resume"] = selected

    if request.method == "POST":
        form = AnalyzeResumeForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            new_file = form.cleaned_data.get("new_resume_file")
            resume = form.cleaned_data.get("existing_resume")

            if new_file:
                try:
                    resume = _create_resume_from_upload(
                        request.user,
                        form.cleaned_data.get("new_resume_title", "").strip(),
                        new_file,
                    )
                except ResumeParsingError as exc:
                    form.add_error("new_resume_file", str(exc))
                    messages.error(request, str(exc))
                    return render(request, "analyzer/analyze.html", {"form": form})
                except Exception as exc:
                    messages.error(request, f"Could not process the uploaded resume: {exc}")
                    return render(request, "analyzer/analyze.html", {"form": form})

            jd_text = form.cleaned_data["job_description"].strip()
            jd_info = analyze_job_description(jd_text)
            jd = JobDescription.objects.create(
                user=request.user,
                title=form.cleaned_data["job_title"].strip(),
                company=form.cleaned_data.get("company", "").strip(),
                raw_text=jd_text,
                extracted_skills=jd_info["skills"],
                categorized_skills=jd_info["categorized_skills"],
                extracted_keywords=jd_info["keywords"],
                required_years_experience=jd_info["required_years_experience"],
            )

            # Reuse full NLP structure from current resume text so scoring stays consistent
            resume_info = analyze_resume_text(resume.extracted_text)
            result = compare_resume_and_jd(
                resume_text=resume.extracted_text,
                jd_text=jd_text,
                resume_info=resume_info,
                jd_info=jd_info,
            )

            analysis = ResumeAnalysis.objects.create(
                user=request.user,
                resume=resume,
                job_description=jd,
                overall_score=result["overall_score"],
                skill_match_score=result["skill_match_score"],
                keyword_match_score=result["keyword_match_score"],
                similarity_score=result["similarity_score"],
                section_score=result["section_score"],
                matched_skills=result["matched_skills"],
                missing_skills=result["missing_skills"],
                extra_skills=result["extra_skills"],
                matched_keywords=result["matched_keywords"],
                missing_keywords=result["missing_keywords"],
                resume_keywords=result["resume_keywords"],
                jd_keywords=result["jd_keywords"],
                score_breakdown=result["score_breakdown"],
                category_comparison=result["category_comparison"],
                recommendations=result["recommendations"],
                section_feedback=result["section_feedback"],
            )

            messages.success(
                request,
                f"Analysis complete! Overall match score: {analysis.overall_score:.1f}%.",
            )
            return redirect("analyzer:analysis_detail", pk=analysis.pk)
        messages.error(request, "Please correct the highlighted fields and try again.")
    else:
        form = AnalyzeResumeForm(user=request.user, initial=initial)

    has_resumes = Resume.objects.filter(user=request.user).exists()
    return render(request, "analyzer/analyze.html", {"form": form, "has_resumes": has_resumes})


@login_required
def analysis_detail_view(request, pk):
    """Display the complete interactive resume analysis report with charts and suggestions."""
    analysis = get_object_or_404(
        ResumeAnalysis.objects.select_related("resume", "job_description"),
        pk=pk,
        user=request.user,
    )

    category_labels = [c["category"] for c in analysis.category_comparison]
    category_matched_pct = [c["percentage"] for c in analysis.category_comparison]

    context = {
        "analysis": analysis,
        "resume": analysis.resume,
        "jd": analysis.job_description,
        "weights": analysis.score_breakdown.get("weights_percent", {}),
        "contributions": analysis.score_breakdown.get("weighted_contributions", {}),
        "totals": analysis.score_breakdown.get("totals", {}),
        "component_scores_json": json.dumps([
            round(analysis.skill_match_score, 1),
            round(analysis.keyword_match_score, 1),
            round(analysis.similarity_score, 1),
            round(analysis.section_score, 1),
        ]),
        "category_labels_json": json.dumps(category_labels),
        "category_pct_json": json.dumps(category_matched_pct),
    }
    return render(request, "analyzer/analysis_detail.html", context)


@login_required
def download_analysis_json_view(request, pk):
    """Export an analysis report as a downloadable JSON file."""
    analysis = get_object_or_404(
        ResumeAnalysis.objects.select_related("resume", "job_description"),
        pk=pk,
        user=request.user,
    )
    payload = {
        "resume": {
            "title": analysis.resume.title,
            "filename": analysis.resume.original_filename,
            "word_count": analysis.resume.word_count,
            "skills": analysis.resume.extracted_skills,
            "education": analysis.resume.extracted_education,
            "certifications": analysis.resume.extracted_certifications,
        },
        "job_description": {
            "title": analysis.job_description.title,
            "company": analysis.job_description.company,
            "required_skills": analysis.job_description.extracted_skills,
            "required_years_experience": analysis.job_description.required_years_experience,
        },
        "scores": {
            "overall_score": analysis.overall_score,
            "skill_match_score": analysis.skill_match_score,
            "keyword_match_score": analysis.keyword_match_score,
            "similarity_score": analysis.similarity_score,
            "section_score": analysis.section_score,
            "breakdown": analysis.score_breakdown,
        },
        "matched_skills": analysis.matched_skills,
        "missing_skills": analysis.missing_skills,
        "matched_keywords": analysis.matched_keywords,
        "missing_keywords": analysis.missing_keywords,
        "recommendations": analysis.recommendations,
        "analyzed_at": analysis.analyzed_at.isoformat(),
    }
    response = JsonResponse(payload, json_dumps_params={"indent": 2})
    response["Content-Disposition"] = f'attachment; filename="resume_analysis_{analysis.pk}.json"'
    return response


@login_required
def delete_analysis_view(request, pk):
    """Delete an analysis report owned by the authenticated user (POST only)."""
    analysis = get_object_or_404(ResumeAnalysis, pk=pk, user=request.user)
    if request.method == "POST":
        analysis.delete()
        messages.success(request, "Analysis report deleted.")
        return redirect("analyzer:history")
    return redirect("analyzer:analysis_detail", pk=analysis.pk)


@login_required
def history_view(request):
    """Searchable history of all past resume analyses and uploaded resumes."""
    query = request.GET.get("q", "").strip()
    analyses = ResumeAnalysis.objects.filter(user=request.user).select_related(
        "resume", "job_description"
    )
    resumes = Resume.objects.filter(user=request.user)

    if query:
        analyses = analyses.filter(
            Q(resume__title__icontains=query)
            | Q(job_description__title__icontains=query)
            | Q(job_description__company__icontains=query)
        )
        resumes = resumes.filter(
            Q(title__icontains=query) | Q(original_filename__icontains=query)
        )

    return render(
        request,
        "analyzer/history.html",
        {"analyses": analyses, "resumes": resumes, "query": query},
    )
