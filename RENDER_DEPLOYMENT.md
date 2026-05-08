# Render Deployment

This app is ready to deploy as a Render web service.

## Blueprint deploy

1. Push this repository to GitHub, GitLab, or Bitbucket.
2. In Render, choose **New > Blueprint**.
3. Connect this repo and deploy the root `render.yaml`.
4. Add `GEMINI_API_KEY` when Render asks for the secret value.

## Manual web service deploy

Use these settings if you create **New > Web Service** instead:

- Runtime: `Python 3`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn --bind 0.0.0.0:${PORT:-10000} app:app`
- Health Check Path: `/health`
- Environment Variables:
  - `PYTHON_VERSION=3.14.3`
  - `GEMINI_MODEL=gemini-2.5-flash`
  - `GEMINI_API_KEY=<your key>`
