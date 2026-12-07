"""Hand-audit sampling and agreement (docs/experiments.md section 12)."""
import csv

import pytest

from app.evaluation.audit import FIELDS, agreement, kappa, sample, write_sheet


def test_kappa_hand_worked():
    # 10 items: 8 agree. Rater A says yes 6 times, rater B 6 times -> pe = .6*.6 + .4*.4 = .52, kappa = (.8-.52)/.48
    pairs = [(1, 1)] * 5 + [(0, 0)] * 3 + [(1, 0), (0, 1)]
    assert kappa(pairs) == pytest.approx((0.8 - 0.52) / 0.48)
    assert kappa([(1, 1), (1, 1)]) == 1.0 and kappa([]) is None


def test_sample_is_seeded_and_spread_over_conditions():
    rows = [{"run_id": f"r{c}{i}", "condition": c} for c in ("C0", "F1", "F3") for i in range(20)]
    a, b = sample(rows, 9, seed=7), sample(rows, 9, seed=7)
    assert a == b and len(a) == 9
    assert sorted(r["condition"] for r in a) == ["C0"] * 3 + ["F1"] * 3 + ["F3"] * 3
    assert sample(rows, 9, seed=8) != a


def test_agreement_reads_a_filled_sheet(tmp_path):
    path = tmp_path / "audit.csv"
    rows = [{"run_id": "a", "auto_correct": 1, "human_correct": "1", "auto_evidence_label": "", "human_evidence_label": ""},
            {"run_id": "b", "auto_correct": 0, "human_correct": "yes", "auto_evidence_label": "absent", "human_evidence_label": "absent"},
            {"run_id": "c", "auto_correct": 0, "human_correct": "0", "auto_evidence_label": "pre", "human_evidence_label": "late"},
            {"run_id": "d", "auto_correct": 1, "human_correct": "", "auto_evidence_label": "", "human_evidence_label": ""}]
    write_sheet(path, rows)
    with path.open(encoding="utf-8") as f:
        assert next(csv.reader(f)) == FIELDS
    rep = agreement(path)
    assert rep["outcome"]["rated"] == 3 and rep["outcome"]["agree"] == 2 and rep["outcome"]["scorer_wrong"] == ["b"]
    assert rep["evidence"]["rated"] == 2 and rep["evidence"]["agree"] == 1
