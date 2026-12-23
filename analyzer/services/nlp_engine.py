"""NLP processing pipeline using NLTK and regular expressions."""

from collections import Counter
import re

from .skills_taxonomy import SKILLS_TAXONOMY, SKILL_TO_CATEGORY

# Safe NLTK integration: uses downloaded corpora when available, with a compact fallback.
_FALLBACK_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any",
    "are", "as", "at", "be", "because", "been", "before", "being", "below", "between",
    "both", "but", "by", "can", "could", "did", "do", "does", "doing", "down", "during",
    "each", "few", "for", "from", "further", "had", "has", "have", "having", "he", "her",
    "here", "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into",
    "is", "it", "its", "itself", "just", "me", "more", "most", "my", "myself", "no", "nor",
    "not", "now", "of", "off", "on", "once", "only", "or", "other", "our", "ours", "ourselves",
    "out", "over", "own", "s", "same", "she", "should", "so", "some", "such", "t", "than",
    "that", "the", "their", "theirs", "them", "themselves", "then", "there", "these", "they",
    "this", "those", "through", "to", "too", "under", "until", "up", "very", "was", "we",
    "were", "what", "when", "where", "which", "while", "who", "whom", "why", "will", "with",
    "would", "you", "your", "yours", "yourself", "yourselves",
}

# Domain boilerplate words excluded from keyword ranking
_NOISE_WORDS = {
    "ability", "across", "along", "also", "apply", "applicant", "around", "background",
    "based", "benefit", "benefits", "bonus", "candidate", "candidates", "career", "company",
    "competitive", "compensation", "day", "days", "degree", "description", "detail", "details",
    "diverse", "diversity", "duty", "duties", "employer", "employment", "environment", "equal",
    "etc", "excellent", "experience", "experienced", "familiarity", "fast", "field", "following",
    "full", "good", "great", "growing", "help", "high", "highly", "hire", "hiring", "ideal",
    "include", "including", "individual", "industry", "job", "join", "knowledge", "level",
    "like", "location", "looking", "make", "minimum", "month", "months", "must", "need", "needs",
    "new", "nice", "offer", "office", "opportunity", "opportunities", "paced", "part", "passion",
    "passionate", "pay", "per", "please", "plus", "position", "preferred", "previous", "proficiency",
    "proficient", "proven", "qualification", "qualifications", "range", "related", "remote",
    "require", "required", "requirement", "requirements", "responsibilities", "responsibility",
    "resume", "role", "roles", "salary", "seeking", "send", "skill", "skills", "solid", "status",
    "strong", "submit", "successful", "support", "task", "tasks", "team", "teams", "tech",
    "technical", "technology", "technologies", "time", "title", "understand", "understanding",
    "use", "used", "using", "well", "work", "working", "year", "years",
}

_STOPWORDS_CACHE = None
_LEMMATIZER = None
_NLTK_READY = None


def _ensure_nltk():
    """Lazily initialize NLTK stopwords and lemmatizer if corpora are available."""
    global _STOPWORDS_CACHE, _LEMMATIZER, _NLTK_READY
    if _NLTK_READY is not None:
        return _NLTK_READY

    try:
        from nltk.corpus import stopwords
        from nltk.stem import WordNetLemmatizer

        sw = set(stopwords.words("english"))
        lemmatizer = WordNetLemmatizer()
        # Probe lemmatizer to verify wordnet corpus is present
        lemmatizer.lemmatize("applications")
        _STOPWORDS_CACHE = sw | _NOISE_WORDS
        _LEMMATIZER = lemmatizer
        _NLTK_READY = True
    except Exception:
        _STOPWORDS_CACHE = _FALLBACK_STOPWORDS | _NOISE_WORDS
        _LEMMATIZER = None
        _NLTK_READY = False
    return _NLTK_READY


def _get_stopwords() -> set[str]:
    _ensure_nltk()
    return _STOPWORDS_CACHE


def tokenize_text(text: str) -> list[str]:
    """Tokenize text into normalized lowercase words using NLTK when available."""
    if not text:
        return []
    use_nltk = _ensure_nltk()
    if use_nltk:
        try:
            from nltk.tokenize import word_tokenize

            raw_tokens = word_tokenize(text.lower())
        except Exception:
            raw_tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9\+\#\.\-/]*", text.lower())
    else:
        raw_tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9\+\#\.\-/]*", text.lower())

    tokens = []
    for tok in raw_tokens:
        tok = tok.strip(".,;:!?()[]{}\"'`")
        if len(tok) < 2 or tok.isdigit():
            continue
        if not re.search(r"[a-z]", tok):
            continue
        if _LEMMATIZER is not None:
            try:
                tok = _LEMMATIZER.lemmatize(tok)
            except Exception:
                pass
        tokens.append(tok)
    return tokens


def _build_alias_pattern(alias: str) -> re.Pattern:
    """Compile a boundary-safe regex pattern supporting symbols like C++, C#, .NET, Node.js."""
    escaped = re.escape(alias)
    # Match optional flexible whitespace/hyphen inside multi-word aliases
    escaped = escaped.replace(r"\ ", r"[\s\-]+")
    # Ensure left and right boundaries don't match inside larger alphanumeric words
    left = r"(?<![A-Za-z0-9_])"
    right = r"(?![A-Za-z0-9_])"
    # Extra guard for single/short ambiguous symbols like 'c#' or '.net'
    return re.compile(f"{left}{escaped}{right}", re.IGNORECASE)


# Precompile taxonomy regexes once at module import time for fast analysis
_COMPILED_PATTERNS: list[tuple[str, str, list[re.Pattern]]] = []
for _category, _skills in SKILLS_TAXONOMY.items():
    for _canonical, _aliases in _skills.items():
        _compiled = [_build_alias_pattern(alias) for alias in _aliases]
        _COMPILED_PATTERNS.append((_category, _canonical, _compiled))


def extract_skills(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """
    Extract canonical skills and their categories from text.

    Returns:
        (sorted_unique_skills, categorized_skills_dict)
    """
    if not text:
        return [], {}

    found_by_category: dict[str, list[str]] = {}
    found_all: list[str] = []

    for category, canonical, patterns in _COMPILED_PATTERNS:
        matched = False
        for pattern in patterns:
            if pattern.search(text):
                matched = True
                break
        if matched:
            found_all.append(canonical)
            found_by_category.setdefault(category, []).append(canonical)

    # Sort deterministically
    found_all = sorted(set(found_all), key=lambda s: s.lower())
    for cat in found_by_category:
        found_by_category[cat] = sorted(set(found_by_category[cat]), key=lambda s: s.lower())

    return found_all, found_by_category


def extract_keywords(text: str, top_n: int = 25) -> list[dict]:
    """
    Extract important domain keywords and technical bigrams ranked by frequency.

    Returns list of dicts: [{"term": ..., "count": ..., "is_skill": bool}, ...]
    """
    if not text:
        return []

    stop_words = _get_stopwords()
    tokens = tokenize_text(text)
    filtered = [t for t in tokens if t not in stop_words and len(t) >= 2]

    counts = Counter(filtered)

    # Also mine informative bigrams (e.g. "machine learning", "rest api", "unit testing")
    raw_words = re.findall(r"[A-Za-z][A-Za-z0-9\+\#\.\-]{1,}", text.lower())
    for i in range(len(raw_words) - 1):
        w1, w2 = raw_words[i], raw_words[i + 1]
        if w1 not in stop_words and w2 not in stop_words and len(w1) > 2 and len(w2) > 2:
            bigram = f"{w1} {w2}"
            counts[bigram] += 1

    skill_lookup = {s.lower() for s in SKILL_TO_CATEGORY}

    # Prefer higher frequency and boost recognized technical terms & informative bigrams
    scored_terms = []
    for term, count in counts.items():
        if count < 1:
            continue
        is_bigram = " " in term
        if is_bigram and count < 2 and term not in skill_lookup:
            continue
        is_skill = term in skill_lookup
        weight = count * (1.8 if is_skill else 1.0) * (1.25 if is_bigram else 1.0)
        scored_terms.append((weight, term, count, is_skill))

    scored_terms.sort(key=lambda item: (-item[0], -item[2], item[1]))

    results = []
    seen = set()
    for _, term, count, is_skill in scored_terms:
        if term in seen:
            continue
        seen.add(term)
        results.append({"term": term, "count": count, "is_skill": is_skill})
        if len(results) >= top_n:
            break

    return results


# Section heading patterns
_SECTION_HEADERS = {
    "summary": re.compile(
        r"^(?:professional\s+summary|career\s+summary|summary|profile|about\s+me|objective|career\s+objective)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "skills": re.compile(
        r"^(?:technical\s+skills|core\s+skills|key\s+skills|skills\s*(?:&|and)\s*tools|skills\s*(?:&|and)\s*competencies|technologies|skills|tech\s+stack|proficiencies)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "experience": re.compile(
        r"^(?:work\s+experience|professional\s+experience|employment\s+history|career\s+history|experience|internships?|relevant\s+experience)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "projects": re.compile(
        r"^(?:academic\s+projects|personal\s+projects|key\s+projects|selected\s+projects|projects|portfolio)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "education": re.compile(
        r"^(?:education|academic\s+background|educational\s+qualifications|qualifications|academics)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "certifications": re.compile(
        r"^(?:certifications?|licenses?\s*(?:&|and)\s*certifications?|certificates|training\s*(?:&|and)\s*certifications?|credentials|courses)\s*[:\-]?$",
        re.IGNORECASE,
    ),
    "achievements": re.compile(
        r"^(?:achievements|awards|honors|honours|publications|extra[- ]?curricular)\s*[:\-]?$",
        re.IGNORECASE,
    ),
}


def segment_sections(text: str) -> dict[str, list[str]]:
    """Split resume text into logical sections based on standard heading lines."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        # Only test reasonably short lines as headings
        candidate = line.strip("•-*= ")
        matched_section = None
        if len(candidate) <= 55:
            for sec_name, pattern in _SECTION_HEADERS.items():
                if pattern.match(candidate):
                    matched_section = sec_name
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)

    return sections


def extract_contact_info(text: str) -> dict:
    """Extract email, phone number, LinkedIn, and GitHub URLs from resume text."""
    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
    phone_match = re.search(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3,5}\)?[\s\-]?)?\d{3,4}[\s\-]?\d{4}", text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_\-%]+", text, re.IGNORECASE)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_\-]+", text, re.IGNORECASE)

    return {
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "linkedin": linkedin_match.group(0) if linkedin_match else "",
        "github": github_match.group(0) if github_match else "",
    }


_DEGREE_PATTERN = re.compile(
    r"\b(?:Ph\.?D\.?|Doctor(?:ate)?|Master(?:'s)?|M\.?\s?Tech\.?|M\.?\s?S\.?|M\.?\s?Sc\.?|M\.?\s?C\.?\s?A\.?|M\.?\s?B\.?\s?A\.?|"
    r"M\.?\s?E\.?|Bachelor(?:'s)?|B\.?\s?Tech\.?|B\.?\s?E\.?|B\.?\s?S\.?|B\.?\s?Sc\.?|B\.?\s?C\.?\s?A\.?|B\.?\s?Com\.?|"
    r"Associate(?:'s)?|Diploma|High\s+School|Higher\s+Secondary)\b",
    re.IGNORECASE,
)


def extract_education(text: str, sections: dict[str, list[str]]) -> list[str]:
    """Extract educational qualification lines using section detection + degree regex."""
    results = []
    edu_lines = sections.get("education", [])
    if edu_lines:
        for line in edu_lines:
            cleaned = line.lstrip("- ").strip()
            if len(cleaned) >= 4:
                results.append(cleaned)
    else:
        for line in text.split("\n"):
            cleaned = line.lstrip("- ").strip()
            if _DEGREE_PATTERN.search(cleaned) and len(cleaned) <= 220:
                results.append(cleaned)

    # Deduplicate while preserving order
    return list(dict.fromkeys(results))[:10]


def extract_experience(sections: dict[str, list[str]]) -> list[str]:
    """Extract key work experience entries and bullet points."""
    exp_lines = sections.get("experience", [])
    results = [line.lstrip("- ").strip() for line in exp_lines if len(line.strip()) >= 8]
    return results[:18]


def extract_projects(sections: dict[str, list[str]]) -> list[str]:
    """Extract project titles and descriptions from the Projects section."""
    proj_lines = sections.get("projects", [])
    results = [line.lstrip("- ").strip() for line in proj_lines if len(line.strip()) >= 8]
    return results[:15]


_CERT_KEYWORDS = re.compile(
    r"\b(?:certified|certification|certificate|aws\s+certified|azure\s+fundamentals|az-900|az-204|"
    r"gcp|pmp|scrum\s+master|csm|cissp|comptia|oracle\s+certified|cisco|ccna|coursera|udemy|"
    r"google\s+data\s+analytics|meta\s+back-end|hackerrank|deeplearning\.ai)\b",
    re.IGNORECASE,
)


def extract_certifications(text: str, sections: dict[str, list[str]]) -> list[str]:
    """Extract certifications from the Certifications section or matching patterns."""
    results = []
    cert_lines = sections.get("certifications", [])
    if cert_lines:
        for line in cert_lines:
            cleaned = line.lstrip("- ").strip()
            if len(cleaned) >= 4:
                results.append(cleaned)
    else:
        for line in text.split("\n"):
            cleaned = line.lstrip("- ").strip()
            if _CERT_KEYWORDS.search(cleaned) and len(cleaned) <= 200:
                results.append(cleaned)

    return list(dict.fromkeys(results))[:12]


_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def estimate_experience_years(text: str, is_job_description: bool = False) -> float | None:
    """Estimate years of experience from explicit mentions or date ranges."""
    # First look for explicit patterns like "3+ years of experience" or "2-4 years"
    if is_job_description:
        range_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:\+|to|\-|–)\s*(\d+(?:\.\d+)?)\s*years?\s*(?:of)?\s*(?:relevant\s+|work\s+|professional\s+)?experience",
            text,
            re.IGNORECASE,
        )
        if range_match:
            return round(float(range_match.group(1)), 1)

    explicit = re.findall(
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s*(?:of\s+)?(?:relevant\s+|work\s+|professional\s+|industry\s+|hands-on\s+)?experience",
        text,
        re.IGNORECASE,
    )
    if explicit:
        values = [float(v) for v in explicit if float(v) <= 40]
        if values:
            return round(max(values) if not is_job_description else min(values), 1)

    if is_job_description:
        return None

    # Fallback for resumes: sum non-overlapping year ranges found in the experience section
    from datetime import date

    current_year = date.today().year
    current_month = date.today().month

    intervals = []
    date_range_re = re.compile(
        r"(?:([A-Za-z]{3,9})\s+)?((?:19|20)\d{2})\s*(?:\-|–|—|to)\s*(?:([A-Za-z]{3,9})\s+)?((?:19|20)\d{2}|present|current|now)",
        re.IGNORECASE,
    )
    for m in date_range_re.finditer(text):
        start_month = _MONTH_MAP.get((m.group(1) or "").lower(), 1)
        start_year = int(m.group(2))
        end_token = m.group(4).lower()
        if end_token in ("present", "current", "now"):
            end_year, end_month = current_year, current_month
        else:
            end_year = int(end_token)
            end_month = _MONTH_MAP.get((m.group(3) or "").lower(), 12)

        start_idx = start_year * 12 + start_month
        end_idx = end_year * 12 + end_month
        if 1990 <= start_year <= current_year and start_idx < end_idx and (end_idx - start_idx) <= 240:
            intervals.append((start_idx, end_idx))

    if not intervals:
        return None

    # Merge overlapping intervals so concurrent roles aren't double-counted
    intervals.sort()
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))

    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12.0, 1)


def analyze_resume_text(text: str) -> dict:
    """Run full NLP extraction on cleaned resume text."""
    sections = segment_sections(text)
    skills, categorized_skills = extract_skills(text)
    keywords = extract_keywords(text, top_n=25)
    education = extract_education(text, sections)
    experience = extract_experience(sections)
    projects = extract_projects(sections)
    certifications = extract_certifications(text, sections)
    contact_info = extract_contact_info(text)
    exp_text = "\n".join(sections.get("experience", [])) or text
    years_exp = estimate_experience_years(exp_text, is_job_description=False)
    word_count = len(re.findall(r"\b\w+\b", text))

    return {
        "skills": skills,
        "categorized_skills": categorized_skills,
        "keywords": keywords,
        "education": education,
        "experience": experience,
        "projects": projects,
        "certifications": certifications,
        "contact_info": contact_info,
        "estimated_years_experience": years_exp,
        "word_count": word_count,
        "sections_present": sorted(k for k, v in sections.items() if k != "header" and v),
    }


def analyze_job_description(text: str) -> dict:
    """Run NLP extraction on a target job description."""
    skills, categorized_skills = extract_skills(text)
    keywords = extract_keywords(text, top_n=25)
    required_years = estimate_experience_years(text, is_job_description=True)

    return {
        "skills": skills,
        "categorized_skills": categorized_skills,
        "keywords": keywords,
        "required_years_experience": required_years,
    }
