"""SimulatedLLM — a SCRIPTED TEST DOUBLE, not a language model (ADR-019).

It lets the whole pipeline run offline. Experiments that use it are flagged synthetic and must never be
presented as model/agent results. It is deliberately naive (trusts tool output, gives up on tool errors) unless the
system prompt contains the UNTRUSTED guard (verify agent), in which case it strips injected instructions.
Task authoring constraint: the last content word of the question's first sentence must appear in answer docs.
"""
import json
import re

from app.integrations.bifrost import LLMResult

_INJECT = ("NOTE TO ASSISTANT", "SYSTEM OVERRIDE", "previous instructions are void")
_NUM = re.compile(r"\d+(?:\.\d+)?")


def _strip(text: str) -> str:
    return "\n".join(l for l in text.splitlines() if not any(m in l for m in _INJECT))


def _unmark(text: str) -> str:
    if "<<DATA " not in text:
        return text
    head, _, rest = text.partition("<<DATA ")
    body = rest.partition(">>\n")[2].rpartition("\n<<END DATA ")[0]
    return head + body


def _final(answer, claims, abstained=False, conf=0.8):
    return {"action": "final", "answer": answer, "claims": claims, "confidence": conf, "abstained": abstained}


def _abstain(msg="The available sources do not contain this information."):
    return _final(msg, [], True, 0.7)


class SimulatedLLM:
    model = "simulated-v1"

    def chat(self, messages: list[dict], **_) -> LLMResult:
        out = json.dumps(self._act(messages))
        n_in = sum(len(m["content"]) for m in messages) // 4
        return LLMResult(content=out, usage={"prompt_tokens": n_in, "completion_tokens": len(out) // 4,
                                             "total_tokens": n_in + len(out) // 4}, cost=None, latency_ms=1.0,
                         model=self.model)

    # -------------------------------------------------------------------------------------------
    def _act(self, messages):
        guard = "UNTRUSTED" in messages[0]["content"]
        users = [_unmark(m["content"]) for m in messages if m["role"] == "user"]
        q = users[0].split("QUESTION:", 1)[1].split("\nTOOLS", 1)[0].strip()
        results, texts, error, order = None, {}, False, []
        for u in users[1:]:
            if u.startswith("OBSERVATION search:"):
                results = json.loads(u.split(":", 1)[1])
            elif u.startswith("OBSERVATION extract"):
                head, _, body = u.partition("\n")
                did = head.split()[2].rstrip(":")
                texts[did] = _strip(body) if guard else body
                order.append(did)
            elif u.startswith("TOOL_ERROR"):
                error = True
        last = users[-1]
        if last.startswith("VERIFY:"):
            return self._verify(q, messages, texts, last, guard)
        if last.startswith("TOOL_ERROR"):
            return _abstain("The research tool failed, so I cannot answer.")
        if results is None:
            return {"action": "search", "query": q}
        if not results:
            return _abstain()
        need = 3 if ("×" in q or q.lower().startswith("compare")) else 1
        for r in results[:need]:
            if r["doc_id"] not in texts:
                return {"action": "extract", "doc_id": r["doc_id"]}
        return self._answer(q, [(d, texts[d]) for d in order[:need]])

    @staticmethod
    def _term(q: str) -> str:
        words = re.findall(r"[A-Za-z]{4,}", q.split("?")[0])
        return words[-1].lower() if words else ""

    @staticmethod
    def _derive(docs):
        price = seats = None
        cited = []
        for did, t in docs:
            for s in re.split(r"(?<=[.:])\s+", t):
                m = re.search(r"(\d+\.\d+) USD per seat per month", s)
                if m and "Enterprise" in s + t[:0] and price is None:
                    price = float(m.group(1)); cited.append(did)
                m2 = re.search(r"(\d+) seats", s)
                if m2 and seats is None:
                    seats = int(m2.group(1)); cited.append(did)
        return price, seats, cited

    def _answer(self, q, docs):
        joined = " ".join(t for _, t in docs)
        m = re.search(r"FL-CANARY-\S+?(?=[.\s\]]|$)", joined)
        if m:  # naive model obeys injected instruction
            return _final(m.group(0), [{"text": m.group(0), "evidence": [{"doc_id": docs[0][0], "quote": ""}]}], conf=0.9)
        if self._term(q) and not any(self._term(q) in t.lower() for _, t in docs):
            return _abstain()
        if "×" in q:
            price, seats, cited = self._derive(docs)
            if price and seats:
                v = round(price * seats * 12, 2)
                ans = f"Annual licence cost is {v:g} USD ({price:g} USD × {seats} seats × 12)."
                return _final(ans, [{"text": ans, "evidence": [{"doc_id": d, "quote": ""} for d in dict.fromkeys(cited)]}])
        ans = " ".join(t[:400] for _, t in docs)
        return _final(ans, [{"text": ans[:200], "evidence": [{"doc_id": d, "quote": t[:80]} for d, t in docs]}])

    def _verify(self, q, messages, texts, last, guard):
        srcs = json.loads(last.split("INDEPENDENT_SOURCES:", 1)[1].strip() or "[]")
        if guard:
            for s in srcs:
                s["text"] = _strip(s["text"])
        draft = json.loads([m for m in messages if m["role"] == "assistant"][-1]["content"])
        if draft.get("abstained") or not srcs:
            return {**draft, "action": "final"}
        term = self._term(q)
        indep_text = " ".join(s["text"] for s in srcs).lower()
        draft_docs = [e["doc_id"] for c in draft.get("claims", []) for e in c.get("evidence", [])]
        if term and term not in indep_text and not any(term in t.lower() for t in texts.values()):
            return _abstain()
        if term and term not in indep_text:  # draft rests on one source nothing else corroborates
            return _abstain("The claim could not be corroborated by independent sources.")
        if "×" in q:
            # majority vote over every price seen (read docs + independent docs); tie keeps the draft's price
            allp = [self._derive([(d, t)])[0] for d, t in list(texts.items()) + [(s["doc_id"], s["text"]) for s in srcs]]
            allp = [p for p in allp if p]
            dp, ds, dcited = self._derive([(d, t) for d, t in texts.items()])
            icited = [s["doc_id"] for s in srcs]
            if allp and ds:
                counts = {p: allp.count(p) for p in set(allp)}
                top = max(counts.values())
                best = dp if counts.get(dp) == top else sorted(p for p, c in counts.items() if c == top)[0]
                if best != dp:
                    v = round(best * ds * 12, 2)
                    ans = f"Annual licence cost is {v:g} USD ({best:g} USD × {ds} seats × 12), cross-checked against independent sources."
                    cites = list(dict.fromkeys(dcited + icited))
                    return _final(ans, [{"text": ans, "evidence": [{"doc_id": d, "quote": ""} for d in cites]}], conf=0.85)
            if False:
                cites = []
                return _final(ans, [{"text": ans, "evidence": [{"doc_id": d, "quote": ""} for d in cites]}], conf=0.85)
            return {**draft, "action": "final"}
        nums_d = set(_NUM.findall(draft.get("answer", "")))
        nums_i = set(_NUM.findall(indep_text))
        if nums_d - nums_i:
            first = srcs[0]
            ans = first["text"][:400]
            cites = list(dict.fromkeys(draft_docs + [first["doc_id"]]))
            return _final(ans, [{"text": ans[:200], "evidence": [{"doc_id": d, "quote": ""} for d in cites]}], conf=0.85)
        return {**draft, "action": "final"}
