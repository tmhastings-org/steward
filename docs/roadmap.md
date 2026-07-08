# Roadmap

Sequenced so the books are usable from Phase 1; each phase adds automation,
not prerequisites.

## Phase 1 — Foundation ✅ (this release)
- [x] Nonprofit chart of accounts + ledger template
- [x] Fund / function / donor / region tagging schema
- [x] `require_tags` validation plugin (untagged postings fail validation)
- [x] Private-ledger template with worked examples of every pattern
- [x] Multi-arch Docker image + CI (amd64 + arm64, Python 3.11–3.13)
- [x] Fava-based ledger browsing

## Phase 2 — Importers (shipped except where noted)
- [x] Bank: SimpleFIN Bridge sync (read-only; `steward claim` / `steward import simplefin`)
- [x] Chase business checking CSV fallback for history gap-fill
- [x] Wise: balance statements with FX rate/fee documentation (`fx-*` metadata)
- [x] Staging inbox: idempotent imports, `import-id` dedupe, `steward status`
- [x] Config safety rails: refuses credentials inside git worktrees; permission warnings
- [ ] Payroll: provider report-export → monthly payroll journal (waiting on a real
      export file — importers are built against real formats, not guesses)
- [ ] Receipt/document attachment workflow (moves to Phase 4 with the UI)

## Phase 3 — Reports & monitors
- [ ] Statement of Financial Position / Activities / Functional Expenses / Cash Flows
- [ ] Grant budget-vs-actual and burn-down per installment
- [ ] Restricted-fund roll-forward
- [ ] Public support test monitor (rolling 5-year Schedule A, per-donor 2% caps, projection)
- [ ] Pledge receivable module: FX remeasurement entries, PV discount amortization
- [ ] Compliance calendar with lead-time reminders and retention tags
- [ ] Shadow payroll verification (recompute expected withholding, flag divergence)

## Phase 4 — Web layer
- [ ] Transaction categorization UI (import queue → guided tagging → commit)
- [ ] Dual-approval disbursement workflow (threshold-gated, logged)
- [ ] Role-based access: admin / approver / viewer
- [ ] Board dashboard: cash, budget vs actual, fund balances, runway, pledge-vs-cash

## Phase 5 — Deploy & polish
- [ ] Published multi-arch images (GHCR) on tagged releases
- [ ] One-command Cloudflare Tunnel setup guide
- [ ] Board-member onboarding docs
