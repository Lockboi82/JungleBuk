# JungleBuk

![JungleBuk Logo](public/logo.jpg)

Quiet client dashboard for solo professionals.  
Local AI enrichment, follow-up drafting, and cash visibility — data stays on your machine.

## Structure
- `public/` — Landing page (deployed on Vercel)
- `app/` — Flask application (self-hosted)
- `docker-compose.yml` — Run the full app with Docker
- `docs/` — Setup notes and guides

## Run the app locally

### With Docker
```bash
docker-compose up --build
```
Open http://localhost:5000

### Without Docker
```bash
cd app
pip install -r requirements.txt
python app.py
```

## Requirements
- Ollama running locally for AI features
- Default model: `qwen2.5:7b` (change via the UI or `OLLAMA_MODEL`)

## Landing page
The marketing site lives in `/public`.  
Deployed automatically via Vercel when this repo is connected.
