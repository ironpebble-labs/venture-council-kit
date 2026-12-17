"""Automated pytest suite for Venture Council Kit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import council_kit as ck  # noqa: E402

EXAMPLES = ROOT / "examples"


def test_evidence_pack_passes_on_verbatim_snapshot() -> None:
    pack = json.loads((EXAMPLES / "sample_evidence_pack.json").read_text(encoding="utf-8"))
    snap = (EXAMPLES / "sample_snapshot.txt").read_text(encoding="utf-8")
    assert ck.validate_evidence_pack(pack, snap) == []


def test_evidence_pack_rejects_fabricated_quote_and_unbacked_revenue() -> None:
    snap = (EXAMPLES / "sample_snapshot.txt").read_text(encoding="utf-8")
    bad_pack = {
        "claims": [
            {
                "claim_id": "C1",
                "metric_type": "revenue_verified",
                "value": 1541,
                "unit": "USD",
                "status": "VERIFIED",
                "source_url": "https://github.com/hashicorp/terraform/issues/2253",
                "exact_quote": "1541 thumbs up reactions on issue body",
            },
            {
                "claim_id": "C2",
                "metric_type": "traffic_volume",
                "value": 9999,
                "unit": "visitors",
                "status": "VERIFIED",
                "source_url": "https://example.com",
                "exact_quote": "9999 monthly buyers paid cash",
            },
        ]
    }
    violations = ck.validate_evidence_pack(bad_pack, snap)
    assert any("requires explicit payment/processor proof" in v for v in violations)
    assert any("not found verbatim" in v for v in violations)


def test_citation_guard_blocks_uncited_money_and_unverified_upgrade() -> None:
    pack = json.loads((EXAMPLES / "sample_evidence_pack.json").read_text(encoding="utf-8"))
    bad_rationale = (
        "This tool will easily sell for $49 at 90% margin based on VERIFIED payment proof [C2] and [C1]."
    )
    violations = ck.validate_council_citations(pack, ["C1", "C2"], bad_rationale)
    assert any("Uncited dollar figure $49" in v for v in violations)
    assert any("Uncited percentage figure 90%" in v for v in violations)
    assert any("Attempted upgrade" in v for v in violations)


def test_council_scorer_enforces_floor_cap_and_disqualification() -> None:
    good = json.loads((EXAMPLES / "sample_scores.json").read_text(encoding="utf-8"))
    res_good = ck.score_council_verdict(good)
    assert res_good.final_score == 76.0
    assert res_good.ruling == "BUILD_TRACK_2"
    assert not res_good.floor_triggered

    weak_wedge = dict(good, clear_wedge=3)
    res_floor = ck.score_council_verdict(weak_wedge)
    assert res_floor.floor_triggered is True
    assert res_floor.final_score == 55.0
    assert res_floor.ruling == "KILL"

    manual_ops = dict(good, hands_off_fulfillment=0)
    res_dq = ck.score_council_verdict(manual_ops)
    assert res_dq.disqualified is True
    assert res_dq.final_score == 0.0
    assert res_dq.ruling == "DISQUALIFIED"
