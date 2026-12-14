# AI Resume Analyzer

Compare an English resume with a job posting, see where the text matches, and decide what to edit before applying. The app runs its NLP pipeline locally in Python. It needs no paid API key, external AI service or model download.

**Live demo** · No public deployment has been verified yet. [Run locally](#run-locally) and open [the sample analysis](http://127.0.0.1:5000/sample) without creating an account.

[Sample resume](docs/resume.pdf) · [Job posting](docs/job.txt) · [Generated PDF report](docs/report.pdf) · [Deploy on Render](#deploy-on-render)

![AI Resume Analyzer landing page](docs/landing.png)

## Try a two-minute demo

1. Open **View sample report** and expand **View sample inputs**. The fictional resume and posting go through the same analyzer as real uploads.
2. Create an account. Choose **New analysis**, upload [resume.pdf](docs/resume.pdf), enter **Python Developer** and paste [the job description](docs/job.txt).
3. Inspect the score breakdown. In this example, eight of nine requested skills match. Docker is missing. The project and internship provide evidence even without a formal Experience section.
4. Download the report and open **History**. To show how the posting changes the result, run a second analysis with a different description. Delete either entry independently.

### Screenshots

These captures show the running application with fictional data. The report PDF above was downloaded from the same workflow.

| Resume upload | Analysis results |
| --- | --- |
| ![Upload a resume and enter a target job](docs/upload.png) | ![Compatibility score, component points, skills and next steps](docs/results.png) |

## Features

- Register, sign in, log out, edit your name and change your password. Changing a password invalidates other sessions.
- Drag, browse or replace one PDF or DOCX up to 5 MiB. The parser checks content and handles corrupt, encrypted, empty and image-only files.
- Choose Software Developer, Java Developer, Python Developer, Data Analyst, Data Scientist, Machine Learning Engineer, Web Developer, Full Stack Developer or AI/ML Engineer. Custom job titles work too. The title labels the analysis. The job description supplies the requirements.
- Compare programming languages, frameworks, databases, tools, soft skills and domain knowledge. Distinguish exact matches, aliases, related skills, explicitly preferred skills and gaps.
- Check keyword frequencies, nine resume sections and four readability signals. Review critical, recommended and optional changes, including rewrite prompts for weak bullets. Replace bracketed text only with facts you can support.
- Track recent, average and best scores. Reopen, export or delete your own reports.

## How the score works

The score estimates textual compatibility on a 0–100 scale. It cannot predict an employer’s screening decision or guarantee an interview.

| Component | Points | Calculation |
| --- | ---: | --- |
| Skills match | 35 | Fraction of distinct requested skills found using whole phrases and aliases. Related skills are shown for review and receive no exact-match credit. |
| Keyword coverage | 25 | Fraction of up to 20 ranked job terms present in the resume, counted once each. |
| Relevant work and projects | 15 | Cosine similarity of binary TF-IDF vectors for the posting and the combined Experience, Internships and Projects text. |
| Core sections | 15 | Equal shares for contact, summary, education, skills and the strongest of experience, internships or projects. Complete earns full credit, incomplete earns half. |
| Readability | 10 | Share of checks passed for text quantity and legibility, scannable lines, distinct and consistent headings, and bullets or quantified outcomes. |

Each component is rounded to whole points and the points are added. If no requested skills are recognized, keywords carry 60 points and the skill percentage is unavailable. Certifications and achievements are checked separately without penalizing students who do not have them.

The vectorizer fits the posting and nine short role descriptions as an IDF reference corpus. Only terms from the actual posting can become target keywords. A second mention in the posting doubles a term’s ranking weight. Resume frequency is displayed, but repeating a term earns no extra keyword or similarity points. For example, JavaScript does not match Java, Postgres matches PostgreSQL, and PostgreSQL alone is only partial evidence for SQL. Explicit optional cues such as “preferred” exclude those skills from the required-skills denominator. They can still appear in the full posting’s keyword and relevance checks.

## Architecture and stack

| Module | Responsibility |
| --- | --- |
| [app.py](app.py), [routes.py](routes.py) | Flask app factory, Flask-Login sessions, CSRF protection, validation, throttling, health check and request handling |
| [models.py](models.py) | Flask-SQLAlchemy users and analysis snapshots, Werkzeug password hashing, SQLite locally and PostgreSQL through psycopg in production |
| [resume_parser.py](resume_parser.py) | A short-lived parsing process using pdfplumber and python-docx, including Word tables and common headers |
| [skill_extractor.py](skill_extractor.py) | Skill dictionary, aliases, related terms, optional cues and reference descriptions |
| [analyzer.py](analyzer.py), [review.py](review.py) | scikit-learn TF-IDF and cosine similarity, section heuristics, scoring and recommendations |
| [report.py](report.py) | ReportLab PDF generated on demand from the saved result |
| [templates](templates), [static](static) | Server-rendered Jinja HTML, responsive CSS and vanilla JavaScript. Bundled [Inter](static/Inter-LICENSE.txt) and [Lucide](static/Lucide-LICENSE.txt) |

The server reads the uploaded file, analyzes the extracted text, then discards the document. It saves the filename, job title, UTC timestamp, score and structured results under the signed-in user. These can include job keywords and a short excerpt for rewriting. The full resume and job description are not archived. Deleting an analysis removes its database row. Reports, results and deletion queries always include the current user ID.

## Run locally

Use Python 3.12 and Git. From a terminal on macOS or Linux, run the following commands.

```bash
git clone https://github.com/Gani077/AI-Resume-Analyzer.git
cd AI-Resume-Analyzer
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

On Windows PowerShell, create the environment with `py -3.12 -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. Then run the same pip and app commands.

Open [localhost on port 5000](http://127.0.0.1:5000). The first local launch creates the tables in `instance/resume.sqlite3`. No environment variables are required for local SQLite. A temporary signing key changes at restart unless you set one.

### Environment variables

Set these in the shell or hosting dashboard. Never commit secret values.

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | Set to `production` behind an HTTPS proxy. Render also sets `RENDER=true`. |
| `SECRET_KEY` | Required in production. Generate a stable random secret with `python -c "import secrets; print(secrets.token_hex(32))"` or use Render’s generated value. |
| `DATABASE_URL` | Production requires a PostgreSQL connection string. Local default is SQLite. |
| `PORT` | Defaults to 5000 for local Flask. Render supplies the Gunicorn port. |
| `OPENBLAS_NUM_THREADS` | Set to 1 on small instances to limit numerical library threads. |

### Using the Neon CLI locally

Use a Python 3.12 virtual environment with `python -m pip install -r requirements-dev.txt` and a current Node.js LTS release. Run these commands in the repository root with the virtual environment active. Substitute your existing Neon identifiers and confirm the intended branch before deployment.

```bash
npm i -g neon@latest
neon login
neon init -y --org-id YOUR_ORG_ID --project-id YOUR_PROJECT_ID --branch production --services postgres
neon deploy
npm run build
npm run verify:neon
npm start
```

If global installation fails, use `npx neon@latest` instead of `neon`. Complete browser sign-in when prompted. Neon supplies the database. The Flask web server still runs separately. Use the pooled application URL with SSL enabled. Flask reads `DATABASE_URL` from the process environment first, then `.env.local`, then `.env`. Keep these files private. A local deployment does not copy the URL to Render.

`npm run build` compiles the Python modules and runs isolated tests. `npm run verify:neon` requires a Neon host and SSL, creates missing application tables, writes and reads a fictional user and report within one transaction, rolls back the test data, and checks Flask’s health endpoint. Open the app and try the sample workflow above after starting it.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
```

Tests use isolated SQLite databases and generated documents. They exercise authentication, CSRF, password rotation, isolation between accounts, extraction, invalid files, scoring, recommendations, report content and deletion. For browser verification, follow the demo above, repeat with DOCX, then sign out and check that protected URLs redirect to login.

## Deploy on Render

The [Blueprint](render.yaml) creates **one Free web service**. Use [Neon Free](https://neon.com/pricing) for persistent PostgreSQL. Render's own free databases expire after 30 days. No paid database, disk or worker is requested by this Blueprint.

1. Sign in to [Neon](https://console.neon.tech/). Create a project on the **Free** plan, preferably in Oregon to match the web service. Choose **Connect** and copy the PostgreSQL connection string, including its SSL parameters. Copy only the URL starting with `postgresql://`. Keep the password private.
2. Close any old Render setup showing a database or a price. In the [Render dashboard](https://dashboard.render.com/) select **New → Blueprint**, connect **Gani077/AI-Resume-Analyzer** on **main**, and use the root `render.yaml`. Name the Blueprint `ai-resume-analyzer`.
3. Paste the Neon URL into **DATABASE_URL** when prompted. Render generates **SECRET_KEY**. Confirm that the only planned resource is a **Free** web service and the estimated charge is **$0** before applying. Stop if a card or paid plan is required.
4. Wait for startup, then open **/health** on the assigned HTTPS domain. Expect HTTP 200 and `{"status":"healthy"}`. Register, analyze the sample, download the PDF and confirm history persists after a restart. Add the public link above only after verification.

**Existing Blueprint?** Render prompts for `sync: false` secrets only during initial creation. For an existing service, set `DATABASE_URL` manually in **Environment** before redeploying. Switching databases does not migrate records or cancel an existing paid subscription. Check Billing and back up any existing data first.

**If Blueprint setup requests payment**, cancel it. An alternative is **New → Web Service** with the same repository and **Free** instance. Select Python, use the build and start commands in [render.yaml](render.yaml), copy its fixed environment values, generate a random `SECRET_KEY`, set the private Neon `DATABASE_URL`, and set the health path to `/health`. If Render still requires card verification, stop and contact [Render support](https://render.com/contact). Never publish a database URL in GitHub, screenshots or chat.

[Render Free](https://render.com/docs/free) can sleep after 15 idle minutes. Open the app early before interviews. Both providers enforce usage quotas. Stay on free plans without payment methods to avoid paid overages. The app discards uploads and generates reports on demand, so it needs no persistent disk.

Startup runs `python -m flask --app app init-db`, then Gunicorn with one worker and two threads. Initialization preserves existing rows. Use versioned migrations before changing an existing schema.

Production requires HTTPS and trusts one forwarding proxy for the scheme. It uses Secure, HttpOnly, SameSite=Lax session cookies, CSRF tokens and process-local request limits. The upload parser enforces a 12-page PDF cap, DOCX expansion checks, a 100,000-character limit, a timeout and additional Linux resource limits. The rate limits reset at restart and would need shared storage for multiple workers.

### Limitations and next steps

- English headings and curated phrases can miss unusual layouts, ambiguous requirements and specialized terminology. Formatting checks inspect extracted text. Scans require OCR before upload.
- Proofreading covers a short typo list and repeated words. A future version could add a broader grammar checker and evaluate scoring against human-reviewed examples.
- Email verification and password recovery require a mail provider and expiring tokens. Neither is enabled. Authenticated password changes already use the shared password hashing and session invalidation method.

## Author

[Ganesh (SVSG)](https://github.com/Gani077)
