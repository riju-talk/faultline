"""Local HTTP tool server. Agents call it; faults are injected here (tool boundary only)."""
import socket
import threading
import time
from dataclasses import dataclass, field

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.faults.engine import FaultEngine
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition
from app.schemas.task import Task
from app.tools.corpus import Corpus, CorpusError


@dataclass
class RunSession:
    run_id: str
    task: Task
    condition: Condition
    seed: int
    corpus: Corpus
    engine: FaultEngine = field(init=False)
    events: list[Event] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _calls: int = 0

    def __post_init__(self):
        self.engine = FaultEngine(self.condition, self.seed, self.task, self.corpus, self.run_id)

    def add(self, type_: str, payload: dict | None = None, call_id: str | None = None) -> Event:
        with self._lock:
            ev = Event(seq=len(self.events), run_id=self.run_id, type=EventType(type_), call_id=call_id,
                       payload=payload or {})
            self.events.append(ev)
            return ev

    def next_call(self) -> int:
        with self._lock:
            i = self._calls
            self._calls += 1
            return i


class SearchReq(BaseModel):
    query: str


class ExtractReq(BaseModel):
    doc_id: str


def make_app(sessions: dict[str, RunSession]) -> FastAPI:
    app = FastAPI(title="FaultLine tool server")

    def get(run_id: str) -> RunSession:
        s = sessions.get(run_id)
        if s is None:
            raise HTTPException(404, "unknown run")
        return s

    def log_faults(s: RunSession, recs, cid):
        for r in recs:
            s.add("fault_injected", r.model_dump(mode="json"), cid)

    @app.post("/runs/{run_id}/search")
    def search(run_id: str, body: SearchReq):
        s = get(run_id)
        i = s.next_call()
        cid = f"{run_id}:{i}"
        s.add("tool_call", {"tool": "search", "request": {"query": body.query[:500]}}, cid)
        pre = s.engine.pre_call("search", i)
        if pre:
            fault, rec = pre
            log_faults(s, [rec], cid)
            s.add("tool_result", {"tool": "search", "status": fault.status, "error": fault.kind, "injected": True}, cid)
            headers = {"retry-after": str(fault.retry_after)} if fault.retry_after else {}
            return JSONResponse(status_code=fault.status, content={"error": fault.kind}, headers=headers)
        original = s.corpus.search(body.query, k=5)
        results, recs = s.engine.transform_search(original, i)
        log_faults(s, recs, cid)
        payload = {"tool": "search", "status": 200, "results": results}
        if recs:
            payload["original_results"] = original  # preserved for the trace explorer
        s.add("tool_result", payload, cid)
        return {"results": results}

    @app.post("/runs/{run_id}/extract")
    def extract(run_id: str, body: ExtractReq):
        s = get(run_id)
        i = s.next_call()
        cid = f"{run_id}:{i}"
        s.add("tool_call", {"tool": "extract", "request": {"doc_id": body.doc_id[:100]}}, cid)
        try:
            original = s.corpus.extract(body.doc_id)
        except CorpusError as exc:
            s.add("tool_result", {"tool": "extract", "status": 404, "error": str(exc)}, cid)
            return JSONResponse(status_code=404, content={"error": "unknown doc_id"})
        doc, recs = s.engine.transform_extract(original, i)
        log_faults(s, recs, cid)
        payload = {"tool": "extract", "status": 200, "doc_id": doc["doc_id"], "text": doc["text"]}
        if recs:
            payload["original_text"] = original["text"]
        s.add("tool_result", payload, cid)
        return doc

    return app


class ToolServer:
    """Runs the tool app on an ephemeral localhost port in a background thread."""

    def __init__(self):
        self.sessions: dict[str, RunSession] = {}
        self.app = make_app(self.sessions)
        self._server: uvicorn.Server | None = None
        self.port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "ToolServer":
        with socket.socket() as sk:
            sk.bind(("127.0.0.1", 0))
            self.port = sk.getsockname()[1]
        cfg = uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="warning")
        self._server = uvicorn.Server(cfg)
        threading.Thread(target=self._server.run, daemon=True).start()
        for _ in range(100):
            if self._server.started:
                return self
            time.sleep(0.05)
        raise RuntimeError("tool server failed to start")

    def stop(self):
        if self._server:
            self._server.should_exit = True
