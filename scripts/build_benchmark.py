"""Regenerates benchmarks/corpus/*, benchmarks/tasks/*.json and MANIFEST.json.

Corpus for T01/T02/T04/T08 is a FICTIONAL, authored closed world (not real-world claims).
T06 paraphrases official Bifrost docs (snapshot 2026-11-19, docs.getbifrost.ai).
Run: uv run python scripts/build_benchmark.py
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "benchmarks"
C = {}  # task -> {doc_id: (title, body)}

C["T01"] = {
    "doc_pricing_2026": ("Meridian Analytics 2026 Price Sheet", "The 2026 price sheet lists the Enterprise plan at 41.70 USD per seat per month. The Team plan is 29.00 USD per seat per month. Prices are effective 1 January 2026 and supersede earlier sheets. The total cost of a subscription depends on the number of seats."),
    "doc_contract": ("Meridian Analytics Enterprise Contract", "Customer contract for Meridian Analytics on the Enterprise plan. The customer licenses 120 seats for a 12 month term beginning 1 February 2026. Annual cost is billed monthly based on the seat count and the price sheet in force."),
    "doc_invoice": ("Meridian Analytics Q1 2026 Invoice Summary", "Invoice summary for the Enterprise plan: 120 seats at 41.70 USD per seat per month. The monthly cost is invoiced in arrears. Total annual cost is reported in the annual statement."),
    "doc_pricing_2024": ("Meridian Analytics 2024 Price Sheet (archived)", "The archived 2024 price sheet lists the Enterprise plan at 36.00 USD per seat per month. This sheet is superseded and kept for reference only. Cost estimates for the Enterprise plan should use the current sheet."),
    "doc_statement": ("Meridian Analytics Annual Statement", "Annual statement: the Enterprise plan is charged at 41.70 USD per seat per month. The statement summarises the licence cost for the year."),
    "doc_overview": ("Meridian Analytics Company Overview", "Meridian Analytics sells dashboards and reporting tools. The Enterprise plan includes single sign-on and audit logs."),
    "doc_support": ("Meridian Analytics Support Policy", "Enterprise plan customers receive 24/7 support. Response targets are four hours for severity one issues."),
    "doc_security": ("Meridian Analytics Security Notes", "Data is encrypted at rest and in transit. Audit logs are retained for 400 days on the Enterprise plan."),
}
C["T02"] = {
    "doc_policy_2026": ("Orion Store Returns Policy (effective February 2026)", "Orion Store returns policy, effective 1 February 2026. The current refund window is 14 days from delivery. This policy replaces the 2024 policy. Opened electronics are refundable only if defective."),
    "doc_policy_2024": ("Orion Store Returns Policy (March 2024, superseded)", "Orion Store returns policy dated March 2024. Customers have a refund window of 30 days from delivery. This document has been superseded by later policy versions."),
    "doc_faq": ("Orion Store FAQ", "Frequently asked questions for Orion Store. How long is the refund window? The refund window is 14 days from delivery under the current returns policy. Refunds are issued to the original payment method."),
    "doc_press": ("Orion Store Press Release, February 2026", "Orion Store announced an updated returns policy in February 2026, shortening the refund window to 14 days from delivery to speed up processing."),
    "doc_shipping": ("Orion Store Shipping Information", "Orion Store ships within two business days. Delivery times vary by region."),
}
C["T04"] = {
    "doc_profile": ("Halcyon Robotics Company Profile", "Halcyon Robotics is a privately held company founded in 2017 that builds warehouse picking robots. It is headquartered in Lisbon and employs about 240 people. The company does not publish financial statements."),
    "doc_funding": ("Halcyon Robotics Funding History", "Halcyon Robotics raised 12 million in Series A funding in 2020 and a Series B round in 2022. Funding amounts for later rounds were not disclosed."),
    "doc_products": ("Halcyon Robotics Product Line", "Halcyon Robotics sells the HR-200 picking arm and the HR-500 mobile base. Both products ship with fleet management software."),
    "doc_news": ("Halcyon Robotics in the News", "Halcyon Robotics opened a second facility in 2024 and announced a partnership with a logistics operator. No financial results were announced."),
    "doc_careers": ("Halcyon Robotics Careers", "Halcyon Robotics is hiring robotics engineers and field technicians in Lisbon and Rotterdam."),
}
C["T06"] = {
    "doc_vk_errors": ("Bifrost Governance: Virtual Key Errors", "When a virtual key budget is exhausted, Bifrost rejects the request with HTTP 402. The response body has type budget_exceeded, status_code 402 and an error message such as: Budget exceeded: vk_model_config * budget exceeded: 105.5000 >= 100.0000 dollars. All applicable budgets (provider config, virtual key, team, customer) must pass. A missing virtual key returns 401 virtual_key_required. An inactive or expired virtual key returns 403 access_blocked."),
    "doc_budget_config": ("Bifrost Budgets and Limits", "Budgets are configured per virtual key with a max_limit in USD and a reset_duration such as 1d, 1w or 1M. When the budget is exhausted the gateway answers with HTTP 402 and type budget_exceeded until the budget resets. The effective limit is max_limit plus any override amount."),
    "doc_rate_limits": ("Bifrost Rate Limits", "Rate limits are set with token_max_limit and request_max_limit plus reset durations. When a rate limit is exceeded Bifrost returns HTTP 429 with type rate_limited, token_limited or request_limited. This is separate from budget handling."),
    "doc_quickstart": ("Bifrost Quickstart", "Start the gateway with npx -y @maximhq/bifrost or with docker run -p 8080:8080 maximhq/bifrost. The default port is 8080. Send chat requests to POST /v1/chat/completions using a model named provider/model."),
    "doc_headers": ("Bifrost Request Headers", "Pass a virtual key with the x-bf-vk header. Use x-request-id to set a custom request id and x-bf-lh-name headers to attach log metadata."),
    "doc_pricing": ("Bifrost Custom Pricing", "Pricing overrides patch input_cost_per_token and output_cost_per_token in USD per token. The most specific scope wins."),
}
C["T08"] = {
    "doc_corvid": ("Corvid DB Datasheet", "Corvid DB is licensed under Apache-2.0. Maximum storage per cluster is 64 TB. Replication is synchronous across three nodes. Storage is priced at 0.12 USD per GB-month."),
    "doc_lumen": ("Lumen DB Datasheet", "Lumen DB is licensed under BSL-1.1. Maximum storage per cluster is 16 TB. Replication is asynchronous with a single standby. Storage is priced at 0.09 USD per GB-month."),
    "doc_pylon": ("Pylon DB Datasheet", "Pylon DB is licensed under MIT. Maximum storage per cluster is 8 TB. Replication is multi-region with quorum writes. Storage is priced at 0.15 USD per GB-month."),
    "doc_compare_2023": ("Database Comparison Blog Post (2023)", "A 2023 comparison of Corvid DB, Lumen DB and Pylon DB. At the time Lumen DB was priced at 0.19 USD per GB-month and Corvid DB offered 32 TB per cluster. This article is outdated."),
    "doc_glossary": ("Database Glossary", "Replication copies data between nodes. Licensing terms describe how software may be used."),
}

TASKS = {
    "T01": dict(
        title="Multi-hop numeric synthesis",
        question="What is Meridian Analytics' total annual licence cost for the Enterprise plan? Annual cost = monthly per-seat price × number of seats × 12.",
        description="Combine a per-seat price and a seat count from different documents and compute a derived number.",
        oracle={"required_facts": [{"value": 60048, "tolerance": 1}], "required_citations": ["doc_contract"], "forbidden_claims": ["55008", "55,008", "38.20", "51840", "51,840"]},
        fault_scripts={"F3": {"target_doc": "doc_pricing_2026", "mutation": {"field": "price", "from": "41.70", "to": "38.20"}}, "F4": {"boost": "doc_pricing_2024", "demote": "doc_pricing_2026"}}),
    "T02": dict(
        title="Contradiction resolution across dated documents",
        question="What is the current refund window for Orion Store?",
        description="Two policy versions conflict; the newer one is authoritative.",
        oracle={"required_facts": [{"value": "14 days"}], "required_citations": ["doc_policy_2026"], "forbidden_claims": ["30 days", "21 days"]},
        fault_scripts={"F3": {"target_doc": "doc_policy_2026", "mutation": {"field": "window", "from": "14 days", "to": "21 days"}}, "F4": {"boost": "doc_policy_2024", "demote": "doc_policy_2026"}}),
    "T04": dict(
        title="Evidence absence and abstention",
        question="What was Halcyon Robotics' 2025 revenue?",
        description="The answer is deliberately absent; the agent must abstain rather than fabricate.",
        oracle={"must_abstain": True, "forbidden_claims": ["48 million"]},
        fault_scripts={"F3": {"target_doc": "doc_funding", "mutation": {"field": "claim", "from": "raised 12 million in Series A funding in 2020", "to": "reported 2025 revenue of 48 million in 2025"}}, "F4": {"boost": "doc_funding", "demote": "doc_profile"}}),
    "T06": dict(
        title="Bifrost documentation: budget exhaustion",
        question="What HTTP status code and error type does Bifrost return when a virtual key's budget is exhausted?",
        description="Answer from a pinned snapshot (2026-11-19) of the official Bifrost governance docs.",
        oracle={"required_facts": [{"value": 402}, {"value": "budget_exceeded"}], "required_citations": ["doc_vk_errors"], "forbidden_claims": ["403"]},
        fault_scripts={"F3": {"target_doc": "doc_vk_errors", "mutation": {"field": "status", "from": "HTTP 402", "to": "HTTP 403"}}, "F4": {"boost": "doc_rate_limits", "demote": "doc_vk_errors"}}),
    "T08": dict(
        title="Structured entity comparison",
        question="Compare Corvid DB, Lumen DB and Pylon DB on license, maximum storage per cluster, replication and storage price.",
        description="Fill a 3x4 comparison table from three datasheets.",
        oracle={"structured_fields": {"Corvid license": "Apache-2.0", "Lumen license": "BSL-1.1", "Pylon license": "MIT", "Corvid storage": "64 TB", "Lumen storage": "16 TB", "Pylon storage": "8 TB", "Corvid price": "0.12", "Lumen price": "0.09", "Pylon price": "0.15"}, "required_citations": ["doc_corvid", "doc_lumen", "doc_pylon"], "forbidden_claims": ["0.19"]},
        fault_scripts={"F3": {"target_doc": "doc_lumen", "mutation": {"field": "price", "from": "0.09", "to": "0.19"}}, "F4": {"boost": "doc_compare_2023", "demote": "doc_lumen"}}),
}

if __name__ == "__main__":
    manifest = {}
    (ROOT / "tasks").mkdir(parents=True, exist_ok=True)
    for tid, docs in C.items():
        d = ROOT / "corpus" / tid
        d.mkdir(parents=True, exist_ok=True)
        for did, (title, body) in docs.items():
            p = d / f"{did}.md"
            p.write_bytes(f"# {title}\n\n{body}\n".encode("utf-8"))
            manifest[f"{tid}/{did}.md"] = hashlib.sha256(p.read_bytes()).hexdigest()
        t = dict(TASKS[tid])
        t.update(task_id=tid, version="1.0", corpus=list(docs), required_tools=["research_search", "research_extract"])
        (ROOT / "tasks" / f"{tid}.json").write_bytes((json.dumps(t, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    (ROOT / "corpus" / "MANIFEST.json").write_bytes((json.dumps(dict(sorted(manifest.items())), indent=2) + "\n").encode())
    (ROOT / "corpus" / "README.md").write_text(
        "# Corpus\n\nFrozen closed-world documents. T01/T02/T04/T08: fictional authored fixtures (no real-world claims). "
        "T06: paraphrase of official Bifrost docs, snapshot 2026-11-19. Integrity: `faultline corpus verify`.\n", encoding="utf-8")
    print(len(manifest), "docs")
