"""Generate realistic sample PDF and DOCX resumes for testing the AI-Powered Resume Analyzer."""

from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent

RESUME_LINES = [
    ("PRIYA SHARMA", 16, True),
    ("priya.sharma@example.com | +91 98765 43210 | linkedin.com/in/priya-sharma-dev | github.com/priyasharma-dev", 9.5, False),
    ("", 6, False),
    ("PROFESSIONAL SUMMARY", 11, True),
    (
        "Detail-oriented Python & Django Developer with 2+ years of experience building REST APIs, "
        "database-backed web applications, and NLP data pipelines. Passionate about clean architecture, "
        "query optimization, and delivering measurable engineering outcomes.",
        10,
        False,
    ),
    ("", 6, False),
    ("TECHNICAL SKILLS", 11, True),
    ("Languages: Python, SQL, JavaScript, HTML5, CSS3, Bash", 10, False),
    ("Frameworks: Django, Django REST Framework, Flask, Bootstrap 5", 10, False),
    ("Databases: MySQL, PostgreSQL, SQLite, Database Design", 10, False),
    ("Data & NLP: NLTK, scikit-learn, Pandas, NumPy, TF-IDF, PyMuPDF, Machine Learning", 10, False),
    ("Tools & Practices: Git, GitHub, Postman, Linux, REST API, JWT, Unit Testing, Agile, Scrum", 10, False),
    ("Soft Skills: Problem Solving, Communication, Teamwork, Analytical Thinking", 10, False),
    ("", 6, False),
    ("WORK EXPERIENCE", 11, True),
    ("Software Developer - NovaTech Solutions (Jan 2024 - Present)", 10, True),
    ("- Developed 15+ REST API endpoints using Django REST Framework and MySQL, serving 12,000+ monthly requests.", 9.5, False),
    ("- Optimized complex SQL joins and added indexes, reducing average API response time by 38%.", 9.5, False),
    ("- Implemented JWT authentication and role-based access control across 4 internal modules.", 9.5, False),
    ("- Automated regression checks with unit testing and GitHub pull request workflows.", 9.5, False),
    ("", 4, False),
    ("Junior Python Intern - DataBridge Labs (Jun 2023 - Dec 2023)", 10, True),
    ("- Built ETL scripts in Python and Pandas to clean 50,000+ customer records before loading into PostgreSQL.", 9.5, False),
    ("- Collaborated with senior engineers in Agile/Scrum sprints to resolve 25+ backend defects.", 9.5, False),
    ("", 6, False),
    ("PROJECTS", 11, True),
    ("Smart Document Classifier | Python, NLTK, scikit-learn, Flask", 10, True),
    ("- Engineered a TF-IDF text classification pipeline achieving 89% accuracy on 2,000 support tickets.", 9.5, False),
    ("Inventory & Order Portal | Django, MySQL, Bootstrap, JavaScript", 10, True),
    ("- Designed normalized MySQL schemas, CSV export reports, and responsive dashboards for 300+ products.", 9.5, False),
    ("", 6, False),
    ("EDUCATION", 11, True),
    ("B.Tech in Computer Science and Engineering - National Institute of Technology (2019 - 2023) | CGPA: 8.6/10", 10, False),
    ("", 6, False),
    ("CERTIFICATIONS", 11, True),
    ("- Meta Back-End Developer Professional Certificate (Coursera, 2024)", 9.5, False),
    ("- AWS Cloud Practitioner Essentials (2024)", 9.5, False),
]


def create_sample_pdf(output_path: Path) -> None:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4
    margin_x = 45
    y = 48
    max_width = 595 - 2 * margin_x

    for text, size, is_bold in RESUME_LINES:
        if not text:
            y += size
            continue
        fontname = "hebo" if is_bold else "helv"
        # Simple word wrap using PyMuPDF insert_textbox
        est_chars_per_line = int(max_width / (size * 0.50))
        num_lines = max(1, (len(text) + est_chars_per_line - 1) // est_chars_per_line)
        box_height = num_lines * (size * 1.45) + 4
        rect = pymupdf.Rect(margin_x, y, margin_x + max_width, y + box_height)
        page.insert_textbox(rect, text, fontsize=size, fontname=fontname, color=(0.09, 0.11, 0.16))
        y += box_height

    doc.save(str(output_path))
    doc.close()


def create_sample_docx(output_path: Path) -> None:
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    for text, size, is_bold in RESUME_LINES:
        if not text:
            continue
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2 if size <= 10 else 4)
        p.paragraph_format.space_before = Pt(6 if text.isupper() and len(text) > 5 else 0)
        run = p.add_run(text)
        run.bold = is_bold
        run.font.size = Pt(size)

    doc.save(str(output_path))


if __name__ == "__main__":
    pdf_path = SAMPLE_DIR / "sample_resume_priya_sharma.pdf"
    docx_path = SAMPLE_DIR / "sample_resume_priya_sharma.docx"
    create_sample_pdf(pdf_path)
    create_sample_docx(docx_path)
    print(f"Created: {pdf_path}")
    print(f"Created: {docx_path}")
