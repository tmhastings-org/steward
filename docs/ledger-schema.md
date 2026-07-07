# Ledger schema

Steward's core design decision: **every compliance dimension is captured as
metadata at transaction entry, and the plugin makes omission a validation
error.** Nothing enters the books untagged, so year-end reporting is a query,
not a reconstruction.

## Dimensions

### `function` — functional expense class

Required on every `Expenses:` posting. One of:

| Value | Form 990 Part IX column |
|---|---|
| `program` | Program services |
| `mgmt-general` | Management & general |
| `fundraising` | Fundraising |

Natural class (salaries, professional fees, technology…) is the *account*;
function is *metadata*. A single paycheck split across functions is one
transaction with per-posting tags — see the payroll example in the template.
Shared-cost splits (an officer's salary, rent) need a documented allocation
basis (e.g., time records); keep that memo in the ledger repo.

### `fund` — net asset class / grant tracking

Required on every `Expenses:` and `Income:` posting. Either `unrestricted` or
a fund declared in the ledger:

```beancount
2026-01-01 custom "steward-fund" "uk-grant-2026" "restricted"
```

Fund reporting follows the fund-metadata model (as used by Software Freedom
Conservancy): a fund's net asset balance is the sum of its income minus the
sum of its expenses. Tagging a restricted-fund expense *is* the release from
restriction — the roll-forward report (beginning balance → additions →
releases → ending balance) is derived entirely from these tags.

### `donor` — contributor identity

Required on postings to contribution income accounts (default prefixes:
`Income:Contributions`, `Income:Grants`). A stable slug per donor
(`smith-jane`, `example-trust`). Drives:

- **Schedule B** — contributors over the $5,000 / 2% threshold
- **Public support test** — per-donor cumulative totals over the rolling
  5-year window, with the 2%-of-total-support cap per donor

Donor identity cannot be recovered from amounts later; capture it at entry.

### `region` — Form 990 Schedule F

Required on postings to configured foreign-party account prefixes. Use the
IRS Schedule F region names as slugs: `east-asia-pacific`, `europe`,
`sub-saharan-africa`, etc. Schedule F Part I (expenditures by region) is then
a sum over tags.

## Metadata placement

Tags may sit on the posting or on the transaction (posting wins). Put shared
values at transaction level, splits at posting level.

## Plugin configuration

```beancount
plugin "steward.plugins.require_tags" "{
    'functions': ['program', 'mgmt-general', 'fundraising'],
    'donor_required_prefixes': ['Income:Contributions', 'Income:Grants'],
    'region_required_prefixes': ['Expenses:International'],
}"
```

All keys optional; defaults shown except `region_required_prefixes`, which
defaults to empty (no region enforcement) until configured.

## Multi-currency grants

Record foreign-currency receipts at the USD your bank delivered, with the
effective rate as a price annotation (`-250000.00 GBP @ 1.26 USD`), and keep
the wire advice as the attached source document. Unconditional multi-year
pledges sit in `Assets:Receivables:Pledges` and are remeasured to USD at
period close (ASC 830) — the pledge-receivable module (roadmap) generates
those entries.
