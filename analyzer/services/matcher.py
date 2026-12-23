"""Transparent scoring engine and data-driven recommendation generator."""

from collections import Counter
import math
import re

from .nlp_engine import analyze_job_description, analyze_resume_text, tokenize_text, _get_stopwords
from .skills_taxonomy import SKILL_TO_CATEGORY

# Transparent base weights (sum = 1.00)
WEIGHT_SKILL_MATCH = 0.45
WEIGHT_KEYWORD_MATCH = 0.25
WEIGHT_SIMILARITY = 0.20
WEIGHT_SECTION_QUALITY = 0.10

_STRONG_ACTION_VERBS = {
    "accelerated", "achieved", "architected", "automated", "built", "configured",
    "created", "decreased", "delivered", "deployed", "designed", "developed",
    "engineered", "enhanced", "established", "executed", "generated", "implemented",
    "improved", "increased", "integrated", "launched", "led", "maintained",
    "managed", "migrated", "modeled", "optimized", "orchestrated", "reduced",
    "refactored", "resolved", "scaled", "secured", "simplified", "streamlined",
    "tested", "transformed",
}


def compute_tfidf_cosine_similarity(resume_text: str, jd_text: str) -> float:
    """
    Calculate real TF-IDF cosine similarity (0-100) between resume and job description.
    Uses scikit-learn when installed, with an exact pure-Python TF-IDF fallback.
    """
    if not resume_text.strip() or not jd_text.strip():
        return 0.0

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        tfidf_matrix = vectorizer.fit_transform([resume_text, jd_text])
        score = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
        return round(max(0.0, min(100.0, score * 100.0)), 1)
    except Exception:
        # Pure-Python TF-IDF cosine similarity fallback
        stop_words = _get_stopwords()
        tokens_r = [t for t in tokenize_text(resume_text) if t not in stop_words]
        tokens_j = [t for t in tokenize_text(jd_text) if t not in stop_words]
        if not tokens_r or not tokens_j:
            return 0.0

        tf_r = Counter(tokens_r)
        tf_j = Counter(tokens_j)
        vocab = set(tf_r) | set(tf_j)

        idf = {}
        for term in vocab:
            df = (1 if term in tf_r else 0) + (1 if term in tf_j else 0)
            idf[term] = math.log((1 + 2) / (1 + df)) + 1.0

        vec_r = {t: (1.0 + math.log(tf_r[t])) * idf[t] for t in tf_r}
        vec_j = {t: (1.0 + math.log(tf_j[t])) * idf[t] for t in tf_j}

        dot = sum(vec_r.get(t, 0.0) * vec_j.get(t, 0.0) for t in vocab)
        norm_r = math.sqrt(sum(v * v for v in vec_r.values()))
        norm_j = math.sqrt(sum(v * v for v in vec_j.values()))
        if norm_r == 0 or norm_j == 0:
            return 0.0
        return round((dot / (norm_r * norm_j)) * 100.0, 1)


def evaluate_resume_structure(resume_text: str, resume_info: dict) -> tuple[float, list[dict]]:
    """
    Evaluate structural completeness and impact cues (0-100) with transparent checks.
    """
    checks = []
    score = 0.0

    # 1. Contact info (15 pts)
    contact = resume_info.get("contact_info", {})
    has_email = bool(contact.get("email"))
    has_phone = bool(contact.get("phone"))
    has_links = bool(contact.get("linkedin") or contact.get("github"))
    contact_pts = (6 if has_email else 0) + (5 if has_phone else 0) + (4 if has_links else 0)
    score += contact_pts
    checks.append({
        "label": "Contact Information",
        "passed": contact_pts >= 11,
        "points": contact_pts,
        "max_points": 15,
        "detail": (
            "Email, phone, and profile links detected."
            if contact_pts == 15
            else "Missing: " + ", ".join(
                name for name, ok in [("Email", has_email), ("Phone", has_phone), ("LinkedIn/GitHub", has_links)] if not ok
            ) + "."
        ),
    })

    # 2. Core sections (40 pts)
    has_skills = bool(resume_info.get("skills"))
    has_edu = bool(resume_info.get("education"))
    has_exp = bool(resume_info.get("experience"))
    has_proj = bool(resume_info.get("projects"))
    has_cert = bool(resume_info.get("certifications"))
    section_pts = (
        (10 if has_skills else 0)
        + (10 if has_exp else 0)
        + (8 if has_edu else 0)
        + (7 if has_proj else 0)
        + (5 if has_cert else 0)
    )
    score += section_pts
    missing_secs = [
        label for label, ok in [
            ("Skills", has_skills),
            ("Experience", has_exp),
            ("Education", has_edu),
            ("Projects", has_proj),
            ("Certifications", has_cert),
        ] if not ok
    ]
    checks.append({
        "label": "Core Resume Sections",
        "passed": section_pts >= 30,
        "points": section_pts,
        "max_points": 40,
        "detail": (
            "All major sections (Skills, Experience, Education, Projects, Certifications) detected."
            if not missing_secs
            else f"Sections not clearly detected: {', '.join(missing_secs)}."
        ),
    })

    # 3. Quantifiable achievements (20 pts)
    metrics = re.findall(r"\b\d+(?:\.\d+)?%|\$\d[\d,]*|\b\d+\+\s*(?:users|clients|projects|requests|ms|days|hours|engineers|customers)", resume_text, re.IGNORECASE)
    metric_count = len(metrics)
    metric_pts = 20 if metric_count >= 3 else (12 if metric_count >= 1 else 0)
    score += metric_pts
    checks.append({
        "label": "Quantifiable Impact Metrics",
        "passed": metric_count >= 2,
        "points": metric_pts,
        "max_points": 20,
        "detail": (
            f"Found {metric_count} measurable metric(s) such as percentages, amounts, or scale indicators."
            if metric_count
            else "No measurable results (e.g., %, $, user counts, latency reductions) detected."
        ),
    })

    # 4. Action verbs (15 pts)
    words = {w.lower() for w in re.findall(r"\b[A-Za-z]+\b", resume_text)}
    matched_verbs = sorted(words & _STRONG_ACTION_VERBS)
    verb_pts = 15 if len(matched_verbs) >= 6 else (10 if len(matched_verbs) >= 3 else (5 if matched_verbs else 0))
    score += verb_pts
    checks.append({
        "label": "Strong Action Verbs",
        "passed": len(matched_verbs) >= 4,
        "points": verb_pts,
        "max_points": 15,
        "detail": (
            f"Detected {len(matched_verbs)} action verb(s) (e.g., {', '.join(matched_verbs[:5])})."
            if matched_verbs
            else "Few strong action verbs found. Lead bullets with verbs like Built, Designed, Optimized."
        ),
    })

    # 5. Optimal length (10 pts)
    word_count = resume_info.get("word_count", 0)
    if 250 <= word_count <= 950:
        len_pts = 10
        len_detail = f"Well-balanced length ({word_count} words)."
        len_ok = True
    elif 150 <= word_count < 250 or 950 < word_count <= 1300:
        len_pts = 6
        len_detail = f"Acceptable length ({word_count} words), target 300-900 words for ideal readability."
        len_ok = True
    else:
        len_pts = 2
        len_detail = (
            f"Resume is quite brief ({word_count} words). Add concrete project and role details."
            if word_count < 150
            else f"Resume is quite lengthy ({word_count} words). Trim older or redundant bullet points."
        )
        len_ok = False
    score += len_pts
    checks.append({
        "label": "Document Length",
        "passed": len_ok,
        "points": len_pts,
        "max_points": 10,
        "detail": len_detail,
    })

    return round(min(100.0, score), 1), checks


def _build_category_comparison(
    resume_skills: set[str],
    jd_categorized: dict[str, list[str]],
) -> list[dict]:
    """Compare matched vs required skills for each skill category present in the JD."""
    comparison = []
    for category, jd_list in sorted(jd_categorized.items()):
        matched = [s for s in jd_list if s in resume_skills]
        missing = [s for s in jd_list if s not in resume_skills]
        pct = round((len(matched) / len(jd_list)) * 100.0, 1) if jd_list else 0.0
        comparison.append({
            "category": category,
            "required_count": len(jd_list),
            "matched_count": len(matched),
            "missing_count": len(missing),
            "percentage": pct,
            "matched": matched,
            "missing": missing,
        })
    return comparison


def generate_recommendations(
    resume_text: str,
    resume_info: dict,
    jd_info: dict,
    matched_skills: list[str],
    missing_skills: list[str],
    missing_keywords: list[dict],
    section_feedback: list[dict],
    overall_score: float,
) -> list[dict]:
    """Generate actionable, strictly content-grounded improvement recommendations."""
    recs = []

    # 1. Missing technical & required skills grouped by priority
    if missing_skills:
        tech_missing = [s for s in missing_skills if SKILL_TO_CATEGORY.get(s) != "Soft Skills"]
        soft_missing = [s for s in missing_skills if SKILL_TO_CATEGORY.get(s) == "Soft Skills"]

        if tech_missing:
            top_tech = tech_missing[:6]
            recs.append({
                "priority": "High",
                "badge": "danger",
                "category": "Missing Technical Skills",
                "title": f"Address {len(tech_missing)} missing technical skill(s) from the job description",
                "description": (
                    f"The job description references {', '.join(top_tech)}"
                    + (f" (and {len(tech_missing) - 6} more)" if len(tech_missing) > 6 else "")
                    + ", which were not found in your resume. If you have hands-on experience with any of these, "
                    "add them to your Skills section and describe where you applied them in Work Experience or Projects."
                ),
            })

            # Group top missing by category for targeted guidance
            by_cat: dict[str, list[str]] = {}
            for sk in tech_missing[:8]:
                cat = SKILL_TO_CATEGORY.get(sk, "Technical Skills")
                by_cat.setdefault(cat, []).append(sk)
            for cat, items in list(by_cat.items())[:2]:
                recs.append({
                    "priority": "Medium",
                    "badge": "warning",
                    "category": cat,
                    "title": f"Strengthen your {cat} alignment",
                    "description": (
                        f"Consider building a small project or earning practical familiarity with "
                        f"{', '.join(items)} to directly satisfy the role's {cat.lower()} requirements."
                    ),
                })

        if soft_missing:
            recs.append({
                "priority": "Low",
                "badge": "info",
                "category": "Soft Skills & Collaboration",
                "title": "Demonstrate key soft skills through examples",
                "description": (
                    f"The posting highlights {', '.join(soft_missing[:4])}. "
                    "Rather than simply listing these words, illustrate them in project or role bullets "
                    "(e.g., cross-team collaboration, mentoring peers, or stakeholder demos)."
                ),
            })
    else:
        if jd_info.get("skills"):
            recs.append({
                "priority": "Low",
                "badge": "success",
                "category": "Skill Coverage",
                "title": "All detected job-description skills are present!",
                "description": (
                    f"Your resume covers all {len(matched_skills)} skill(s) extracted from the job description. "
                    "Focus next on sharpening measurable outcomes and tailoring your top summary line to the role."
                ),
            })

    # 2. Missing high-frequency JD keywords
    non_skill_missing_kw = [kw["term"] for kw in missing_keywords if not kw.get("is_skill")][:6]
    if non_skill_missing_kw:
        recs.append({
            "priority": "Medium",
            "badge": "warning",
            "category": "Keyword Optimization",
            "title": "Weave missing domain keywords naturally into your bullets",
            "description": (
                f"Important terms appearing in the job description but absent from your resume include: "
                f"{', '.join(non_skill_missing_kw)}. Mirroring accurate role terminology improves ATS readability "
                "and recruiter scan clarity—only include terms that genuinely reflect your work."
            ),
        })

    # 3. Experience gap check
    req_yrs = jd_info.get("required_years_experience")
    cand_yrs = resume_info.get("estimated_years_experience")
    if req_yrs is not None and cand_yrs is not None and cand_yrs + 0.5 < req_yrs:
        recs.append({
            "priority": "High",
            "badge": "danger",
            "category": "Experience Alignment",
            "title": f"Bridge the experience gap (~{cand_yrs} yrs shown vs. {req_yrs}+ yrs requested)",
            "description": (
                f"The job description requests around {req_yrs}+ years of experience, while the date ranges "
                f"detected on your resume total approximately {cand_yrs} years. Highlight substantial internships, "
                "freelance work, open-source contributions, or end-to-end capstone projects to demonstrate readiness."
            ),
        })

    # 4. Section & impact checks grounded in resume structure
    for item in section_feedback:
        if not item["passed"]:
            if item["label"] == "Quantifiable Impact Metrics":
                recs.append({
                    "priority": "High",
                    "badge": "danger",
                    "category": "Impact & Metrics",
                    "title": "Add measurable numbers to your achievements",
                    "description": (
                        "Recruiters respond strongly to quantified results. Rewrite key bullets using "
                        "'Action + Technology + Measurable Outcome' (for example: 'Optimized SQL queries, reducing "
                        "API response time by 35%' or 'Built REST APIs serving 10,000+ monthly requests')."
                    ),
                })
            elif item["label"] == "Strong Action Verbs":
                recs.append({
                    "priority": "Medium",
                    "badge": "warning",
                    "category": "Writing Clarity",
                    "title": "Start bullet points with stronger action verbs",
                    "description": (
                        "Replace passive phrases like 'Responsible for' or 'Worked on' with direct verbs "
                        "such as 'Architected', 'Implemented', 'Automated', 'Optimized', or 'Deployed'."
                    ),
                })
            elif item["label"] == "Core Resume Sections":
                recs.append({
                    "priority": "Medium",
                    "badge": "warning",
                    "category": "Resume Structure",
                    "title": "Add clear standard section headings",
                    "description": item["detail"] + " Use clean ATS-friendly headings so parsers map your background accurately.",
                })
            elif item["label"] == "Contact Information":
                recs.append({
                    "priority": "Medium",
                    "badge": "warning",
                    "category": "Contact Details",
                    "title": "Complete your contact header",
                    "description": item["detail"] + " Include a clickable LinkedIn or GitHub profile for technical roles.",
                })
            elif item["label"] == "Document Length":
                recs.append({
                    "priority": "Low",
                    "badge": "info",
                    "category": "Readability",
                    "title": "Tune resume length for quick scanning",
                    "description": item["detail"],
                })

    # 5. Summary advice for very low match score
    if overall_score < 45 and not resume_info.get("certifications"):
        recs.append({
            "priority": "Low",
            "badge": "info",
            "category": "Certifications",
            "title": "Consider adding a relevant certification",
            "description": (
                "No certifications were detected. Adding a verified course or credential tied directly to "
                "one of your target role's missing skills can boost recruiter confidence."
            ),
        })

    # Ensure High -> Medium -> Low ordering
    order = {"High": 0, "Medium": 1, "Low": 2}
    recs.sort(key=lambda r: order.get(r["priority"], 3))
    return recs


def compare_resume_and_jd(resume_text: str, jd_text: str, resume_info: dict | None = None, jd_info: dict | None = None) -> dict:
    """
    Compare a resume against a job description using transparent, deterministic NLP scoring.

    Scoring Formula:
        Overall = (0.45 * Skill Match) + (0.25 * Keyword Match)
                + (0.20 * TF-IDF Similarity) + (0.10 * Structure & Impact)
    (If a JD contains zero taxonomy skills, the 45% weight is redistributed proportionally
    across Keyword Match, Similarity, and Structure.)
    """
    if resume_info is None:
        resume_info = analyze_resume_text(resume_text)
    if jd_info is None:
        jd_info = analyze_job_description(jd_text)

    resume_skills_set = set(resume_info["skills"])
    jd_skills = jd_info["skills"]

    matched_skills = sorted([s for s in jd_skills if s in resume_skills_set], key=lambda s: s.lower())
    missing_skills = sorted([s for s in jd_skills if s not in resume_skills_set], key=lambda s: s.lower())
    extra_skills = sorted([s for s in resume_info["skills"] if s not in set(jd_skills)], key=lambda s: s.lower())

    # 1. Skill Match Score (0-100)
    has_jd_skills = len(jd_skills) > 0
    if has_jd_skills:
        skill_match_score = round((len(matched_skills) / len(jd_skills)) * 100.0, 1)
    else:
        skill_match_score = 0.0

    # 2. Keyword Match Score (0-100) — check presence of top JD keywords in resume text
    resume_lower = resume_text.lower()
    resume_token_set = set(tokenize_text(resume_text))
    jd_keywords = jd_info["keywords"][:20]
    matched_keywords = []
    missing_keywords = []
    weighted_hit = 0.0
    weighted_total = 0.0

    for kw in jd_keywords:
        term = kw["term"]
        weight = max(1.0, float(kw["count"]))
        weighted_total += weight
        if " " in term:
            present = bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", resume_lower))
        else:
            present = term in resume_token_set or bool(
                re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", resume_lower)
            )
        if present:
            weighted_hit += weight
            matched_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    keyword_match_score = round((weighted_hit / weighted_total) * 100.0, 1) if weighted_total > 0 else 0.0

    # 3. TF-IDF Cosine Similarity (0-100)
    similarity_score = compute_tfidf_cosine_similarity(resume_text, jd_text)

    # 4. Structure & Impact Score (0-100)
    section_score, section_feedback = evaluate_resume_structure(resume_text, resume_info)

    # Transparent weighted overall score
    if has_jd_skills:
        weights = {
            "skill": WEIGHT_SKILL_MATCH,
            "keyword": WEIGHT_KEYWORD_MATCH,
            "similarity": WEIGHT_SIMILARITY,
            "section": WEIGHT_SECTION_QUALITY,
        }
    else:
        weights = {
            "skill": 0.0,
            "keyword": 0.45,
            "similarity": 0.35,
            "section": 0.20,
        }

    overall_score = round(
        weights["skill"] * skill_match_score
        + weights["keyword"] * keyword_match_score
        + weights["similarity"] * similarity_score
        + weights["section"] * section_score,
        1,
    )
    overall_score = max(0.0, min(100.0, overall_score))

    category_comparison = _build_category_comparison(
        resume_skills_set, jd_info.get("categorized_skills", {})
    )

    recommendations = generate_recommendations(
        resume_text=resume_text,
        resume_info=resume_info,
        jd_info=jd_info,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        missing_keywords=missing_keywords,
        section_feedback=section_feedback,
        overall_score=overall_score,
    )

    score_breakdown = {
        "weights_percent": {
            "skill_match": round(weights["skill"] * 100),
            "keyword_match": round(weights["keyword"] * 100),
            "text_similarity": round(weights["similarity"] * 100),
            "structure_quality": round(weights["section"] * 100),
        },
        "weighted_contributions": {
            "skill_match": round(weights["skill"] * skill_match_score, 1),
            "keyword_match": round(weights["keyword"] * keyword_match_score, 1),
            "text_similarity": round(weights["similarity"] * similarity_score, 1),
            "structure_quality": round(weights["section"] * section_score, 1),
        },
        "totals": {
            "jd_skills_count": len(jd_skills),
            "matched_skills_count": len(matched_skills),
            "missing_skills_count": len(missing_skills),
            "resume_skills_count": len(resume_info["skills"]),
            "jd_keywords_count": len(jd_keywords),
            "matched_keywords_count": len(matched_keywords),
            "missing_keywords_count": len(missing_keywords),
            "resume_word_count": resume_info["word_count"],
        },
    }

    return {
        "overall_score": overall_score,
        "skill_match_score": skill_match_score,
        "keyword_match_score": keyword_match_score,
        "similarity_score": similarity_score,
        "section_score": section_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "extra_skills": extra_skills,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "resume_keywords": resume_info["keywords"],
        "jd_keywords": jd_keywords,
        "category_comparison": category_comparison,
        "score_breakdown": score_breakdown,
        "recommendations": recommendations,
        "section_feedback": section_feedback,
    }
