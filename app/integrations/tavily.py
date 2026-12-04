"""Tavily research adapter (REST via httpx; contract verified 2026-11-19, see docs/integrations.md).

Used to RECORD corpus documents (live mode). Replay never calls Tavily.
"""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

import httpx

API = "https://api.tavily.com"


class TavilyError(Exception):
    def __init__(self, status: int, message: str, retry_after: float | None = None):
        super().__init__(f"Tavily {status}: {message}")
        self.status, self.retry_after = status, retry_after


class TavilyAdapter:
    def __init__(self, api_key: str, timeout: float = 30.0, transport: httpx.BaseTransport | None = None):
        if not api_key:
            raise ValueError("TAVILY_API_KEY is required for live recording")
        self._http = httpx.Client(base_url=API, timeout=timeout, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}"})

    def _post(self, path: str, body: dict) -> dict:
        try:
            r = self._http.post(path, json=body)
        except httpx.HTTPError as exc:
            raise TavilyError(0, type(exc).__name__) from exc
        if r.status_code != 200:
            ra = r.headers.get("retry-after")
            raise TavilyError(r.status_code, r.text[:200], float(ra) if ra and ra.isdigit() else None)
        return r.json()

    def search(self, query: str, max_results: int = 5, include_raw_content: bool = True) -> dict:
        j = self._post("/search", {"query": query, "max_results": max_results, "search_depth": "basic",
                                   "include_raw_content": "markdown" if include_raw_content else False,
                                   "include_usage": True})
        return {
            "results": [
                {"title": x.get("title", ""), "url": x.get("url", ""), "content": x.get("content", ""),
                 "score": x.get("score"), "raw_content": x.get("raw_content")}
                for x in j.get("results", [])
            ],
            "credits": (j.get("usage") or {}).get("credits"),
        }

    def extract(self, urls: list[str]) -> dict:
        j = self._post("/extract", {"urls": urls, "extract_depth": "basic", "format": "markdown", "include_usage": True})
        # HTTP 200 may carry failures: always return both arrays.
        return {"results": j.get("results", []), "failed": j.get("failed_results", []),
                "credits": (j.get("usage") or {}).get("credits")}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "doc"


def record_to_corpus(adapter: TavilyAdapter, task_id: str, queries: list[str], corpus_root: Path,
                     max_results: int = 3) -> list[str]:
    """Record Tavily search results as frozen corpus docs; refresh MANIFEST.json. Returns new doc ids."""
    out = corpus_root / task_id
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = corpus_root / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    new: list[str] = []
    for q in queries:
        for res in adapter.search(q, max_results=max_results)["results"]:
            doc_id = f"doc_{_slug(res['title'])}"
            path = out / f"{doc_id}.md"
            if path.exists():
                continue
            body = res.get("raw_content") or res.get("content") or ""
            path.write_bytes(f"# {res['title']}\n\nsource: {res['url']}\nretrieved: {date.today()}\n\n{body}\n".encode())
            manifest[f"{task_id}/{doc_id}.md"] = hashlib.sha256(path.read_bytes()).hexdigest()
            new.append(doc_id)
    manifest_path.write_bytes((json.dumps(dict(sorted(manifest.items())), indent=2) + "\n").encode())
    return new
