# Selling JungleBuk

## What is now ready
- User accounts and login (email + password, hashed)
- SQLite database with per-user isolation
- Local LLM enrichment and follow-up drafting
- Model switcher that re-enriches the latest record
- CSV export
- Docker packaging
- Simple landing page with checkout placeholder

## How to sell the self-hosted license
1. Host the landing page (the `landing/index.html` file) anywhere.
2. Create a real payment link (Stripe Payment Link, Lemon Squeezy, or Gumroad).
3. Replace the placeholder URL in the landing page.
4. After payment, deliver:
   - The `app/` folder (or a zip)
   - The short setup guide below
5. Buyer runs it on their own machine with their own Ollama.

## Setup guide for buyers
```bash
# 1. Install Ollama and pull a model
ollama pull qwen2.5:7b

# 2. Run with Docker
docker-compose up --build

# or without Docker
cd app
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000, create an account, and start adding records.

## Pricing (matches earlier model)
- Self-hosted license: $49 one-time
- Optional hosted tier later: $19/month

## Still manual (acceptable for first sales)
- You fulfill the download yourself after payment
- Support is email
- No automatic license key yet (add later if volume grows)

The product is now complete enough to take the first payments as a self-hosted tool.
