# Importers

Imports flow into a **staging inbox** (`staging.beancount` in your private
ledger directory), flagged `!` and balanced against `Equity:Uncategorized`.
Nothing enters the real books until a human categorizes it with the required
tags. Every staged entry carries an `import-id`, so re-running any import is
idempotent — duplicates are skipped, never re-staged.

## Security model (read before connecting anything)

- **Credentials live in one place**: `~/.config/steward/config.toml`,
  `chmod 600`. Steward **refuses to load a config file that sits inside any
  git working tree** — a credential must never be one `git add -A` away from
  a repository, public or private.
- **All credentials are read-only.** A SimpleFIN access URL and a Wise API
  token can read transactions; neither can move money. Your actual bank
  credentials (Chase password, etc.) are never seen by Steward at all.
- Staged data is private financial data: `staging.beancount` belongs in your
  private ledger repo (and is gitignored in the code repo as a belt-and-
  suspenders measure).

## Config file

```toml
# ~/.config/steward/config.toml  (chmod 600)
ledger_dir = "/home/me/my-org-ledger"

[simplefin]
access_url = "https://…:…@bridge.simplefin.org/simplefin"   # from `steward claim`

[simplefin.accounts]
"ACT-example-id" = "Assets:Bank:Checking"

[wise]
api_token = "…"
profile_id = 12345

[wise.balances]
USD = "Assets:Bank:Wise:USD"
GBP = "Assets:Bank:Wise:GBP"
```

## Bank sync — SimpleFIN Bridge (Chase and most US institutions)

[SimpleFIN Bridge](https://bridge.simplefin.org/) ($15/yr) provides
read-only bank access built for self-hosted tools.

1. Create a Bridge account and connect your bank there (bank credentials are
   held by the Bridge's aggregator, not by Steward).
2. Generate a **setup token** in the Bridge UI.
3. `steward claim <setup-token>` — prints the permanent access URL **once**.
   Put it in the config file.
4. First run: `steward import simplefin --days 365` — unmapped accounts are
   listed with their ids; add them to `[simplefin.accounts]` and re-run.
5. Routine: `steward import simplefin` (30-day lookback; dedupe makes
   overlap harmless). `steward status` shows the inbox.

## Wise — balance statements with FX documentation

Wise payments (e.g., paying an overseas contractor, converting a foreign-
currency grant) need rate-and-fee documentation on the books (ASC 830).
The Wise importer captures it automatically: every conversion entry is
staged with `fx-source`, `fx-rate`, and `fx-fee` metadata.

1. Wise Business → Settings → API tokens → create a token. **Set the token
   to read-only if your plan offers the option**; either way, treat it as a
   secret and store it only in the config file.
2. Get your numeric profile id (shown in the API token screen or via the
   `/v2/profiles` endpoint).
3. Map each currency balance you hold to a Beancount account in
   `[wise.balances]`.
4. `steward import wise --start 2026-08-01 --end 2026-08-31`

The staged `fx-rate` is also your **conversion-cost audit**: compare it
against the mid-market rate for the same date to see exactly what any
conversion in the chain cost you.

## Chase CSV (fallback / history gap-fill)

For history predating your SimpleFIN connection:
Chase → account activity → download CSV, then

```
steward import chase-csv activity.csv --account Assets:Bank:Checking
```

Chase CSVs have no stable transaction ids; the dedupe key is a fingerprint
of date + amount + description + running balance. Overlapping ranges are
handled; two byte-identical same-day rows with the same running balance
would collide (vanishingly rare — the staging review catches it).

## Categorizing staged entries

Move each entry from `staging.beancount` into the year file, replace the
`Equity:Uncategorized` leg with the real income/expense postings, add the
required tags (`fund`, `function`, `donor`, `region`), and flip `!` to `*`.
`bean-check` passing and `Equity:Uncategorized` at zero = inbox clear.
(Phase 4 turns this into a guided web UI.)

## Payroll provider exports

Deliberately not yet implemented: importers are built against real export
files, not guessed formats. When the payroll account produces its first
report export, the importer gets written against it.
