#!/usr/bin/env bash
# JungleBuk one-click setup (macOS / Linux)
set -e
echo "JungleBuk installer"
echo "--------------------"

# Check Python
if ! command -v python3 &> /dev/null; then
  echo "Python 3 is required. Install it from python.org and run this again."
  exit 1
fi

# Install dependencies
echo "Installing dependencies..."
python3 -m pip install -q -r requirements.txt

# Optional: check for Ollama
if command -v ollama &> /dev/null; then
  echo "Ollama found. AI features will work."
else
  echo "Ollama not found. AI will use quiet fallback until you install it (ollama.com)."
fi

echo ""
echo "Setup complete."
echo "Run the app with:"
echo "  python3 app.py"
echo ""
echo "Then open http://localhost:5000"
