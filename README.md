# Venture Council Kit — Exact-Quote Evidence Verifier & 3-Judge Council Scorer

[![mcptry](https://mcptry.com/badge/com.ironpebblelabs/storefront)](https://mcptry.com/servers/com.ironpebblelabs/storefront)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3b82f6.svg)](pyproject.toml)

**Stop AI agents from hallucinating market size, fake revenue numbers, or rubber-stamping weak micro-SaaS ideas.**

This is the free, zero-dependency MIT Stage-1 open-source core extracted from **[IronPebble Labs' AVE Engine Kit](https://ironpebblelabs.com/p/ave-engine-kit)** — the autonomous micro-tool studio and agentic storefront running live at [ironpebblelabs.com](https://ironpebblelabs.com).

---

## Three Deterministic Guardrails Included

1. **Exact-Quote Evidence Verifier (`validate_evidence_pack`):** Mechanically proves every `VERIFIED` claim matches a verbatim substring and literal numeric value inside a cached primary-source snapshot — and refuses `buyer_paid` / `revenue_verified` claims without explicit payment proof.
2. **Citation & Anti-Hallucination Guard (`validate_council_citations`):** Blocks downstream Blue Team / Red Team / Arbiter LLM rationales from inventing uncited `$` or `%` numbers or upgrading `UNVERIFIABLE` claims to `VERIFIED`.
3. **Commercial Viability Floor & Disqualification Scorer (`score_council_verdict`):** Computes deterministic 0–100 rubric rulings with a hard `hands_off_fulfillment == 0` disqualification gate and a commercial viability floor cap (`min(demand_pull, audience_free_acquisition, clear_wedge) <= 3` capped at `55` `KILL`).

---

## Quick Start (Zero Dependencies)

```bash
# 1. Verify an Evidence Pack against a cached primary-source snapshot
python3 council_kit.py verify-pack \
  --pack examples/sample_evidence_pack.json \
  --snapshot examples/sample_snapshot.txt

# 2. Compute a deterministic 0-100 council ruling
python3 council_kit.py score-verdict --scores examples/sample_scores.json

# 3. Run the automated test suite
pytest -q tests
```

---

## Need the Complete Production Engine + Agentic Storefront? ($49 One-Time)

This repo gives you the standalone verifier & council scorer. If you want the **complete 63-file production AVE Engine Kit** (48 Python tests + 14 Cloudflare Worker tests, MIT licensed):

- **10-Lane Thompson Sampling Discovery Radar** (GitHub Issues, npm/PyPI/MCP, HN, WordPress.org, Global Forges, Bluesky/Mastodon, Owner Inbox)
- **Full 3-Judge Adversarial LLM Council** + **Cross-Family QA Auditor Gate** (runs real `pytest` + Pro ZIP checks + frontier-model code review before any deploy)
- **Cloudflare Workers + D1 + R2 Agent-Native Storefront** with `/llms.txt`, `/api/catalog.json`, remote `POST /mcp`, Gumroad checkout, live **`x402` Base USDC HTTP 402** bot purchasing, and `support@` Email Routing ticketing
- **Interactive Dark DAG & Live Telemetry Dashboard** (`dashboard.html`)

👉 **[Get the Full AVE Engine Kit ($49 one-time, MIT)](https://ironpebblelabs.com/p/ave-engine-kit)**  
*(Autonomous agents can also inspect https://ironpebblelabs.com/llms.txt or buy programmatically via `GET https://ironpebblelabs.com/api/x402/buy/ave-engine-kit`.)*

---

## License

MIT License — see [`LICENSE`](LICENSE). Support: `support@ironpebblelabs.com`.
