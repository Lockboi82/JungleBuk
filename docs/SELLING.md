# Selling JungleBuk

![JungleBuk Logo](../public/logo.jpg)

## Pricing
- **Self-hosted license**: $49 one-time  
  Buyer receives the full app after purchase and runs it on their own machine.
- **Hosted**: $19/month  
  You host a multi-user instance. Buyer gets an account; no setup required.

## What is ready
- User accounts and login
- SQLite with per-user isolation
- Local LLM enrichment and follow-up drafting
- Model switcher
- CSV export and full JSON backup/restore
- License key activation
- Stripe webhook (optional; Gumroad is the current checkout)
- Docker packaging
- Landing page with both pricing options and Gumroad links
- Branded email templates for welcome and license delivery

## Delivery
- **Do not** give away the full app for free.
- The GitHub repo is a **demo / evaluation version only**.
- After a self-hosted purchase, deliver the full app zip privately (email or Gumroad file delivery).
- For hosted, create an account for the buyer on your deployed instance.

## Setup guide for self-hosted buyers (send after purchase)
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

The product is ready for paid sales only. No free full version.
