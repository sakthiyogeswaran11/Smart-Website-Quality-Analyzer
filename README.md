# Smart Website Quality Analyzer

College project using Groq AI to analyze website quality.

## Run locally

```powershell
pip install -r requirements.txt
python -m playwright install chromium
python manage.py migrate
python manage.py runserver
```

## Configuration

For local development, Django uses a development-only key automatically. For a
deployed environment, set `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` to a private
random value, and `DJANGO_ALLOWED_HOSTS` to the hostnames serving the app. Never
commit real keys or credentials.

## Optional Groq AI recommendations

The analyzer keeps its existing pages and report layout. When a Groq API key is
configured, the recommendations section also includes up to three AI-generated,
metric-based insights. Without a key, or if the API is unavailable, the existing
rule-based recommendations continue to work.

Set the key in the same PowerShell session used to run Django:

```powershell
$env:GROQ_API_KEY = "your-groq-api-key"
# Optional; defaults to openai/gpt-oss-20b
$env:GROQ_MODEL = "openai/gpt-oss-20b"
python manage.py runserver
```

Only aggregate scores and measurements are sent to Groq. The analyzer does not
send crawled page HTML or URLs. Keep the API key in an environment variable and
do not commit it to the project.

## Free online hosting

The repository includes a Render Blueprint (`render.yaml`) for the free web
service tier. For persistent accounts and analysis history, create a free Neon
Postgres project and copy its pooled connection string. Then create a Blueprint
instance from this GitHub repository in Render and paste that connection string
when Render asks for `DATABASE_URL`. Keep the connection string private.
`GROQ_API_KEY` can be added later in the Render service environment; AI
recommendations use the built-in rules until it is configured.

Render's free web service sleeps after 15 minutes without traffic and can take
about a minute to wake. Its filesystem is temporary, so this deployment stores
database records in Neon rather than local SQLite. Neon Free has usage limits,
including 1 GB storage and 100 compute hours per project per month. These tiers
are suited to demos and student projects, not guaranteed always-on production
hosting.
