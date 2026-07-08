"""Render normalized transactions into the staging ledger, idempotently.

Imported entries are *not* the books. They land in ``staging.beancount``:

- flagged ``!`` (pending review),
- balanced against ``Equity:Uncategorized``,
- carrying ``import-id`` metadata (the dedupe key) and, for conversions,
  ``fx-*`` metadata documenting rate and fees.

A human (or, in Phase 4, the categorization UI) moves each entry into the
year file by replacing the ``Equity:Uncategorized`` leg with real
income/expense postings plus the required fund/function/donor/region tags —
which the ``require_tags`` plugin then enforces. ``Equity:Uncategorized``
holding a zero balance is the "inbox empty" signal.
"""

from __future__ import annotations

from pathlib import Path

from beancount import loader
from beancount.core import data

from steward.importers.model import ImportedTransaction

STAGING_FILENAME = "staging.beancount"
UNCATEGORIZED_ACCOUNT = "Equity:Uncategorized"

STAGING_HEADER = """\
;; Steward staging area — imported transactions awaiting categorization.
;; PRIVATE DATA: this file belongs in your private ledger repository only.
;;
;; To book an entry: move it to the year file, replace the
;; Equity:Uncategorized leg with real income/expense postings, add the
;; required tags (fund/function/donor/region), and change the flag ! to *.
"""


def _quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render_entry(txn: ImportedTransaction) -> str:
    """Render one normalized transaction as a staged Beancount entry."""
    lines = [f"{txn.date.isoformat()} ! {_quote(txn.payee)} {_quote(txn.memo)}"]
    lines.append(f'  import-id: {_quote(txn.import_id)}')
    if txn.fx is not None:
        lines.append(f'  fx-source: {_quote(f"{txn.fx.source_amount} {txn.fx.source_currency}")}')
        lines.append(f'  fx-rate: {_quote(str(txn.fx.rate))}')
        if txn.fx.fee:
            lines.append(f'  fx-fee: {_quote(f"{txn.fx.fee} {txn.fx.fee_currency}")}')
    lines.append(f"  {txn.account}  {txn.amount} {txn.currency}")
    lines.append(f"  {UNCATEGORIZED_ACCOUNT}")
    return "\n".join(lines) + "\n"


def collect_import_ids(paths: list[Path]) -> set[str]:
    """Gather every import-id already present in the given Beancount files.

    Loader errors are tolerated (the staging file references accounts it
    doesn't open); entries still parse, which is all dedupe needs.
    """
    seen: set[str] = set()
    for path in paths:
        if not path.exists():
            continue
        entries, _errors, _options = loader.load_file(str(path))
        for entry in entries:
            if not isinstance(entry, data.Transaction):
                continue
            if entry.meta and "import-id" in entry.meta:
                seen.add(str(entry.meta["import-id"]))
            for posting in entry.postings:
                if posting.meta and "import-id" in posting.meta:
                    seen.add(str(posting.meta["import-id"]))
    return seen


def write_staged(
    ledger_dir: Path,
    transactions: list[ImportedTransaction],
    *,
    dedupe_against: list[Path] | None = None,
) -> tuple[int, int]:
    """Append new transactions to staging; skip already-imported ones.

    Returns (written, skipped_as_duplicate).
    """
    staging_path = ledger_dir / STAGING_FILENAME
    known_paths = [staging_path]
    if dedupe_against:
        known_paths.extend(dedupe_against)
    seen = collect_import_ids(known_paths)

    fresh = [t for t in sorted(transactions, key=lambda t: (t.date, t.import_id))
             if t.import_id not in seen]
    if fresh:
        is_new_file = not staging_path.exists()
        with staging_path.open("a", encoding="utf-8") as handle:
            if is_new_file:
                handle.write(STAGING_HEADER + "\n")
            for txn in fresh:
                handle.write("\n" + render_entry(txn))
    return len(fresh), len(transactions) - len(fresh)
