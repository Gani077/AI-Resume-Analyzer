"""Deterministic scoring. Only the supplied posting defines the job requirements."""

import re
from collections import Counter

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from review import EMAIL, PHONE, completeness, inspect_resume, recommend
from skill_extractor import LOOKUP, PATTERN, ROLES, compare_skills, normalize

STOP = ENGLISH_STOP_WORDS.union(
    """
job description role ideal candidate skills skill experience required requirements
qualifications excellent strong good ability looking join company team work working
years year relevant knowledge understanding preferred minimum plus nice need
developer engineer seeking position responsibilities including using must able
proficiency proficient familiar familiarity hands based people hiring apply use write value build used uses new proven great ensure support maintain
""".split()
)


class AnalysisError(ValueError):
    pass


def terms(text):
    """Keep multiword skills and punctuation intact. Exclude contact data."""
    text = normalize(PHONE.sub(" ", EMAIL.sub(" ", text)))
    result = []
    cursor = 0
    for match in PATTERN.finditer(text):
        result.extend(words(text[cursor : match.start()]))
        result.append(LOOKUP[match[0].lower()])
        cursor = match.end()
    result.extend(words(text[cursor:]))
    return result


def words(text):
    return [
        s
        for s in re.findall(r"\b[a-z][a-z0-9-]{2,39}\b", text.lower())
        if s not in STOP
    ]


def compare_terms(text, job, work):
    counts = Counter(terms(text))
    requested = Counter(terms(job))
    if not requested:
        raise AnalysisError("Include specific duties or skills from the job posting.")
    # A small, fixed reference corpus keeps keyword selection independent of the resume.
    model = TfidfVectorizer(analyzer=terms, binary=True)
    matrix = model.fit_transform([job, *ROLES.values()])
    target = matrix[:1]
    relevance = float(
        cosine_similarity(target, model.transform([" ".join(work)]))[0, 0]
    )
    features = model.get_feature_names_out()
    weights = {features[i]: float(v) for i, v in zip(target.indices, target.data)}
    # A second mention in the job is informative. More mentions have no extra weight.
    ranked = sorted(requested, key=lambda s: -weights[s] * min(2, requested[s]))[:20]
    keywords = [dict(term=s, count=counts[s], job=requested[s]) for s in ranked]
    coverage = sum(bool(counts[s]) for s in ranked) / len(ranked)
    return keywords, coverage, min(1.0, relevance)


def analyze_resume(resume_text, job_description):
    skills = compare_skills(
        EMAIL.sub(" ", resume_text), EMAIL.sub(" ", job_description)
    )
    sections, checks, blocks, work, contact = inspect_resume(resume_text)
    keywords, coverage, relevance = compare_terms(resume_text, job_description, work)
    required = len(skills["required"])
    factors = []

    def add(name, ratio, weight):
        factors.append(dict(name=name, points=round(weight * ratio), weight=weight))

    if required:
        add("Skills match", len(skills["matching"]) / required, 35)
    add("Keyword coverage", coverage, 25 if required else 60)
    add("Relevant work & projects", relevance, 15)
    add("Core sections", completeness(sections), 15)
    add("Readability", sum(checks.values()) / len(checks), 10)
    return dict(
        score=sum(x["points"] for x in factors),
        factors=factors,
        skills=skills,
        keywords=keywords,
        coverage=round(100 * coverage),
        relevance=round(100 * relevance),
        sections=sections,
        checks=checks,
        tips=recommend(
            resume_text,
            sections,
            checks,
            blocks,
            work,
            contact,
            skills,
            keywords,
            relevance,
        ),
    )
