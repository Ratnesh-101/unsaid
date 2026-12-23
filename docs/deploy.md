# Deploy to Render's free web service

Checked against Render's documentation on 2026-12-24 (render.com/docs/free, /docker, /web-services, /health-checks, /configure-environment-variables). Check them again before relying on this.

1. Sign in at render.com and connect your GitHub account.
2. New, Web Service, Git Provider tab, choose your `unsaid` repository and the branch to deploy.
3. Language: **Docker**. Instance type: **Free**. Leave Docker Command empty.
4. Leave environment variables empty: the app then runs with no key (samples, and the pattern reader for pasted text).
5. Under Settings, Health Checks, set the path to `/api/samples`.
6. Create the service. When it is live, open the address Render shows and confirm one sample end to end.

Optional model reading: Environment, Add variable, `GEMINI_API_KEY`, then "Save, rebuild, and deploy". Never put the key in the repository. A public address lets anyone spend your model quota; `UNSAID_RATE_LIMIT` (default 30 requests a minute per address) slows that but does not stop it, because the address comes from a header a visitor can forge.

Limits of the free instance: it sleeps after 15 minutes without traffic and takes about a minute to wake, so open it yourself shortly before judging; 750 instance hours a month; no persistent disk (the app needs none).
