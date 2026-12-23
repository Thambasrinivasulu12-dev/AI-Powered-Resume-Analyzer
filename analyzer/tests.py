from io import BytesIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import JobDescription, Resume, ResumeAnalysis
from .services import (
    ResumeParsingError,
    analyze_job_description,
    analyze_resume_text,
    compare_resume_and_jd,
    extract_text_from_file,
)


SAMPLE_RESUME_TEXT = """
Alex Rivera
alex.rivera@example.com | +1 555-234-5678 | linkedin.com/in/alex-rivera | github.com/alexrivera

PROFESSIONAL SUMMARY
Full-Stack Python Developer with 3+ years of experience building scalable Django applications and REST APIs.

TECHNICAL SKILLS
Python, Django, Django REST Framework, MySQL, PostgreSQL, JavaScript, HTML5, CSS3, Bootstrap, Git, Linux, REST API, JWT, Unit Testing, Agile

WORK EXPERIENCE
Software Engineer - TechNova (Jan 2022 - Present)
- Built 12+ REST APIs using Django and MySQL handling 20,000+ daily requests.
- Optimized SQL queries reducing response latency by 42%.
- Automated unit testing workflows in Git and Agile sprints.

PROJECTS
Analytics Dashboard | Python, Django, Chart.js, MySQL
- Developed a reporting portal improving weekly review speed by 30%.

EDUCATION
B.Tech in Computer Science - State University (2018 - 2022)

CERTIFICATIONS
- AWS Cloud Practitioner Certified (2023)
"""

SAMPLE_JD_TEXT = """
We are hiring a Python Django Backend Developer with 2+ years of experience.
Required skills:
- Strong knowledge of Python, Django, Django REST Framework, SQL, and MySQL.
- Hands-on experience with Docker, Redis, Celery, Pytest, Git, and AWS.
- Experience designing REST APIs, JWT authentication, and CI/CD pipelines.
- Excellent teamwork and communication skills.
"""


def _build_pdf_bytes(text: str) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(40, 40, 550, 780), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def _build_docx_bytes(text: str) -> bytes:
    from docx import Document

    doc = Document()
    for line in text.strip().split("\n"):
        if line.strip():
            doc.add_paragraph(line.strip())
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


class ResumeParserTests(TestCase):
    def test_extract_text_from_pdf(self):
        pdf_bytes = _build_pdf_bytes(SAMPLE_RESUME_TEXT)
        uploaded = SimpleUploadedFile("resume.pdf", pdf_bytes, content_type="application/pdf")
        text, file_type = extract_text_from_file(uploaded)
        self.assertEqual(file_type, "pdf")
        self.assertIn("Django", text)
        self.assertIn("MySQL", text)

    def test_extract_text_from_docx(self):
        docx_bytes = _build_docx_bytes(SAMPLE_RESUME_TEXT)
        uploaded = SimpleUploadedFile(
            "resume.docx",
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        text, file_type = extract_text_from_file(uploaded)
        self.assertEqual(file_type, "docx")
        self.assertIn("Python", text)
        self.assertIn("TECH", text.upper())

    def test_reject_invalid_extension(self):
        bad_file = SimpleUploadedFile("resume.txt", b"hello world resume content", content_type="text/plain")
        with self.assertRaises(ResumeParsingError):
            extract_text_from_file(bad_file)

    def test_reject_spoofed_pdf(self):
        fake_pdf = SimpleUploadedFile("fake.pdf", b"not actually a pdf file", content_type="application/pdf")
        with self.assertRaises(ResumeParsingError):
            extract_text_from_file(fake_pdf)


class NLPEngineAndMatcherTests(TestCase):
    def test_resume_nlp_extraction(self):
        info = analyze_resume_text(SAMPLE_RESUME_TEXT)
        self.assertIn("Python", info["skills"])
        self.assertIn("Django", info["skills"])
        self.assertIn("MySQL", info["skills"])
        self.assertIn("REST API", info["skills"])
        self.assertTrue(info["education"])
        self.assertTrue(info["experience"])
        self.assertTrue(info["projects"])
        self.assertTrue(info["certifications"])
        self.assertEqual(info["contact_info"]["email"], "alex.rivera@example.com")
        self.assertIsNotNone(info["estimated_years_experience"])

    def test_matching_and_recommendations_are_real(self):
        resume_info = analyze_resume_text(SAMPLE_RESUME_TEXT)
        jd_info = analyze_job_description(SAMPLE_JD_TEXT)
        result = compare_resume_and_jd(SAMPLE_RESUME_TEXT, SAMPLE_JD_TEXT, resume_info, jd_info)

        self.assertGreater(result["overall_score"], 30.0)
        self.assertLess(result["overall_score"], 100.0)
        self.assertIn("Python", result["matched_skills"])
        self.assertIn("Django", result["matched_skills"])
        self.assertIn("MySQL", result["matched_skills"])
        self.assertIn("Docker", result["missing_skills"])
        self.assertIn("Redis", result["missing_skills"])
        self.assertIn("Celery", result["missing_skills"])
        self.assertTrue(result["recommendations"])

        # Higher-matching JD should score strictly higher than unrelated JD
        unrelated_jd = "Seeking a Senior Civil Engineer with AutoCAD, concrete structural analysis, and bridge site supervision."
        unrelated_result = compare_resume_and_jd(SAMPLE_RESUME_TEXT, unrelated_jd)
        self.assertGreater(result["overall_score"], unrelated_result["overall_score"])

    def test_sample_files_parse_cleanly(self):
        sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
        pdf_sample = sample_dir / "sample_resume_priya_sharma.pdf"
        docx_sample = sample_dir / "sample_resume_priya_sharma.docx"
        if pdf_sample.exists():
            with open(pdf_sample, "rb") as f:
                text, ftype = extract_text_from_file(SimpleUploadedFile(pdf_sample.name, f.read()))
                self.assertEqual(ftype, "pdf")
                self.assertIn("PRIYA SHARMA", text.upper())
        if docx_sample.exists():
            with open(docx_sample, "rb") as f:
                text, ftype = extract_text_from_file(SimpleUploadedFile(docx_sample.name, f.read()))
                self.assertEqual(ftype, "docx")
                self.assertIn("Django", text)


class EndToEndViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="tester",
            email="tester@example.com",
            password="StrongPassword123!",
            first_name="Test",
            last_name="User",
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="StrongPassword123!",
        )

    def test_public_landing_and_auth_guards(self):
        res = self.client.get(reverse("analyzer:home"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "AI-Powered Resume Analyzer")

        for url_name in ("analyzer:dashboard", "analyzer:upload_resume", "analyzer:analyze", "analyzer:history"):
            guarded = self.client.get(reverse(url_name))
            self.assertEqual(guarded.status_code, 302)
            self.assertIn("/accounts/login/", guarded["Location"])

    def test_full_upload_analyze_export_and_isolation_flow(self):
        self.client.login(username="tester", password="StrongPassword123!")

        # 1. Upload PDF resume
        pdf_bytes = _build_pdf_bytes(SAMPLE_RESUME_TEXT)
        upload_file = SimpleUploadedFile("alex_resume.pdf", pdf_bytes, content_type="application/pdf")
        res = self.client.post(
            reverse("analyzer:upload_resume"),
            {"title": "Alex Backend Resume", "file": upload_file},
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Resume.objects.filter(user=self.user).count(), 1)
        resume = Resume.objects.get(user=self.user)
        self.assertIn("Django", resume.extracted_skills)

        # 2. Run Analysis against JD
        res = self.client.post(
            reverse("analyzer:analyze"),
            {
                "existing_resume": resume.pk,
                "job_title": "Python Django Developer",
                "company": "Acme Corp",
                "job_description": SAMPLE_JD_TEXT,
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(ResumeAnalysis.objects.filter(user=self.user).count(), 1)
        analysis = ResumeAnalysis.objects.get(user=self.user)
        self.assertEqual(JobDescription.objects.filter(user=self.user).count(), 1)
        self.assertContains(res, "Matched Skills")
        self.assertContains(res, "Missing Skills")
        self.assertContains(res, "Docker")

        # 3. Export JSON report
        export_res = self.client.get(reverse("analyzer:export_analysis_json", args=[analysis.pk]))
        self.assertEqual(export_res.status_code, 200)
        self.assertEqual(export_res["Content-Type"], "application/json")

        # 4. Dashboard & History render cleanly
        self.assertEqual(self.client.get(reverse("analyzer:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("analyzer:history")).status_code, 200)

        # 5. Another user cannot view or delete this user's resume or report
        self.client.logout()
        self.client.login(username="other", password="StrongPassword123!")
        self.assertEqual(self.client.get(reverse("analyzer:resume_detail", args=[resume.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("analyzer:analysis_detail", args=[analysis.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("analyzer:export_analysis_json", args=[analysis.pk])).status_code, 404)

    def test_registration_login_logout_flow(self):
        res = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newjobseeker",
                "first_name": "Jordan",
                "last_name": "Lee",
                "email": "jordan@example.com",
                "password1": "ComplexPass#2026!",
                "password2": "ComplexPass#2026!",
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(User.objects.filter(username="newjobseeker").exists())

        logout_res = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertEqual(logout_res.status_code, 200)
        self.assertFalse(logout_res.wsgi_request.user.is_authenticated)
