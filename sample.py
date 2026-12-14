"""Fictional inputs for the public, read-only sample. Uses the regular analyzer."""

from functools import lru_cache

from analyzer import analyze_resume

ROLE = "Python Developer"
JOB = """Build REST APIs with Python, Flask and PostgreSQL.
Use Docker and Git to deploy services. Write unit tests and monitor performance.
We value communication and teamwork."""
RESUME = """Sam Rivera
sam@example.com | +1 202 555 0134
Summary
Python developer building REST APIs for campus services with Flask and PostgreSQL.
Education
BSc Computer Science, Example University
Technical Skills
Python, Flask, PostgreSQL, Git, JavaScript, Linux
Projects
Campus library
- Built REST APIs with Python and Flask to monitor library loans.
- Improved PostgreSQL query performance by 35% for 500 users.
- Used Git for teamwork and code reviews.
Internships
- Wrote unit tests for Python services and documented communication with users.
Achievements
Won the university code challenge."""


@lru_cache(maxsize=1)
def example():
    return analyze_resume(RESUME, JOB)
