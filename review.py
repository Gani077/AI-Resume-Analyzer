"""English heading, readability and coaching heuristics."""

import re
from collections import defaultdict

HEADINGS = {
    "Summary": "summary|professional summary|profile|objective|career objective|about me|professional profile|career summary",
    "Education": "education|academics|academic qualifications|educational qualifications|academic background",
    "Skills": "skills|technical skills|key skills|core competencies|skills and tools|technologies|tech stack",
    "Experience": "work experience|professional experience|employment|employment history|experience|work history|relevant experience",
    "Internships": "internships|internship|internship experience|industrial training",
    "Projects": "projects|academic projects|key projects|personal projects|selected projects|technical projects",
    "Certifications": "certifications|certificates|licenses and certifications|courses|courses and certifications",
    "Achievements": "achievements|awards|awards and achievements|honors|accomplishments",
}
NAMES = {
    alias: title for title, aliases in HEADINGS.items() for alias in aliases.split("|")
}
EMAIL = re.compile(r"[\w.+-]{1,100}@[\w.-]{1,150}\.[a-z]{2,}", re.I)
PHONE = re.compile(r"(?<!\d)\+?(?:\d[ ().-]{0,3}){9,14}\d(?!\d)")
WEAK = re.compile(
    r"^(?:worked on|helped(?: with)?|responsible for|assisted(?: with)?|involved in|did)\b",
    re.I,
)
METRIC = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|x\b|ms\b|seconds?|hours?|users?|requests?|customers?|records?|tests?|teams?|students?|transactions?)|\$\d",
    re.I,
)


def inspect_resume(text):
    lines = [line.strip(" \t•-*▪") for line in text.splitlines() if line.strip()]
    content = defaultdict(list)
    headers = []
    current = None
    for line in lines:
        title, _, rest = line.partition(":")
        key = NAMES.get(title.strip().lower().replace("&", "and"))
        if key:
            current = key
            headers.append((key, title.isupper()))
            line = rest.strip()
        if line and current:
            content[current].append(line)
    names = [k for k, _ in headers]
    blocks = {key: " ".join(content[key]) for key in HEADINGS}
    email, phone = bool(EMAIL.search(text)), bool(PHONE.search(text))
    sections = {
        "Contact": "Complete"
        if email and phone
        else "Incomplete"
        if email or phone
        else "Missing"
    }
    for key, value in blocks.items():
        minimum = {
            "Summary": 8,
            "Experience": 5,
            "Projects": 5,
            "Internships": 4,
            "Education": 2,
        }.get(key, 1)
        sections[key] = (
            "Complete"
            if len(value.split()) >= minimum
            else "Incomplete"
            if key in names
            else "Missing"
        )
    checks = {
        "80+ words, 30+ distinct, mostly readable text": len(text.split()) >= 80
        and len(set(text.lower().split())) >= 30
        and text.count("�") < 3
        and sum(c.isalpha() for c in text) >= 0.45 * len(text),
        "Short, scannable lines": len(lines) >= 5
        and all(len(line) <= 320 for line in lines),
        "Consistent, distinct headings": len(names) >= 2
        and len(set(names)) == len(names)
        and len({caps for _, caps in headers}) == 1,
        "Bullets or quantified outcomes": bool(
            re.search(r"(?m)^\s*[-•▪*]", text) or METRIC.search(text)
        ),
    }
    work = [
        line for k in ("Experience", "Internships", "Projects") for line in content[k]
    ]
    return sections, checks, blocks, work, (email, phone)


def completeness(sections):
    points = {"Missing": 0, "Incomplete": 0.5, "Complete": 1}
    # A student project can substitute for formal employment.
    core = sum(
        points[sections[k]] for k in ("Contact", "Summary", "Education", "Skills")
    )
    evidence = max(
        points[sections[k]] for k in ("Projects", "Experience", "Internships")
    )
    return (core + evidence) / 5


def recommend(
    text, sections, checks, blocks, work, contact, skills, keywords, relevance
):
    critical, recommended, optional = [], [], []
    if not all(contact):
        absent = [
            s
            for s, found in zip(("email address", "phone number"), contact)
            if not found
        ]
        critical.append(
            "Make your " + " and ".join(absent) + " easy to find in selectable text."
        )
    if not work:
        critical.append(
            "Add a Projects, Experience or Internships heading and describe your own contribution under it."
        )
    readable, short, headings, _ = checks.values()
    if not readable:
        critical.append(
            "Check the exported text for gaps or unreadable symbols. Use selectable text and a simple single column."
        )
    if skills["missing"]:
        recommended.append(
            "If you have used "
            + ", ".join(skills["missing"][:5])
            + ", show where and how. Leave out skills you cannot demonstrate."
        )
    if skills["partial"]:
        skill, evidence = next(iter(skills["partial"].items()))
        recommended.append(
            f"The job mentions {skill}. Your resume mentions {evidence}. Clarify any direct experience with {skill}."
        )
    other = [
        k["term"]
        for k in keywords
        if not k["count"] and k["term"] not in skills["required"] + skills["preferred"]
    ]
    if other:
        recommended.append(
            "Consider the job's terms ("
            + ", ".join(other[:4])
            + ") when describing relevant work. Use them only where accurate."
        )
    for name, tip in {
        "Summary": "Write a short summary connecting your target role to a specific project or result.",
        "Education": "Include your degree, institution and graduation year under Education.",
        "Skills": "Group your strongest, demonstrable skills under a Skills heading.",
    }.items():
        if sections[name] != "Complete":
            recommended.append(tip)
    if work and relevance < 0.25:
        recommended.append(
            "Lead with the project or task most relevant to this posting and explain how you applied the requested skills."
        )
    if blocks["Projects"] and (
        len(blocks["Projects"].split()) < 12
        or not re.search(
            r"\b(built|designed|created|developed|implemented|trained|analyzed|deployed|automated|reduced|led|improved|tested)\b",
            blocks["Projects"],
            re.I,
        )
    ):
        recommended.append(
            "Make the project description specific. Name the problem, your contribution, the tools and the outcome."
        )
    if work and not METRIC.search(" ".join(work) + " " + blocks["Achievements"]):
        recommended.append(
            "Quantify an outcome with a verified result such as time saved, users served or tests added."
        )
    weak = next((s for s in work if WEAK.search(s)), None)
    if weak:
        topic = WEAK.sub("", weak).strip(" .:")[:80] or "[project]"
        recommended.append(
            f'Before: "{weak[:140]}" After: "[Action verb] [specific contribution] for {topic} using [tool], achieving [verified result]." Replace each bracket with facts.'
        )
    if not short:
        recommended.append(
            "Split dense paragraphs into concise bullets, one result per line."
        )
    if not headings:
        recommended.append(
            "Use standard headings on separate lines with consistent capitalization and no duplicates."
        )
    typo = re.search(
        r"\b(the|and|to|for|in|of)\s+\1\b|\b(?:recieve|experiance|managment|developement|sucessfully|responsibile)\b",
        text,
        re.I,
    )
    if typo:
        recommended.append(f'Check "{typo[0]}" for a repeated word or spelling error.')
    if sections["Certifications"] != "Complete":
        optional.append(
            "List relevant certifications with issuer and year if you hold any."
        )
    if sections["Achievements"] != "Complete":
        optional.append("Highlight a relevant award or achievement if you have one.")
    if skills["matching"]:
        optional.append(
            "Prepare a short interview example demonstrating "
            + skills["matching"][0]
            + "."
        )
    return {"Critical": critical, "Recommended": recommended, "Optional": optional}
