import pytest

from analyzer import AnalysisError, analyze_resume
from sample import JOB, RESUME
from skill_extractor import ROLES, compare_skills, extract_skills


def test_aliases_and_boundaries():
    assert extract_skills("JavaScript digital GitHub claims") == {
        "JavaScript",
        "GitHub",
    }
    assert extract_skills("C++ C# React.js postgres K8s NLP") == {
        "C++",
        "C#",
        "React",
        "PostgreSQL",
        "Kubernetes",
        "Natural language processing",
    }
    assert extract_skills("Python, Java, SQL, Spring Boot") == {
        "Python",
        "Java",
        "SQL",
        "Spring Boot",
    }


def test_partial_evidence_and_preferred():
    s = compare_skills(
        "PostgreSQL Python",
        "Python and SQL required. Java preferred.\nNice to have:\nDocker\nRequirements:\nGit",
    )
    assert s["matching"] == ["Python"]
    assert s["partial"] == {"SQL": "PostgreSQL"}
    assert s["missing"] == ["Git"]
    assert s["preferred"] == ["Docker", "Java"]
    assert s["percent"] == 33


@pytest.mark.parametrize("job", list(ROLES.values()))
def test_roles(job):
    result = analyze_resume(RESUME, job)
    assert result["skills"]["required"]
    assert 0 <= result["score"] <= 100
    assert sum(f["weight"] for f in result["factors"]) == 100
    assert result["score"] == sum(f["points"] for f in result["factors"])


def test_keyword_stuffing_and_relevance():
    r = analyze_resume(RESUME, JOB)
    assert r == analyze_resume(RESUME, JOB)
    repeated = analyze_resume(RESUME + "\nPython " * 20, JOB)
    assert repeated["score"] == r["score"]
    assert next(k["count"] for k in repeated["keywords"] if k["term"] == "Python") > 20
    assert (
        r["score"]
        > analyze_resume(RESUME, "Java Spring Boot Hibernate Oracle")["score"]
    )
    assert r["sections"]["Contact"] == "Complete"
    assert r["sections"]["Internships"] == "Complete"
    assert r["skills"]["missing"] == ["Docker"]
    assert "Docker" in str(r["tips"])


def test_custom_role_without_dictionary_terms():
    r = analyze_resume(
        "Skills: horticulture\nProjects\nWorked on soil monitoring",
        "Research soil conditions and horticulture",
    )
    assert r["skills"]["percent"] is None
    assert r["factors"][0]["weight"] == 60
    assert r["sections"]["Projects"] == "Incomplete"
    assert r["sections"]["Contact"] == "Missing"
    assert r["tips"]["Critical"]
    assert "Before:" in str(r["tips"])
    assert "verified" in str(r["tips"])
    with pytest.raises(AnalysisError):
        analyze_resume(RESUME, "the the the and")


def test_optional_clause_contact_noise_and_coaching():
    result = analyze_resume(
        "python@example.org\nProjects\nHelped with website developement",
        "Java required, Python preferred",
    )
    assert not result["skills"]["matching"]
    assert result["skills"]["missing"] == ["Java"]
    assert result["skills"]["preferred"] == ["Python"]
    assert any('Check "developement"' in tip for tip in result["tips"]["Recommended"])
