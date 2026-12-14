"""Local vocabulary built from the original project's skill lists."""

import re

ROLES = {
    "Software Developer": "Develop software with Git, object oriented programming, unit testing and SQL.",
    "Java Developer": "Build microservices and REST APIs with Java, Spring Boot, Hibernate and MySQL.",
    "Python Developer": "Build Python services using Flask, Django, PostgreSQL, Git and Docker.",
    "Data Analyst": "Analyze data with SQL, Excel, Tableau, Power BI, Python and statistics.",
    "Data Scientist": "Train machine learning models with Python, pandas, NumPy, scikit-learn and statistics.",
    "Machine Learning Engineer": "Deploy machine learning models with Python, PyTorch, Docker, Kubernetes and MLOps.",
    "Web Developer": "Create responsive websites using HTML, CSS, JavaScript, React and accessibility standards.",
    "Full Stack Developer": "Deliver web applications with TypeScript, React, Node.js, Express.js and MongoDB.",
    "AI/ML Engineer": "Train deep learning and NLP models with Python, TensorFlow, computer vision and PyTorch.",
}

GROUPS = {
    "Programming languages": "Python|Java|JavaScript|C++|C#|C|Ruby|Go|Rust|PHP|Swift|Kotlin|Scala|Perl|R|MATLAB|TypeScript|Bash|Dart",
    "Frameworks & libraries": "React|React Native|Angular|Vue.js|Express.js|Django|Flask|FastAPI|Spring Boot|Spring|Hibernate|ASP.NET|.NET|Laravel|Rails|jQuery|Bootstrap|Tailwind CSS|Flutter|Xamarin|Ionic|Next.js|TensorFlow|PyTorch|Keras|scikit-learn|Pandas|NumPy|Matplotlib|Seaborn|NLTK|OpenCV|Hugging Face|XGBoost|LightGBM|CatBoost|Jest|Mocha|Pytest|Spark|LangChain",
    "Databases": "SQL|MySQL|PostgreSQL|MongoDB|Redis|Oracle|SQLite|Cassandra|Elasticsearch|DynamoDB|Firebase|Supabase|NoSQL|SQL Server|Snowflake|BigQuery",
    "Tools & technologies": "HTML|CSS|Node.js|Sass|AWS|Azure|Google Cloud|Heroku|DigitalOcean|Vercel|Netlify|Alibaba Cloud|Docker|Kubernetes|Jenkins|Git|GitHub|GitLab|CI/CD|Terraform|Ansible|Linux|Ubuntu|Nginx|Apache|Webpack|Vite|iOS|Android|REST API|GraphQL|Jira|Figma|Adobe XD|Tableau|Power BI|Excel|Selenium|Cypress|Kafka|Airflow|Postman|PowerPoint",
    "Soft skills": "Communication|Problem solving|Collaboration|Teamwork|Leadership|Adaptability|Time management|Critical thinking|Attention to detail|Mentoring|Presentation skills",
    "Domain skills": "Object oriented programming|Data structures|Algorithms|Unit testing|Microservices|Agile|Scrum|DevOps|Machine learning|Deep learning|Data science|Data analysis|Data visualization|Statistics|Predictive modeling|Natural language processing|Computer vision|Reinforcement learning|Time series analysis|Feature engineering|Model deployment|MLOps|ETL|Data engineering|Business intelligence|Cybersecurity|Accounting|Financial modeling|UX design|SEO|Project management|Generative AI|LLM|RAG|A/B testing",
}
CATEGORIES = {
    name: group for group, names in GROUPS.items() for name in names.split("|")
}
ALIASES = {
    "js": "JavaScript",
    "ts": "TypeScript",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "react.js": "React",
    "reactjs": "React",
    "vue": "Vue.js",
    "vuejs": "Vue.js",
    "expressjs": "Express.js",
    "nextjs": "Next.js",
    "html5": "HTML",
    "css3": "CSS",
    "tailwind": "Tailwind CSS",
    "postgres": "PostgreSQL",
    "mongo": "MongoDB",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "gcp": "Google Cloud",
    "amazon web services": "AWS",
    "k8s": "Kubernetes",
    "golang": "Go",
    "restful apis": "REST API",
    "restful api": "REST API",
    "rest apis": "REST API",
    "unit tests": "Unit testing",
    "oop": "Object oriented programming",
    "object-oriented programming": "Object oriented programming",
    "problem-solving": "Problem solving",
    "ml": "Machine learning",
    "nlp": "Natural language processing",
    "powerbi": "Power BI",
    "statistical analysis": "Statistics",
    "llms": "LLM",
    "large language models": "LLM",
    "communication skills": "Communication",
    "data analytics": "Data analysis",
    "data visualisation": "Data visualization",
}
# Related skills are evidence to review, never counted as an exact match.
RELATED = {
    "SQL": ["MySQL", "SQLite", "PostgreSQL", "SQL Server"],
    "PostgreSQL": ["SQL", "MySQL"],
    "MySQL": ["SQL", "PostgreSQL"],
    "Spring Boot": ["Spring"],
    "Spring": ["Spring Boot"],
    "React": ["React Native"],
    "React Native": ["React"],
    "JavaScript": ["TypeScript"],
    "TypeScript": ["JavaScript"],
    "Machine learning": ["Deep learning", "scikit-learn"],
    "Deep learning": ["TensorFlow", "PyTorch"],
    "Git": ["GitHub", "GitLab"],
    "Data visualization": ["Tableau", "Power BI", "Matplotlib"],
    "Teamwork": ["Collaboration"],
    "Collaboration": ["Teamwork"],
}
LOOKUP = {**{s.lower(): s for s in CATEGORIES}, **ALIASES}
# Prefer the longest phrase. Short ambiguous language names require capitalization.
OPTIONS = [
    re.escape(s)
    for s in sorted(LOOKUP, key=len, reverse=True)
    if s not in {"go", "r", "c"}
]
PATTERN = re.compile(r"(?<![\w+#])(?:(?i:" + "|".join(OPTIONS) + r")|Go|R|C)(?![\w+#])")


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def extract_skills(text):
    return {LOOKUP[m[0].lower()] for m in PATTERN.finditer(normalize(text))}


OPTIONAL = re.compile(r"\b(preferred|optional|nice[- ]to[- ]have|bonus|a plus)\b", re.I)
MANDATORY = re.compile(r"\b(required|requirements|must[- ]have|essential)\b", re.I)


def job_skills(job):
    """Recognize explicit optional headings and short clauses, defaulting to requested."""
    requested, extras = set(), set()
    optional_block = False
    for line in job.splitlines():
        heading = line.lower().strip().rstrip(":")
        if heading in {
            "preferred",
            "preferred skills",
            "preferred qualifications",
            "nice to have",
            "optional",
            "bonus",
        }:
            optional_block = True
            continue
        if heading in {
            "requirements",
            "required",
            "required skills",
            "responsibilities",
            "qualifications",
            "minimum qualifications",
            "must have",
        }:
            optional_block = False
            continue
        for clause in re.split(
            r"[;!]|\.(?=\s|$)|(?<=required),|(?<=preferred),|,(?=\s*(?:preferred|optional|nice to have|bonus|required)\b)",
            line,
            flags=re.I,
        ):
            optional = OPTIONAL.search(clause) or (
                optional_block and not MANDATORY.search(clause)
            )
            (extras if optional else requested).update(extract_skills(clause))
    return requested, extras - requested


def compare_skills(resume, job):
    found = extract_skills(resume)
    required, preferred = job_skills(job)
    partial = {}
    for skill in sorted(required - found):
        evidence = sorted(found.intersection(RELATED.get(skill, [])))
        if evidence:
            partial[skill] = ", ".join(evidence)
    detected = {
        group: sorted(s for s in found if CATEGORIES[s] == group) for group in GROUPS
    }
    return dict(
        detected={k: v for k, v in detected.items() if v},
        required=sorted(required),
        preferred=sorted(preferred),
        matching=sorted(required & found),
        partial=partial,
        missing=sorted(required - found - partial.keys()),
        percent=round(100 * len(required & found) / len(required))
        if required
        else None,
    )
