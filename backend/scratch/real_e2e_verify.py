import os
import sys
import time
import asyncio
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# MUST DO THIS BEFORE IMPORTING APP OR SETTINGS
# Load the real .env file instead of test defaults
from dotenv import load_dotenv
load_dotenv(os.path.abspath(os.path.join(os.path.dirname(__file__), '../.env')))

from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings

print("=== ACTUAL CONFIGURATION ===")
print(f"LLM_DEFAULT_MODEL: {settings.LLM_DEFAULT_MODEL}")
print(f"LLM_FALLBACK_ORDER: {settings.LLM_FALLBACK_ORDER}")
print(f"GEMINI_API_KEY config exists: {bool(settings.GEMINI_API_KEY)}")
print(f"QWEN3B_BASE_URL: {settings.QWEN3B_BASE_URL}")
print(f"QWEN3B_MODEL_NAME: {settings.QWEN3B_MODEL_NAME}")
print(f"QWEN7B_BASE_URL: {settings.QWEN7B_BASE_URL}")
print(f"QWEN7B_MODEL_NAME: {settings.QWEN7B_MODEL_NAME}")

print("\n=== FASTAPI STARTUP ===")
start = time.perf_counter()
with TestClient(app, headers={"X-API-Key": settings.API_KEY}) as client:
    print(f"Startup Time: {time.perf_counter()-start:.2f}s")

    print("\n=== GET /api/models ===")
    start = time.perf_counter()
    resp = client.get("/api/models")
    print(f"Status: {resp.status_code}")
    print(f"Time: {(time.perf_counter()-start)*1000:.2f}ms")
    try:
        print(resp.json())
    except:
        print(resp.text)

    print("\n=== GENERATE TEST (gemini - cold) ===")
    start = time.perf_counter()
    payload = {
        "message": "What is BIS?",
        "model": "auto",
        "style": "simple"
    }
    resp = client.post("/api/chat", json=payload)
    total_time = time.perf_counter() - start
    print(f"Status: {resp.status_code}")
    print(f"Time: {total_time:.2f}s")

    for i in range(1, 4):
        print(f"\n=== GENERATE TEST (gemini - warm {i}) ===")
        start = time.perf_counter()
        payload["message"] = f"What is BIS context {i}?"
        resp = client.post("/api/chat", json=payload)
        total_time = time.perf_counter() - start
        print(f"Status: {resp.status_code}")
        print(f"Time: {total_time:.2f}s")
        try:
            data = resp.json()
            print(f"Model used: {data.get('model_used')}")
        except:
            print(resp.text)

    print("\n=== GENERATE TEST (qwen-3b) ===")
    start = time.perf_counter()
    payload["message"] = "What does BIS stand for?"
    payload["model"] = "qwen-3b"
    resp = client.post("/api/chat", json=payload)
    total_time = time.perf_counter() - start
    print(f"Status: {resp.status_code}")
    print(f"Time: {total_time:.2f}s")
    try:
        data = resp.json()
        print(f"Model used: {data.get('model_used')}")
        print(f"Response: {data.get('text', '')[:100]}...")
    except:
        print(resp.text)

    print("\n=== GENERATE TEST (qwen-7b) ===")
    start = time.perf_counter()
    payload["message"] = "Is BIS a government body?"
    payload["model"] = "qwen-7b"
    resp = client.post("/api/chat", json=payload)
    total_time = time.perf_counter() - start
    print(f"Status: {resp.status_code}")
    print(f"Time: {total_time:.2f}s")
    try:
        data = resp.json()
        print(f"Model used: {data.get('model_used')}")
        print(f"Response: {data.get('text', '')[:100]}...")
    except:
        print(resp.text)

