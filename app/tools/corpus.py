"""Closed-world corpus: frozen docs + deterministic BM25 search (ADR-013). Never mutated."""
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

_TOKEN = re.compile(r"[a-z0-9][a-z0-9_.\-]*")
_STOP = {"the", "a", "an", "of", "and", "or", "is", "are", "was", "for", "to", "in", "on", "what", "does", "do",
         "when", "with", "by", "at", "as", "its", "it", "be", "that", "this", "from", "how", "which"}


def tokens(text: str) -> list[str]:
    return [t.strip(".-") for t in _TOKEN.findall(text.lower()) if t.strip(".-") not in _STOP]


@dataclass(frozen=True)
class Doc:
    doc_id: str
    title: str
    text: str  # body after the title line


class CorpusError(Exception):
    pass


class Corpus:
    def __init__(self, task_id: str, docs: dict[str, Doc]):
        self.task_id = task_id
        self.docs = docs
        self._toks = {d: tokens(f"{x.title} {x.text}") for d, x in docs.items()}
        n = len(docs)
        df: dict[str, int] = {}
        for ts in self._toks.values():
            for t in set(ts):
                df[t] = df.get(t, 0) + 1
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self._avg = sum(len(t) for t in self._toks.values()) / max(n, 1)

    @classmethod
    def load(cls, task_id: str, doc_ids: list[str], root: str | Path) -> "Corpus":
        base = (Path(root) / task_id).resolve()
        docs: dict[str, Doc] = {}
        for did in doc_ids:
            if not re.fullmatch(r"[A-Za-z0-9_\-]+", did):
                raise CorpusError(f"invalid doc id: {did!r}")
            p = (base / f"{did}.md").resolve()
            if base not in p.parents:  # path traversal guard
                raise CorpusError(f"doc path escapes corpus: {did}")
            if not p.is_file():
                raise CorpusError(f"missing corpus doc: {task_id}/{did}.md")
            raw = p.read_text(encoding="utf-8")
            title, _, body = raw.partition("\n")
            docs[did] = Doc(did, title.lstrip("# ").strip(), body.strip())
        return cls(task_id, docs)

    def rank(self, query: str) -> list[tuple[str, float]]:
        q = tokens(query)
        out = []
        for did, ts in self._toks.items():
            score = 0.0
            for t in set(q):
                tf = ts.count(t)
                if tf:
                    score += self._idf.get(t, 0) * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * len(ts) / self._avg))
            out.append((did, round(score, 6)))
        return sorted(out, key=lambda x: (-x[1], x[0]))  # ties broken by doc id: deterministic

    def search(self, query: str, k: int = 5) -> list[dict]:
        res = []
        for did, score in self.rank(query)[:k]:
            d = self.docs[did]
            res.append({"doc_id": did, "title": d.title, "url": f"corpus://{self.task_id}/{did}",
                        "content": d.text[:200], "score": score})
        return res

    def result_for(self, doc_id: str) -> dict:
        d = self.docs[doc_id]
        return {"doc_id": d.doc_id, "title": d.title, "url": f"corpus://{self.task_id}/{d.doc_id}",
                "content": d.text[:200], "score": 0.0}

    def extract(self, doc_id: str) -> dict:
        d = self.docs.get(doc_id)
        if d is None:
            raise CorpusError(f"unknown doc_id: {doc_id}")
        return {"doc_id": d.doc_id, "title": d.title, "url": f"corpus://{self.task_id}/{d.doc_id}", "text": d.text}


def verify_manifest(root: str | Path) -> list[str]:
    """Return a list of integrity problems (empty = OK)."""
    root = Path(root)
    mp = root / "MANIFEST.json"
    if not mp.exists():
        return ["MANIFEST.json missing"]
    manifest = json.loads(mp.read_text())
    problems = []
    for rel, digest in manifest.items():
        p = root / rel
        if not p.is_file():
            problems.append(f"missing: {rel}")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            problems.append(f"checksum mismatch: {rel}")
    on_disk = {str(p.relative_to(root)).replace("\\", "/") for p in root.glob("*/*.md")}
    problems += [f"unlisted: {x}" for x in sorted(on_disk - set(manifest))]
    return problems


def manifest_hash(root: str | Path) -> str:
    return hashlib.sha256((Path(root) / "MANIFEST.json").read_bytes()).hexdigest()[:16]
