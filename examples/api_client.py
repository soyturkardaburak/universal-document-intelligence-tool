"""Minimal client for the Universal Document Intelligence HTTP API."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import httpx


def client(base_url: str, api_key: str) -> httpx.Client:
    return httpx.Client(
        base_url=base_url.rstrip("/"),
        headers={"X-API-Key": api_key},
        timeout=120.0,
    )


def upload(http: httpx.Client, path: Path) -> dict:
    with path.open("rb") as handle:
        response = http.post("/v1/documents", files={"file": (path.name, handle)})
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="Call the Document Intelligence API")
    parser.add_argument("file", type=Path, help="Document to upload")
    parser.add_argument("--base-url", default=os.getenv("UDIT_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--api-key", default=os.getenv("UDIT_API_KEY", "dev-key-change-me"))
    parser.add_argument("--question", default="What are the key points?")
    args = parser.parse_args()

    with client(args.base_url, args.api_key) as http:
        doc = upload(http, args.file)
        document_id = doc["id"]
        print(f"Uploaded {doc['filename']} -> {document_id}")

        for operation in ("summarize", "extract", "classify", "tables"):
            result = http.post(f"/v1/documents/{document_id}/{operation}").json()
            print(f"\n=== {operation} ({result.get('engine', 'parser')}) ===")
            print(json.dumps(result.get("result", result), indent=2)[:2000])

        asked = http.post(
            f"/v1/documents/{document_id}/ask",
            json={"question": args.question},
        ).json()
        print("\n=== ask ===")
        print(json.dumps(asked["result"], indent=2)[:2000])


if __name__ == "__main__":
    main()
