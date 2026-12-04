"""Diagnose the connection to Gemini. Prints no secrets.
Run from mvp/backend with the venv active:  python check_gemini.py"""
import json
import os
import socket
import ssl
import time
import urllib.error
import urllib.request

import app  # loads .env and settings (exits with a message if the key is missing)

HOST = "generativelanguage.googleapis.com"
KEY = app.GEMINI_API_KEY


def step(name, fn):
    t = time.time()
    try:
        out = fn()
        print(f"[OK]   {name} ({time.time() - t:.1f}s) {out or ''}")
    except Exception as e:  # noqa: BLE001 - diagnostic output
        print(f"[FAIL] {name} ({time.time() - t:.1f}s) {type(e).__name__}: {str(e)[:300]}")


def http(path, body=None, timeout=30):
    req = urllib.request.Request(
        f"https://{HOST}{path}",
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json", "x-goog-api-key": KEY},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:250]}") from None


def generate(model, thinking):
    cfg = {"maxOutputTokens": 512}
    if thinking:
        cfg["thinkingConfig"] = {"thinkingBudget": 0} if model.startswith("gemini-2.5") else {"thinkingLevel": thinking}
    d = http(f"/v1beta/models/{model}:generateContent",
             {"contents": [{"role": "user", "parts": [{"text": "Say hi in 5 words."}]}], "generationConfig": cfg})
    parts = d["candidates"][0]["content"]["parts"]
    return repr("".join(p.get("text", "") for p in parts if not p.get("thought"))[:60])


print(f"Key: {len(KEY)} characters, starts with '{KEY[:4]}…'   Model in .env: {app.GEMINI_MODEL}")
proxies = urllib.request.getproxies()
print(f"HTTPS proxy Python will use (Windows settings or env): {proxies.get('https') or 'none'}")
print(f"HTTPS_PROXY env: {os.getenv('HTTPS_PROXY') or os.getenv('https_proxy') or 'not set'}\n")

step("DNS lookup", lambda: sorted({a[4][0] for a in socket.getaddrinfo(HOST, 443)})[:4])


def tls():
    with socket.create_connection((HOST, 443), timeout=10) as s:
        with ssl.create_default_context().wrap_socket(s, server_hostname=HOST) as t:
            return f"{t.version()}, certificate issued by {dict(x[0] for x in t.getpeercert()['issuer']).get('organizationName')}"


step("Direct TLS connection", tls)
step("List models (no AI work, should take < 2s)", lambda: f"{len(http('/v1beta/models?pageSize=100', timeout=20).get('models', []))} models visible")


def has_model():
    names = [m["name"].split("/")[-1] for m in http("/v1beta/models?pageSize=200", timeout=20).get("models", [])]
    flash = [n for n in names if "flash" in n][:8]
    return f"'{app.GEMINI_MODEL}' available: {app.GEMINI_MODEL in names}. Flash models: {flash}"


step("Is your model available to this key?", has_model)
step(f"Generate with {app.GEMINI_MODEL}, thinking=low", lambda: generate(app.GEMINI_MODEL, "low"))
step(f"Generate with {app.GEMINI_MODEL}, model default thinking", lambda: generate(app.GEMINI_MODEL, ""))
step("Generate with gemini-2.5-flash, thinking off", lambda: generate("gemini-2.5-flash", "low"))
print("\nCopy everything above and send it to Claude.")
