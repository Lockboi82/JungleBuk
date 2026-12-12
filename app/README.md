# JungleBuk App

Quiet client dashboard with local AI.

## Quick start
```bash
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000 and create an account.

## With Docker
From the parent folder:
```bash
docker-compose up --build
```

## Requirements
- Ollama running locally for AI features
- Default model: qwen2.5:7b (change via UI or OLLAMA_MODEL)

## Features
- Accounts and per-user data (SQLite)
- Records with AI enrichment
- Follow-up queue with AI drafting
- Model switcher
- CSV export
