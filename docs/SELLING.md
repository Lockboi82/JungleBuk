# Selling JungleBuk

## Pricing
- **Self-hosted license**: $49 one-time  
  Buyer downloads the app and runs it on their own machine with their own Ollama.
- **Hosted**: $19/month  
  You host a multi-user instance. Buyer gets an account; no setup required.

## What is ready
- User accounts and login
- SQLite with per-user isolation
- Local LLM enrichment and follow-up drafting
- Model switcher
- CSV export and full JSON backup/restore
- License key activation
- Stripe webhook for automatic key delivery
- Docker packaging
- Landing page with both pricing options

## How to sell
1. Create two Stripe Payment Links:
   - One-time $49 for self-hosted
   - Recurring $19/month for hosted
2. Replace the two placeholder URLs in `public/index.html`.
3. After a self-hosted purchase, deliver the app (GitHub zip or the completed zip) and point them to the install scripts.
4. For hosted, create an account for the buyer on your deployed instance.

## Setup guide for self-hosted buyers
```bash
# 1. Install Ollama and pull a model
ollama pull qwen2.5:7b

# 2. Run with Docker
docker-compose up --build

# or without Docker
cd app
./install.sh   # or install.bat on Windows
python app.py
```
Open http://localhost:5000, create an account, and start adding records.

The product is ready for both one-time and monthly sales.
