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
