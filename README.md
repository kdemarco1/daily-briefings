# SIGNAL | Daily Intelligence (No API Key)

A free GitHub Pages dashboard with three independent source-feed digests: Space, Technology, and World Events. No API key, paid model, or backend server is required. GitHub Actions fetches RSS/Atom feeds and writes `data/latest.json` each day.

## Setup

1. Create a public GitHub repository, for example `signal-intelligence`.
2. Upload the **contents** of this folder to the repository root, including `.github/workflows/daily.yml` and `.nojekyll`. If browser upload misses the hidden `.github` folder, use Git or create the workflow file manually in GitHub.
3. Go to **Settings > Pages > Build and deployment** and choose **GitHub Actions**.
4. Go to **Actions > Generate and publish daily briefings > Run workflow** to publish the first digest.
5. Open the URL shown in the Pages deployment, usually `https://YOUR-USERNAME.github.io/signal-intelligence/`.

The scheduled workflow runs daily at **13:20 UTC** (6:20 AM MST / 7:20 AM MDT). GitHub schedules can be delayed or skipped.

## Honest limitations

This edition **does not produce AI-written intelligence analysis**. It displays recent RSS/Atom source titles and excerpts, with direct links and timestamps. All entries are labeled **Preliminary**, and the significance field explicitly says it has not been independently assessed. There is no invented analysis, independent corroboration, link destination verification, or full-article reading. Feeds can fail or change; their URLs in `feeds.json` are starter examples, not confirmed live endpoints. News coverage is incomplete and cannot guarantee 3–7 significant stories or the 5–8 minute research format. If no eligible items appear, the dashboard reports that instead of fabricating content.

Customize feeds in `feeds.json`, appearance in `style.css`, and schedule in `.github/workflows/daily.yml`. To preview locally, run `python -m http.server 8000` and open `http://localhost:8000`. The first digest appears after the workflow runs successfully.
