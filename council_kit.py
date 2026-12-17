#!/usr/bin/env python3
"""Venture Council Kit — Zero-dependency Exact-Quote Evidence Verifier & 3-Judge Council Scorer.

The free MIT Stage-1 open-source core extracted from IronPebble Labs' AVE Engine Kit
(https://ironpebblelabs.com/p/ave-engine-kit). Zero third-party Python dependencies.

Implements three deterministic anti-hallucination guardrails for autonomous AI agents:
  1. `validate_evidence_pack`: verifies every VERIFIED claim matches a verbatim substring
     and literal numeric value inside a cached primary-source snapshot.
  2. `validate_council_citations`: blocks downstream Blue/Red/Arbiter LLM text from
     inventing uncited dollar ($) or percentage (%) figures or upgrading UNVERIFIED claims.
  3. `score_council_verdict`: computes deterministic 0-100 weighted rubric scores with a
     hard hands-off disqualification gate and commercial viability floor cap.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WS_RE = re.compile(r"\s+")
MONEY_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")
PCT_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?%")
PAYMENT_PROOF_RE = re.compile(
    r"\b(receipt|invoice|trustmrr|gumroad\s+sales?|kickstarter|backers?|"
    r"processor[- ]verified|verified\s+revenue|orders?\s+completed|mrr\s+verified|"
    r"stripe[- ]verified|payout\s+ledger)\b",
    re.I,
)

DEFAULT_CRITERIA_WEIGHTS: dict[str, float] = {
    "demand_pull": 1.0,
    "audience_free_acquisition": 1.0,
    "clear_wedge": 1.0,
    "hands_off_fulfillment": 1.0,
    "upfront_capital_fit": 1.0,
    "time_to_first_dollar": 1.0,
    "unit_margin": 1.0,
    "ongoing_maintenance": 1.0,
    "gatekeeper_risk": 1.0,
    "catalog_leverage": 1.0,
}

FLOOR_CRITERIA = ("demand_pull", "audience_free_acquisition", "clear_wedge")


@dataclass
class VerdictResult:
    raw_score: float
    final_score: float
    floor_triggered: bool
    disqualified: bool
    ruling: str
    weakest_criterion: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_score": self.raw_score,
            "final_score": self.final_score,
            "floor_triggered": self.floor_triggered,
            "disqualified": self.disqualified,
            "ruling": self.ruling,
            "weakest_criterion": self.weakest_criterion,
            "notes": self.notes,
        }


def _norm_ws(text: str) -> str:
    return WS_RE.sub(" ", text).strip()


def _value_present_in_quote(value: float, quote: str) -> bool:
    candidates: set[str] = set()
    if value == int(value):
        iv = int(value)
        candidates.add(str(iv))
        candidates.add(f"{iv:,}")
    candidates.add(f"{value:g}")
    candidates.add(f"{value:.2f}")
    candidates.add(f"{value:,.2f}")
    q_norm = quote.replace(",", "")
    return any(c in quote or c.replace(",", "") in q_norm for c in candidates)


def validate_evidence_pack(pack: dict[str, Any], snapshot_text: str) -> list[str]:
    """Mechanically verify every claim in an Evidence Pack against a cached primary-source snapshot."""
    violations: list[str] = []
    seen: set[str] = set()
    snap_norm = _norm_ws(snapshot_text).lower()

    for claim in pack.get("claims") or []:
        cid = str(claim.get("claim_id") or "")
        if not cid:
            violations.append("Claim missing claim_id")
            continue
        if cid in seen:
            violations.append(f"{cid}: duplicate claim_id")
        seen.add(cid)

        status = str(claim.get("status") or "").upper()
        if status == "UNVERIFIABLE":
            if not str(claim.get("blocker_reason") or "").strip():
                violations.append(f"{cid}: UNVERIFIABLE claim missing blocker_reason")
            continue

        if status == "VERIFIED":
            src_url = str(claim.get("source_url") or "")
            quote = _norm_ws(str(claim.get("exact_quote") or ""))
            value = float(claim.get("value") or 0.0)
            mtype = str(claim.get("metric_type") or "")

            if not src_url.startswith(("http://", "https://")):
                violations.append(f"{cid}: VERIFIED claim missing http(s) source_url")
                continue
            if len(quote) < 6:
                violations.append(f"{cid}: exact_quote too short (<6 chars)")
                continue
            if quote.lower() not in snap_norm:
                violations.append(f"{cid}: exact_quote not found verbatim in cached snapshot")
            elif not _value_present_in_quote(value, quote):
                violations.append(f"{cid}: numeric value {value} does not appear inside exact_quote")

            if mtype in ("buyer_paid", "revenue_verified"):
                if not (PAYMENT_PROOF_RE.search(src_url) or PAYMENT_PROOF_RE.search(quote)):
                    violations.append(f"{cid}: {mtype} requires explicit payment/processor proof")

    return violations


def validate_council_citations(
    pack: dict[str, Any],
    cited_claim_ids: list[str],
    raw_text: str,
) -> list[str]:
    """Block downstream council agents from hallucinating uncited $/% figures or upgrading UNVERIFIED claims."""
    violations: list[str] = []
    claims = pack.get("claims") or []
    claim_map = {str(c.get("claim_id")): c for c in claims if c.get("claim_id")}

    for cid in cited_claim_ids:
        if cid not in claim_map:
            violations.append(f"Unknown claim citation [{cid}] not in evidence pack")

    for m in re.finditer(r"\[(C\d+|c\d+[^\]]*)\]", raw_text):
        cid = m.group(1)
        if cid not in claim_map:
            violations.append(f"Unknown inline claim citation [{cid}]")

    for line in raw_text.splitlines():
        if re.search(r"\bVERIFIED\b", line) and not re.search(r"\bUNVERIFIED\b", line):
            for cid in re.findall(r"\[([A-Za-z0-9_]+)\]", line):
                c = claim_map.get(cid)
                if c and str(c.get("status", "")).upper() != "VERIFIED":
                    violations.append(f"Attempted upgrade of {c.get('status')} claim [{cid}] to VERIFIED")

    allowed_money = {
        round(float(c.get("value", 0.0)), 2)
        for c in claims
        if str(c.get("unit", "")).upper() in ("USD", "$", "DOLLARS")
    }
    allowed_pct = {
        round(float(c.get("value", 0.0)), 2)
        for c in claims
        if str(c.get("unit", "")).lower() in ("%", "percent", "pct")
    }

    for m in MONEY_RE.finditer(raw_text):
        val = round(float(m.group(1).replace(",", "")), 2)
        if val not in allowed_money:
            violations.append(f"Uncited dollar figure ${m.group(1)} not backed by evidence pack")

    for m in PCT_RE.finditer(raw_text):
        val = round(float(m.group(1).replace(",", "")), 2)
        if val not in allowed_pct:
            violations.append(f"Uncited percentage figure {m.group(1)}% not backed by evidence pack")

    return violations


def score_council_verdict(
    criteria_scores: dict[str, int],
    *,
    hard_gate_failed: bool = False,
    weights: dict[str, float] | None = None,
    launch_threshold: float = 65.0,
    track_2_threshold: float = 75.0,
    floor_min_score: int = 3,
    floor_cap_score: float = 55.0,
) -> VerdictResult:
    """Compute deterministic 0-100 rubric score with hard-gate disqualification & commercial viability floor."""
    w_map = weights or DEFAULT_CRITERIA_WEIGHTS
    missing = [k for k in w_map if k not in criteria_scores]
    if missing:
        raise ValueError(f"Missing required criteria scores: {', '.join(missing)}")

    clamped = {k: max(0, min(10, int(criteria_scores[k]))) for k in w_map}
    weakest = min(clamped, key=lambda k: clamped[k])
    total_w = sum(w_map.values())
    raw_score = round((sum(clamped[k] * w_map[k] for k in w_map) / (total_w * 10.0)) * 100.0, 2)
    notes: list[str] = []

    if hard_gate_failed or clamped.get("hands_off_fulfillment", 0) == 0:
        reason = "Hard safety gate failed" if hard_gate_failed else "hands_off_fulfillment == 0"
        notes.append(f"DISQUALIFIED: {reason}")
        return VerdictResult(
            raw_score=raw_score,
            final_score=0.0,
            floor_triggered=False,
            disqualified=True,
            ruling="DISQUALIFIED",
            weakest_criterion=weakest,
            notes=notes,
        )

    floor_min = min(clamped.get(c, 0) for c in FLOOR_CRITERIA)
    floor_triggered = floor_min <= floor_min_score
    final_score = min(raw_score, floor_cap_score) if floor_triggered else raw_score
    if floor_triggered:
        notes.append(f"Commercial viability floor cap applied (min floor criterion = {floor_min} <= {floor_min_score})")

    if final_score >= track_2_threshold:
        ruling = "BUILD_TRACK_2"
    elif final_score >= launch_threshold:
        ruling = "BUILD_TRACK_1"
    else:
        ruling = "KILL"

    return VerdictResult(
        raw_score=raw_score,
        final_score=final_score,
        floor_triggered=floor_triggered,
        disqualified=False,
        ruling=ruling,
        weakest_criterion=weakest,
        notes=notes,
    )


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="venture-council", description="Exact-Quote Evidence Verifier & 3-Judge Council Scorer.")
    sub = ap.add_subparsers(dest="command", required=True)

    p_ver = sub.add_parser("verify-pack", help="Verify an Evidence Pack JSON against a cached snapshot file.")
    p_ver.add_argument("--pack", required=True, type=Path)
    p_ver.add_argument("--snapshot", required=True, type=Path)

    p_cit = sub.add_parser("check-citations", help="Check council rationale text against an Evidence Pack.")
    p_cit.add_argument("--pack", required=True, type=Path)
    p_cit.add_argument("--text", required=True, type=Path)

    p_sc = sub.add_parser("score-verdict", help="Compute deterministic 0-100 rubric score & ruling from JSON scores.")
    p_sc.add_argument("--scores", required=True, type=Path)
    p_sc.add_argument("--hard-gate-failed", action="store_true")

    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "verify-pack":
        pack = json.loads(args.pack.read_text(encoding="utf-8"))
        snap = args.snapshot.read_text(encoding="utf-8")
        violations = validate_evidence_pack(pack, snap)
        print(json.dumps({"passed": len(violations) == 0, "violations": violations}, indent=2))
        return 0 if not violations else 2

    if args.command == "check-citations":
        pack = json.loads(args.pack.read_text(encoding="utf-8"))
        text = args.text.read_text(encoding="utf-8")
        violations = validate_council_citations(pack, [], text)
        print(json.dumps({"passed": len(violations) == 0, "violations": violations}, indent=2))
        return 0 if not violations else 2

    if args.command == "score-verdict":
        scores = json.loads(args.scores.read_text(encoding="utf-8"))
        res = score_council_verdict(scores, hard_gate_failed=args.hard_gate_failed)
        print(json.dumps(res.to_dict(), indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
