# AI-Powered Resume Analyzer

A full-stack Django web application that parses PDF and DOCX resumes, extracts structured career information using NLP (NLTK + regex), compares resumes against target job descriptions with a transparent weighted scoring model and TF-IDF cosine similarity, and delivers actionable, data-driven improvement suggestions.

---

## Key Features

- **User Authentication & Data Isolation**: Registration, login, and logout powered by Django Authentication. Every resume, job description, and analysis report is strictly scoped to its owner.
- **PDF & DOCX Resume Parsing**: Clean text extraction using **PyMuPDF (`fitz`)** for PDFs and **python-docx** for Word documents (including headers, paragraphs, and tables). Validates file extensions, magic bytes, file size (max 5 MB), and detects unreadable/scanned PDFs.
- **NLP Information Extraction**: Automatically extracts:
  - Technical & soft skills across 9 normalized categories (with alias matching for terms like `ReactJS → React`, `k8s → Kubernetes`, `Postgres → PostgreSQL`, `DRF → Django REST Framework`)
  - Educational qualifications & graduation years
  - Work experience & estimated years of experience
  - Projects & certifications
  - Contact information (email, phone, LinkedIn, GitHub)
- **Transparent Job Matching**: Computes real, deterministic scores from actual text—never hardcoded or randomized:
  - **Skill Match (45%)**: `(Matched JD Skills / Total JD Skills) × 100`
  - **Keyword Coverage (25%)**: Frequency-weighted overlap of top JD keywords and bigrams
  - **TF-IDF Cosine Similarity (20%)**: Lexical similarity computed via `scikit-learn` (with pure-Python TF-IDF fallback)
  - **Structure & Impact (10%)**: Contact info, core sections, measurable metrics, strong action verbs, and document length
  *(If a job description contains no recognized taxonomy skills, the 45% skill weight is redistributed proportionally across the remaining components.)*
- **Actionable Recommendations**: Generates prioritized (`High` / `Medium` / `Low`) suggestions grounded strictly in the missing skills, absent domain keywords, experience gaps, and structural checks of the uploaded resume.
- **Interactive Analytics Dashboard**: KPI summary cards, score trend line chart, recurring skill gaps, category coverage charts, Chart.js match gauge, print-to-PDF support, and JSON report export.
- **MySQL Persistence**: Stores users, uploaded resumes, extracted text, JSON NLP outputs, job descriptions, scores, and report history in MySQL 8+.

---

## Project Structure

```text
ai_resume_analyzer/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── sql/
│   └── init_mysql.sql              # Ready-to-run MySQL database creation script
├── sample_data/
│   ├── generate_samples.py         # Generates sample PDF & DOCX resumes
│   ├── sample_resume_priya_sharma.pdf
│   ├── sample_resume_priya_sharma.docx
│   ├── job_description_backend.txt
│   └── job_description_datascience.txt
├── resume_analyzer/                # Django project configuration
│   ├── __init__.py                 # PyMySQL MySQLdb driver setup
│   ├── settings.py                 # MySQL default config, media/static, auth
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── accounts/                       # Authentication app
│   ├── forms.py
│   ├── views.py
│   └── urls.py
├── analyzer/                       # Core resume analysis app
│   ├── admin.py
│   ├── forms.py
│   ├── models.py                   # Resume, JobDescription, ResumeAnalysis
│   ├── views.py
│   ├── urls.py
│   ├── tests.py                    # Unit & end-to-end tests
│   └── services/                   # Reusable parsing, NLP & matching modules
│       ├── parser.py               # PyMuPDF & python-docx extraction
│       ├── skills_taxonomy.py      # 9-category skill dictionary & aliases
│       ├── nlp_engine.py           # NLTK + regex extraction pipeline
│       └── matcher.py              # Scoring formula, TF-IDF & recommendations
├── static/
│   ├── css/style.css
│   └── js/main.js
├── templates/
│   ├── base.html
│   ├── accounts/
│   │   ├── login.html
│   │   └── register.html
│   └── analyzer/
│       ├── home.html
│       ├── dashboard.html
│       ├── upload_resume.html
│       ├── resume_detail.html
│       ├── analyze.html
│       ├── analysis_detail.html
│       └── history.html
└── media/resumes/
```

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.11+, Django (MVT Architecture) |
| Frontend | HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, Chart.js |
| Database | MySQL 8+ (via `PyMySQL`) |
| Resume Parsing | PyMuPDF (`fitz`), `python-docx` |
| NLP & ML | NLTK, Regular Expressions, `scikit-learn` (TF-IDF Cosine Similarity) |
| Version Control | Git & GitHub |

---

## Installation & Local Setup

### 1. Clone the Repository & Create a Virtual Environment

```bash
git clone <your-repo-url>
cd ai_resume_analyzer

python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (CMD):
.venv\Scripts\activate.bat
# macOS / Linux:
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Download Required NLTK Data

```bash
python -c "import nltk; [nltk.download(p) for p in ('punkt', 'punkt_tab', 'stopwords', 'wordnet', 'omw-1.4')]"
```

### 4. Configure MySQL Database

Ensure MySQL Server 8.0+ is running, then create the database using the provided script:

```bash
mysql -u root -p < sql/init_mysql.sql
```

Or run directly in MySQL Workbench / MySQL Shell:

```sql
CREATE DATABASE IF NOT EXISTS resume_analyzer_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
```

### 5. Configure Environment Variables

Copy `.env.example` to `.env` and update your MySQL credentials and `SECRET_KEY`:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env
# macOS / Linux
cp .env.example .env
```

Example `.env`:

```env
SECRET_KEY=replace-with-a-long-random-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_ENGINE=mysql
DB_NAME=resume_analyzer_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306

MAX_UPLOAD_SIZE_MB=5
```

> **Note for quick local evaluation without MySQL:** Setting `DB_ENGINE=sqlite` in `.env` allows running migrations and automated tests against a local SQLite file (`db.sqlite3`). Keep `DB_ENGINE=mysql` for MySQL deployments.

### 6. Run Database Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 7. Create an Admin Superuser (Optional)

```bash
python manage.py createsuperuser
```

### 8. Start the Development Server

```bash
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in your browser.

---

## Testing with Sample Data

Pre-generated sample files are included in `sample_data/`:

- `sample_resume_priya_sharma.pdf` — Sample PDF resume
- `sample_resume_priya_sharma.docx` — Sample DOCX resume
- `job_description_backend.txt` — Python/Django Backend Developer job description
- `job_description_datascience.txt` — Junior Data Scientist / NLP Engineer job description

You can also click **Load Sample Backend JD** or **Load Sample Data Science JD** directly on the **Analyze Resume** page.

To regenerate the sample PDF and DOCX resumes:

```bash
python sample_data/generate_samples.py
```

---

## Running Automated Tests

```bash
# Using SQLite for isolated CI/test runs:
# PowerShell:
$env:DB_ENGINE="sqlite"; python manage.py test
# macOS / Linux:
DB_ENGINE=sqlite python manage.py test
```

The test suite verifies:
- PDF and DOCX parsing, magic-byte validation, and unsupported file rejection
- NLP extraction (skills, education, experience, projects, certifications, contact details)
- Transparent scoring accuracy and comparison against unrelated job descriptions
- Sample file integrity
- Registration, login, logout, upload, analysis, JSON export, and cross-user access isolation

---

## Useful Django Admin URL

- Admin Panel: `http://127.0.0.1:8000/admin/`

---

## License

This project is open-source and available under the MIT License.
