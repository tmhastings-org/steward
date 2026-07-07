# Your organization's ledger — PRIVATE

This directory is the template for your organization's financial ledger.
Copy it into a **private** git repository. It must never be committed to the
public Steward code repository.

```bash
cp -r ledger-template ~/my-org-ledger
cd ~/my-org-ledger
git init
git commit -am "Opening ledger"
```

## Layout

| File | Purpose |
|---|---|
| `main.beancount` | Entry point: options, plugin config, fund declarations, includes |
| `accounts.beancount` | Chart of accounts |
| `ledger/2026.beancount` | Transactions, one file per year (example entries — replace) |
| `receipts/` | Scanned source documents, referenced by `document:` metadata |

## Daily use

```bash
bean-check main.beancount     # validate — schema violations are errors
fava main.beancount           # browse in a web UI
```

Git history is your audit trail: commit every change, and every entry is
attributable to an author and a timestamp.

## Tagging rules (enforced by plugin — violations fail validation)

- Every expense posting: `function:` — one of `program`, `mgmt-general`, `fundraising`
- Every income/expense posting: `fund:` — `unrestricted` or a declared `steward-fund`
- Every contribution/grant income posting: `donor:` — a stable donor id
- Every posting under a foreign prefix (default `Expenses:International`): `region:` —
  a Form 990 Schedule F region slug, e.g. `east-asia-pacific`, `europe`
