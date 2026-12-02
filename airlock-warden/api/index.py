import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from flask import Flask, request, jsonify
import webcore

app = Flask(__name__)

def _wrap(fn):
    try: return jsonify(fn(request.get_json(silent=True) or {}))
    except Exception as e: return jsonify({"error": f"{type(e).__name__}: {e}"}), 400

@app.post("/api/new")
def new(): return _wrap(lambda p: webcore.new_session(p.get("scenario", "normal")))
@app.post("/api/chat")
def chat(): return _wrap(webcore.chat)
@app.post("/api/saboteur")
def sab(): return _wrap(webcore.saboteur)
