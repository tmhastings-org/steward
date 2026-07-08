"""Enforce Steward's ledger tagging schema.

Every posting that feeds a compliance report must carry its report dimensions
as metadata *at entry time* — reconstructing them at year end is the failure
mode this plugin exists to prevent.

Rules enforced:

1. Every posting to an ``Expenses:`` account carries ``function`` metadata
   with a value in the allowed set (default: ``program``, ``mgmt-general``,
   ``fundraising``).  This is what makes the Statement of Functional Expenses
   (Form 990 Part IX) a report instead of a spring reconstruction project.

2. Every posting to an ``Expenses:`` or ``Income:`` account carries ``fund``
   metadata naming either ``unrestricted`` or a fund declared with a
   ``custom "steward-fund"`` directive.  This drives restricted/unrestricted
   net asset reporting (ASU 2016-14) and per-grant burn-down.

3. Every posting to a contribution income account (default prefixes
   ``Income:Contributions``, ``Income:Grants``) carries ``donor`` metadata.
   This drives Schedule B reporting and the public support test's per-donor
   2% cap — dimensions that cannot be recovered later from amounts alone.

4. Every posting to an account matching a configured foreign prefix carries
   ``region`` metadata (a Form 990 Schedule F region slug), so Schedule F
   Part I expenditure-by-region falls out of the books.

Metadata may live on the posting or, as a fallback, on the transaction.

Funds are declared in the ledger::

    2026-01-01 custom "steward-fund" "example-grant" "restricted"
    2026-01-01 custom "steward-fund" "general" "unrestricted"

Configuration (all keys optional) is a Python-literal dict::

    plugin "steward.plugins.require_tags" "{
        'functions': ['program', 'mgmt-general', 'fundraising'],
        'donor_required_prefixes': ['Income:Contributions', 'Income:Grants'],
        'region_required_prefixes': ['Expenses:International'],
    }"
"""

from __future__ import annotations

import ast
import collections

from beancount.core import data

__plugins__ = ("require_tags",)

ValidationError = collections.namedtuple("ValidationError", "source message entry")

DEFAULT_FUNCTIONS = ("program", "mgmt-general", "fundraising")
DEFAULT_DONOR_PREFIXES = ("Income:Contributions", "Income:Grants")
DEFAULT_REGION_PREFIXES = ()
ALWAYS_ALLOWED_FUNDS = ("unrestricted",)

FUND_DIRECTIVE = "steward-fund"


def _parse_config(config_str: str | None) -> dict:
    if not config_str:
        return {}
    parsed = ast.literal_eval(config_str)
    if not isinstance(parsed, dict):
        raise ValueError("require_tags config must be a dict literal")
    return parsed


def _meta(posting: data.Posting, entry: data.Transaction, key: str):
    """Posting metadata, falling back to transaction metadata."""
    if posting.meta and key in posting.meta:
        return posting.meta[key]
    if entry.meta and key in entry.meta:
        return entry.meta[key]
    return None


def _declared_funds(entries) -> set[str]:
    funds = set(ALWAYS_ALLOWED_FUNDS)
    for entry in entries:
        if isinstance(entry, data.Custom) and entry.type == FUND_DIRECTIVE:
            if entry.values:
                funds.add(str(entry.values[0].value))
    return funds


def require_tags(entries, options_map, config_str: str | None = None):
    """Validate the Steward tagging schema.  Returns (entries, errors)."""
    errors = []
    try:
        config = _parse_config(config_str)
    except (ValueError, SyntaxError) as exc:
        meta = data.new_metadata("<require_tags>", 0)
        return entries, [
            ValidationError(meta, f"require_tags: invalid plugin config: {exc}", None)
        ]

    functions = tuple(config.get("functions", DEFAULT_FUNCTIONS))
    donor_prefixes = tuple(config.get("donor_required_prefixes", DEFAULT_DONOR_PREFIXES))
    region_prefixes = tuple(config.get("region_required_prefixes", DEFAULT_REGION_PREFIXES))
    funds = _declared_funds(entries)

    for entry in entries:
        if not isinstance(entry, data.Transaction):
            continue
        for posting in entry.postings:
            account = posting.account

            if account.startswith("Expenses:"):
                function = _meta(posting, entry, "function")
                if function is None:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: missing 'function' metadata "
                            f"(one of: {', '.join(functions)})",
                            entry,
                        )
                    )
                elif str(function) not in functions:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: function '{function}' not one of: "
                            f"{', '.join(functions)}",
                            entry,
                        )
                    )

            if account.startswith(("Expenses:", "Income:")):
                fund = _meta(posting, entry, "fund")
                if fund is None:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: missing 'fund' metadata "
                            f"('unrestricted' or a declared steward-fund)",
                            entry,
                        )
                    )
                elif str(fund) not in funds:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: fund '{fund}' is not declared; add "
                            f'a \'custom "{FUND_DIRECTIVE}"\' directive for it',
                            entry,
                        )
                    )

            if account.startswith(donor_prefixes):
                if _meta(posting, entry, "donor") is None:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: missing 'donor' metadata "
                            f"(required for Schedule B and public support test)",
                            entry,
                        )
                    )

            if region_prefixes and account.startswith(region_prefixes):
                if _meta(posting, entry, "region") is None:
                    errors.append(
                        ValidationError(
                            entry.meta,
                            f"{account}: missing 'region' metadata "
                            f"(Form 990 Schedule F region slug)",
                            entry,
                        )
                    )

    return entries, errors
