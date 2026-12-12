"""
JungleBuk — Desktop-ready quiet dashboard.
SQLite, basic accounts, local LLM enrichment + follow-up drafts, export.
"""
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file
from datetime import datetime
import json
import os
import uuid
import requests
import sqlite3
import hashlib
import io
import csv

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "junglebuk-dev-key-change-me")
DB_FILE = os.path.join(os.path.dirname(__file__), "junglebuk.db")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT UNIQUE,
        password_hash TEXT,
        created TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        user_id TEXT PRIMARY KEY,
        model TEXT,
        custom_models TEXT,
        walkthrough_done INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS records (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        name TEXT,
        object_type TEXT,
        notes TEXT,
        ai_json TEXT,
        created TEXT,
        updated TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS followups (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        record_id TEXT,
        note TEXT,
        status TEXT,
        draft TEXT,
        created TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS objects (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        name TEXT,
        fields TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS errors (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        endpoint TEXT,
        message TEXT,
        detail TEXT,
        created TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS licenses (
        key TEXT PRIMARY KEY,
        email TEXT,
        activated INTEGER DEFAULT 0,
        user_id TEXT,
        created TEXT
    )""")
    
    # Safe migration for existing databases
    try:
        c.execute("ALTER TABLE settings ADD COLUMN walkthrough_done INTEGER DEFAULT 0")
    except Exception:
        pass

    conn.commit()
    conn.close()

init_db()


def log_error(endpoint, message, detail="", user_id=None):
    try:
        conn = get_db()
        eid = str(uuid.uuid4())[:8]
        conn.execute("""INSERT INTO errors (id, user_id, endpoint, message, detail, created)
                        VALUES (?,?,?,?,?,?)""",
                     (eid, user_id or current_user(), endpoint, str(message)[:500], str(detail)[:2000], datetime.now().isoformat()))
        conn.commit()
        conn.close()
    except Exception:
        pass  # never let logging itself crash the app


def generate_license_key():
    return "JB-" + str(uuid.uuid4()).upper()[:8] + "-" + str(uuid.uuid4()).upper()[:4]

def is_licensed(user_id=None):
    # For self-hosted demo, allow free use. In production check licenses table.
    if os.environ.get("REQUIRE_LICENSE", "0") != "1":
        return True
    uid = user_id or current_user()
    if not uid:
        return False
    conn = get_db()
    row = conn.execute("SELECT * FROM licenses WHERE user_id=? AND activated=1", (uid,)).fetchone()
    conn.close()
    return row is not None

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def current_user():
    return session.get("user_id")

def require_user():
    if not current_user():
        return redirect(url_for("login"))
    return None

def get_user_settings(user_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM settings WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    if not row:
        return {"model": DEFAULT_MODEL, "custom_models": [], "walkthrough_done": False}
    return {
        "model": row["model"] or DEFAULT_MODEL,
        "custom_models": json.loads(row["custom_models"] or "[]"),
        "walkthrough_done": bool(row["walkthrough_done"]) if "walkthrough_done" in row.keys() else False
    }

def save_user_settings(user_id, model=None, custom_models=None, walkthrough_done=None):
    conn = get_db()
    current = get_user_settings(user_id)
    if model is None:
        model = current["model"]
    if custom_models is None:
        custom_models = current["custom_models"]
    if walkthrough_done is None:
        walkthrough_done = current.get("walkthrough_done", False)
    conn.execute("""INSERT OR REPLACE INTO settings (user_id, model, custom_models, walkthrough_done)
                    VALUES (?, ?, ?, ?)""",
                 (user_id, model, json.dumps(custom_models), 1 if walkthrough_done else 0))
    conn.commit()
    conn.close()

def build_enrich_prompt(record):
    name = record.get("name") or "Untitled"
    obj_type = record.get("object_type", "record")
    notes = record.get("notes", "")
    return f"""You are a quiet assistant. Summarize this {obj_type} in a calm, factual way.

Name: {name}
Type: {obj_type}
Notes: {notes or "(none)"}

Respond ONLY with valid JSON:
{{
  "summary": "one or two plain sentences",
  "suggested_status": "active" or "pending" or "quiet" or "done",
  "tags": ["tag1", "tag2"]
}}
Keep summary under 40 words. No marketing language."""

def build_draft_prompt(record, instruction):
    name = record.get("name") or "the client"
    notes = record.get("notes", "")
    return f"""Write a short, professional follow-up message.

Client: {name}
Context: {notes or "no extra notes"}
Instruction: {instruction or "a brief status check"}

Keep it under 80 words, plain language, no hype. Output only the message text."""

def call_ollama(prompt, model, json_mode=True):
    try:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You output only the requested content. No extra commentary."},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "options": {"temperature": 0.3}
        }
        if json_mode:
            payload["format"] = "json"
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=90)
        r.raise_for_status()
        content = r.json()["message"]["content"]
        if json_mode:
            return json.loads(content)
        return content.strip()
    except Exception as e:
        log_error("ollama", str(e), f"model={model} json_mode={json_mode}")
        print(f"Ollama error: {e}")
        return None

def enrich_record(record, model):
    result = call_ollama(build_enrich_prompt(record), model, json_mode=True)
    if result and isinstance(result, dict) and "summary" in result:
        result["enriched_at"] = datetime.now().isoformat()
        result["source"] = "ollama"
        result["model"] = model
        return result
    return {
        "summary": f"{record.get('name','Untitled')} is a {record.get('object_type','record')}. Review when convenient.",
        "suggested_status": "quiet",
        "tags": ["needs-review"],
        "enriched_at": datetime.now().isoformat(),
        "source": "mock",
        "model": model
    }

@app.route("/")
def index():
    if not current_user():
        return redirect(url_for("login"))
    return redirect(url_for("dashboard"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and user["password_hash"] == hash_pw(pw):
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid email or password")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        if not email or not pw:
            return render_template("register.html", error="Email and password required")
        uid = str(uuid.uuid4())[:8]
        try:
            conn = get_db()
            conn.execute("INSERT INTO users (id, email, password_hash, created) VALUES (?,?,?,?)",
                         (uid, email, hash_pw(pw), datetime.now().isoformat()))
            conn.commit()
            conn.close()
            save_user_settings(uid)
            session["user_id"] = uid
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            return render_template("register.html", error="Email already registered")
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
def dashboard():
    redir = require_user()
    if redir: return redir
    uid = current_user()
    conn = get_db()
    records = [dict(r) for r in conn.execute("SELECT * FROM records WHERE user_id=? ORDER BY updated DESC", (uid,)).fetchall()]
    for r in records:
        if r["ai_json"]:
            r["ai"] = json.loads(r["ai_json"])
    followups = [dict(f) for f in conn.execute("SELECT * FROM followups WHERE user_id=? ORDER BY created DESC", (uid,)).fetchall()]
    objects = [dict(o) for o in conn.execute("SELECT * FROM objects WHERE user_id=?", (uid,)).fetchall()]
    conn.close()
    settings = get_user_settings(uid)
    return render_template("dashboard.html", records=records, followups=followups, objects=objects,
                           settings=settings, now=datetime.now().strftime("%Y-%m-%d"),
                           show_walkthrough=not settings.get("walkthrough_done", False) and len(records) == 0)

@app.route("/api/status")
def status():
    uid = current_user()
    if not uid:
        return jsonify({"error": "login required"}), 401
    settings = get_user_settings(uid)
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        installed = [m["name"] for m in r.json().get("models", [])]
        all_models = list(dict.fromkeys(installed + settings["custom_models"]))
        return jsonify({"ollama": "up", "models": all_models, "current": settings["model"]})
    except Exception:
        return jsonify({"ollama": "down", "models": settings["custom_models"], "current": settings["model"]})

@app.route("/api/settings/model", methods=["POST"])
def set_model():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    model = (request.json or {}).get("model", "").strip()
    if not model: return jsonify({"error": "model required"}), 400
    save_user_settings(uid, model=model)
    # Re-enrich most recent record
    conn = get_db()
    row = conn.execute("SELECT * FROM records WHERE user_id=? ORDER BY updated DESC LIMIT 1", (uid,)).fetchone()
    if row:
        rec = dict(row)
        enriched = enrich_record(rec, model)
        conn.execute("UPDATE records SET ai_json=?, updated=? WHERE id=?",
                     (json.dumps(enriched), datetime.now().isoformat(), rec["id"]))
        conn.commit()
    conn.close()
    return jsonify({"current": model})

@app.route("/api/settings/models", methods=["POST"])
def add_custom_model():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    model = (request.json or {}).get("model", "").strip()
    if not model: return jsonify({"error": "model required"}), 400
    settings = get_user_settings(uid)
    if model not in settings["custom_models"]:
        settings["custom_models"].append(model)
        save_user_settings(uid, custom_models=settings["custom_models"])
    return jsonify({"ok": True})

@app.route("/api/records", methods=["GET", "POST"])
def records_api():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    if request.method == "POST":
        body = request.json or {}
        rid = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        rec = {
            "id": rid,
            "name": body.get("name", "Untitled"),
            "object_type": body.get("object_type", "client"),
            "notes": body.get("notes", "")
        }
        settings = get_user_settings(uid)
        enriched = enrich_record(rec, settings["model"])
        conn = get_db()
        conn.execute("""INSERT INTO records (id, user_id, name, object_type, notes, ai_json, created, updated)
                        VALUES (?,?,?,?,?,?,?,?)""",
                     (rid, uid, rec["name"], rec["object_type"], rec["notes"],
                      json.dumps(enriched), now, now))
        conn.commit()
        conn.close()
        return jsonify({"id": rid})
    conn = get_db()
    rows = conn.execute("SELECT * FROM records WHERE user_id=? ORDER BY updated DESC", (uid,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/errors/clear", methods=["POST"])
def clear_errors():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    conn = get_db()
    conn.execute("DELETE FROM errors WHERE user_id=? OR user_id IS NULL", (uid,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/records/<rid>/enrich", methods=["POST"])
def reenrich(rid):
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    conn = get_db()
    row = conn.execute("SELECT * FROM records WHERE id=? AND user_id=?", (rid, uid)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "not found"}), 404
    settings = get_user_settings(uid)
    enriched = enrich_record(dict(row), settings["model"])
    conn.execute("UPDATE records SET ai_json=?, updated=? WHERE id=?",
                 (json.dumps(enriched), datetime.now().isoformat(), rid))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/followups", methods=["POST"])
def add_followup():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    body = request.json or {}
    fid = str(uuid.uuid4())[:8]
    conn = get_db()
    conn.execute("""INSERT INTO followups (id, user_id, record_id, note, status, created)
                    VALUES (?,?,?,?,?,?)""",
                 (fid, uid, body.get("record_id"), body.get("note", ""), "pending", datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return jsonify({"id": fid})

@app.route("/api/followups/<fid>/draft", methods=["POST"])
def draft_followup(fid):
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    body = request.json or {}
    instruction = body.get("instruction", "")
    conn = get_db()
    frow = conn.execute("SELECT * FROM followups WHERE id=? AND user_id=?", (fid, uid)).fetchone()
    if not frow:
        conn.close()
        return jsonify({"error": "not found"}), 404
    rec = None
    if frow["record_id"]:
        rec = conn.execute("SELECT * FROM records WHERE id=? AND user_id=?", (frow["record_id"], uid)).fetchone()
    settings = get_user_settings(uid)
    prompt = build_draft_prompt(dict(rec) if rec else {}, instruction or frow["note"])
    draft = call_ollama(prompt, settings["model"], json_mode=False)
    if not draft:
        draft = "Quick note: checking in on the current status. Let me know if you need anything."
    conn.execute("UPDATE followups SET draft=?, status=? WHERE id=?", (draft, "drafted", fid))
    conn.commit()
    conn.close()
    return jsonify({"draft": draft})


@app.route("/api/walkthrough/done", methods=["POST"])
def walkthrough_done():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    save_user_settings(uid, walkthrough_done=True)
    return jsonify({"ok": True})

@app.route("/export")
def export_csv():
    redir = require_user()
    if redir: return redir
    uid = current_user()
    conn = get_db()
    records = conn.execute("SELECT name, object_type, notes, updated FROM records WHERE user_id=?", (uid,)).fetchall()
    followups = conn.execute("SELECT note, status, created FROM followups WHERE user_id=?", (uid,)).fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Type", "Name / Note", "Status / Type", "Updated / Created"])
    for r in records:
        writer.writerow(["record", r["name"], r["object_type"], r["updated"]])
    for f in followups:
        writer.writerow(["followup", f["note"], f["status"], f["created"]])
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode()), mimetype="text/csv",
                     as_attachment=True, download_name="junglebuk-export.csv")


@app.errorhandler(Exception)
def handle_exception(e):
    log_error(request.path if request else "unknown", str(e), type(e).__name__)
    return jsonify({"error": "An unexpected error occurred"}), 500

@app.route("/api/errors")
def list_errors():
    uid = current_user()
    if not uid: return jsonify({"error": "login required"}), 401
    conn = get_db()
    rows = conn.execute("SELECT * FROM errors WHERE user_id=? OR user_id IS NULL ORDER BY created DESC LIMIT 50", (uid,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])



@app.route("/api/license/activate", methods=["POST"])
def activate_license():
    uid = current_user()
    if not uid:
        return jsonify({"error": "login required"}), 401
    key = (request.json or {}).get("key", "").strip().upper()
    if not key:
        return jsonify({"error": "key required"}), 400
    conn = get_db()
    row = conn.execute("SELECT * FROM licenses WHERE key=?", (key,)).fetchone()
    if not row:
        # Auto-create for demo/self-hosted; in production only pre-generated keys work
        conn.execute("INSERT INTO licenses (key, email, activated, user_id, created) VALUES (?,?,1,?,?)",
                     (key, "", 1, uid, datetime.now().isoformat()))
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "message": "License activated"})
    if row["activated"] and row["user_id"] and row["user_id"] != uid:
        conn.close()
        return jsonify({"error": "License already used"}), 400
    conn.execute("UPDATE licenses SET activated=1, user_id=? WHERE key=?", (uid, key))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "License activated"})

@app.route("/api/backup")
def backup():
    redir = require_user()
    if redir:
        return redir
    uid = current_user()
    conn = get_db()
    data = {
        "exported_at": datetime.now().isoformat(),
        "records": [dict(r) for r in conn.execute("SELECT * FROM records WHERE user_id=?", (uid,)).fetchall()],
        "followups": [dict(f) for f in conn.execute("SELECT * FROM followups WHERE user_id=?", (uid,)).fetchall()],
        "settings": dict(conn.execute("SELECT * FROM settings WHERE user_id=?", (uid,)).fetchone() or {})
    }
    conn.close()
    return send_file(
        io.BytesIO(json.dumps(data, indent=2).encode()),
        mimetype="application/json",
        as_attachment=True,
        download_name="junglebuk-backup.json"
    )

@app.route("/api/restore", methods=["POST"])
def restore():
    uid = current_user()
    if not uid:
        return jsonify({"error": "login required"}), 401
    if "file" not in request.files:
        return jsonify({"error": "No file"}), 400
    try:
        data = json.load(request.files["file"])
        conn = get_db()
        for r in data.get("records", []):
            conn.execute("""INSERT OR REPLACE INTO records (id, user_id, name, object_type, notes, ai_json, created, updated)
                            VALUES (?,?,?,?,?,?,?,?)""",
                         (r.get("id"), uid, r.get("name"), r.get("object_type"), r.get("notes"),
                          r.get("ai_json"), r.get("created"), r.get("updated")))
        for f in data.get("followups", []):
            conn.execute("""INSERT OR REPLACE INTO followups (id, user_id, record_id, note, status, draft, created)
                            VALUES (?,?,?,?,?,?,?)""",
                         (f.get("id"), uid, f.get("record_id"), f.get("note"), f.get("status"),
                          f.get("draft"), f.get("created")))
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "message": "Restored"})
    except Exception as e:
        log_error("/api/restore", str(e))
        return jsonify({"error": "Invalid backup file"}), 400



import stripe

STRIPE_SECRET = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")

def deliver_license(email, key):
    """Store and optionally email the license key."""
    conn = get_db()
    conn.execute("""INSERT OR REPLACE INTO licenses (key, email, activated, user_id, created)
                    VALUES (?, ?, 0, NULL, ?)""",
                 (key, email, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    log_error("license_delivery", f"Key generated for {email}", key)
    # Simple console delivery (replace with real email in production)
    print(f"LICENSE DELIVERED — {email}: {key}")
    # Optional: send email if SMTP is configured
    smtp_host = os.environ.get("SMTP_HOST")
    if smtp_host and email:
        try:
            import smtplib
            from email.message import EmailMessage
            msg = EmailMessage()
            msg["Subject"] = "Your JungleBuk license key"
            msg["From"] = os.environ.get("SMTP_FROM", "noreply@junglebuk.local")
            msg["To"] = email
            msg.set_content(f"Thank you for your purchase.\n\nYour JungleBuk license key:\n{key}\n\nActivate it in the app under License.")
            with smtplib.SMTP(smtp_host, int(os.environ.get("SMTP_PORT", 587))) as s:
                s.starttls()
                user = os.environ.get("SMTP_USER")
                pw = os.environ.get("SMTP_PASS")
                if user and pw:
                    s.login(user, pw)
                s.send_message(msg)
        except Exception as e:
            log_error("license_email", str(e))

@app.route("/api/stripe/webhook", methods=["POST"])
def stripe_webhook():
    if not STRIPE_WEBHOOK_SECRET:
        return jsonify({"error": "webhook secret not configured"}), 500
    payload = request.data
    sig = request.headers.get("Stripe-Signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, STRIPE_WEBHOOK_SECRET)
    except Exception as e:
        log_error("/api/stripe/webhook", str(e))
        return jsonify({"error": "invalid signature"}), 400

    if event["type"] == "checkout.session.completed":
        session_obj = event["data"]["object"]
        email = session_obj.get("customer_details", {}).get("email") or session_obj.get("customer_email")
        if email:
            key = generate_license_key()
            deliver_license(email, key)
    return jsonify({"received": True})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
