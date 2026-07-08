# Steward

**Open-source financial tracking and compliance for small US nonprofits.**

Steward is a web-based fund accounting and compliance system built for small 501(c)(3) organizations — the ones with one or two staff, a remote board, real grant money, and no budget for enterprise software. The code is public; your financial data never is.

> **AI to your books, auditor-grade paper trail.** Every transaction is tagged for fund, function, and region at entry — so your Form 990, your restricted-fund reporting, and your audit prep fall out of the ledger automatically instead of being reconstructed every spring.

## Why this exists

No open-source tool does US nonprofit fund accounting properly. Desktop accounting apps can't give a remote board real-time access; small-business web tools don't understand restricted funds or functional expense allocation; and the one prior art that gets it right — [Software Freedom Conservancy's Beancount-based books](https://sfconservancy.org/npoacct/) — is tooling for accountants, not for an executive director.

Steward is the missing layer: a [Beancount](https://beancount.github.io/) plain-text double-entry ledger as the system of record, wrapped in a web application that a non-accountant can operate and a board member can read.

## What it does

- **Double-entry fund accounting** — net assets with/without donor restrictions (ASU 2016-14), restriction release tracking, per-grant budget vs. actual and burn-down
- **Functional expense allocation** — every expense tagged program / management-general / fundraising at entry, enforced by a validation plugin; the Statement of Functional Expenses (Form 990 Part IX) is a report, not a project
- **990-ready reports** — Statement of Financial Position, Statement of Activities by net asset class, Statement of Functional Expenses, Statement of Cash Flows
- **Public support test monitor** — live rolling 5-year Schedule A computation with per-donor 2% caps, projected forward so drift is visible years before it matters
- **Multi-currency pledge receivables** — foreign-currency grant pledges revalued at period close (ASC 830), present-value discount amortization schedules
- **Dual-approval disbursements** — payments over a board-set threshold require a second authorized approver; approvals live in the immutable log
- **Compliance calendar** — filing deadlines (990, state registrations, W-8 re-collection, policy renewals) with lead-time reminders and per-record retention tags
- **Shadow payroll verification** — independently recomputes expected withholding from published tax tables and flags divergence from your payroll provider's filings. Steward does **not** compute or file payroll taxes — use a payroll provider; Steward audits them.
- **Importers** — bank transactions via SimpleFIN Bridge or CSV/OFX; payroll journals from provider report exports; Wise payment records with FX documentation
- **Board dashboard** — cash position, revenue vs. budget, restricted vs. unrestricted balances, grant burn-down, months of runway; read-only role
- **Immutable audit trail** — the ledger is plain text in a git repository; every change is a commit with an author and a timestamp

## What it deliberately is not

**A payroll tax engine.** No open-source software maintains current US federal + state withholding tables and files returns, and the liability model makes that a subscribe-don't-build problem. Steward ingests your payroll provider's report exports and independently verifies their arithmetic — it never replaces them.

**Legal or tax advice.** Steward makes your CPA's work fast and your compliance provable. It does not replace the CPA.

## Architecture: public code, private data

```
┌─────────────────────────────────────────────────────┐
│  Public repo (this one): application code            │
└─────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────┐
│  Private repo: your ledger (.beancount) + receipts   │
│  git history = audit trail + backup + change review  │
└─────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────┐
│  Private deployment: any Linux VPS, Raspberry Pi,    │
│  or container host — behind Cloudflare Access,       │
│  Tailscale, or your own auth proxy                   │
└─────────────────────────────────────────────────────┘
```

- **Web-based**: the only client is a browser — desktop, tablet, or phone
- **Runs anywhere**: any Linux distribution, macOS, or Windows, via Docker or `pip install`
- **All chipsets**: official images are multi-arch (`linux/amd64` + `linux/arm64`), tested on both in CI. ARM VPSes and Raspberry Pi are first-class deployment targets — typically the cheapest hosting there is
- **No database server**: SQLite + plain-text ledger files; migrating hosts is `git clone` and one file copy

## Quick start

```bash
# From source
git clone https://github.com/tmhastings-org/steward.git
cd steward
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

# Create your (private!) ledger from the template
cp -r ledger-template ~/my-org-ledger
cd ~/my-org-ledger && git init

# Validate the example ledger
cd -
.venv/bin/bean-check ~/my-org-ledger/main.beancount

# Run the test suite
.venv/bin/pytest
```

Docker and full deployment documentation: [docs/deployment.md](docs/deployment.md).

## Ledger conventions

Steward enforces its tagging schema with a Beancount plugin — transactions that don't carry the required metadata **fail validation**, so the ledger can't silently accumulate unreportable entries. See [docs/ledger-schema.md](docs/ledger-schema.md) for the full specification.

| Metadata | Required on | Values |
|---|---|---|
| `function` | every Expenses posting | `program`, `mgmt-general`, `fundraising` |
| `fund` | every Income/Expenses posting | `unrestricted` or a declared fund id (e.g. `example-grant`) |
| `region` | foreign-party postings | Form 990 Schedule F region slug (e.g. `east-asia-pacific`) |
| `donor` | contribution income | donor id — drives Schedule B and public support computation |

## Status

Early development. The ledger schema, validation plugin, and template are usable today; the web layer, importers, and report suite are being built in the open. See [docs/roadmap.md](docs/roadmap.md).

## License

[AGPL-3.0](LICENSE). Your ledger data is yours and never touches this license — it lives in your own private repository.
