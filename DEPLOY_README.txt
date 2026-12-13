AUTOCARE - REMINDER EDITION | DEPLOYMENT PACKAGE

This package is prepared for a Render Flask Web Service.

IMPORTANT DATABASE LIMITATION
This app currently uses SQLite stored in autocare.db. Render Free web services have an ephemeral filesystem; user accounts, vehicles, expenses, and reminders stored in SQLite can be lost when the service restarts, redeploys, or spins down. Do not use this free deployment for important/long-term personal records. A persistent database setup is required before treating it as a production service.

DEPLOY
1. Create a GitHub repository named AutoCare.
2. Upload the CONTENTS of this folder to the repository root (app.py, templates/, static/, requirements.txt, render.yaml, etc.).
3. Sign in to Render and connect GitHub.
4. Choose New > Blueprint and select the AutoCare repository, or choose New > Web Service and set:
   Build command: pip install -r requirements.txt
   Start command: gunicorn app:app
   Health check path: /api/health
5. Deploy. Render assigns a public https://...onrender.com address after a successful build.

The reminder implementation is browser-based: keep the AutoCare tab open and the device awake for reliable in-page alarm playback. Background alerts when the page is closed are not guaranteed by this version.
