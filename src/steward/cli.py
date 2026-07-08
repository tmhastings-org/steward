"""Steward command-line interface.

Commands:

    steward claim <setup-token>          Exchange a SimpleFIN setup token
    steward import simplefin [--days N]  Sync bank transactions to staging
    steward import wise --start --end    Sync Wise statements to staging
    steward import chase-csv FILE --account ACCOUNT
    steward status                       Staging inbox summary
"""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

import httpx

from steward.config import ConfigError, load_config, permission_warnings
from steward.importers import chase_csv, simplefin, wise
from steward.importers.staging import STAGING_FILENAME, collect_import_ids, write_staged


def _ledger_dir(args, config) -> Path:
    if args.ledger:
        return Path(args.ledger).expanduser()
    return config.ledger_dir


def _year_files(ledger_dir: Path) -> list[Path]:
    return sorted((ledger_dir / "ledger").glob("*.beancount"))


def _report(written: int, skipped: int, ledger_dir: Path) -> None:
    print(f"staged {written} new transaction(s), skipped {skipped} already imported")
    if written:
        print(f"review them in {ledger_dir / STAGING_FILENAME}")


def cmd_claim(args) -> int:
    token = args.setup_token
    if token is None:
        # Reading from stdin keeps the token out of shell history and ps output.
        token = input("Paste SimpleFIN setup token: ").strip()
    try:
        access_url = simplefin.claim_access_url(token)
    except httpx.HTTPStatusError as exc:
        # Never echo the claim URL (it embeds the one-time token).
        print(
            f"error: SimpleFIN claim failed (HTTP {exc.response.status_code}). "
            "Setup tokens are single-use — generate a fresh one and retry.",
            file=sys.stderr,
        )
        return 1
    print("SimpleFIN access URL claimed. Store it in your config file")
    print("(~/.config/steward/config.toml, chmod 600) under [simplefin] access_url.")
    print("It is shown once and is a read-only credential — treat it like a password:")
    print()
    print(access_url)
    return 0


def cmd_import_simplefin(args, config) -> int:
    ledger_dir = _ledger_dir(args, config)
    since = datetime.date.today() - datetime.timedelta(days=args.days)
    payload = simplefin.fetch_accounts(config.simplefin_access_url, start_date=since)
    transactions, unmapped = simplefin.normalize(payload, config.simplefin_accounts)
    for name in unmapped:
        print(f"note: unmapped account skipped: {name} — add it to [simplefin.accounts]")
    written, skipped = write_staged(
        ledger_dir, transactions, dedupe_against=_year_files(ledger_dir)
    )
    _report(written, skipped, ledger_dir)
    return 0


def cmd_import_wise(args, config) -> int:
    ledger_dir = _ledger_dir(args, config)
    start = datetime.date.fromisoformat(args.start)
    end = datetime.date.fromisoformat(args.end)
    client = wise.WiseClient(config.wise_api_token)
    profile_id = config.wise_profile_id
    balance_accounts = config.wise_balance_accounts
    if not balance_accounts:
        raise ConfigError("[wise.balances] is empty — map currencies to Beancount accounts")

    transactions = []
    for balance in client.balances(profile_id):
        currency = balance.get("currency", "")
        account = balance_accounts.get(currency)
        if account is None:
            print(f"note: Wise {currency} balance skipped — not in [wise.balances]")
            continue
        statement = client.balance_statement(profile_id, balance["id"], currency, start, end)
        transactions.extend(wise.normalize_statement(statement, account))
    written, skipped = write_staged(
        ledger_dir, transactions, dedupe_against=_year_files(ledger_dir)
    )
    _report(written, skipped, ledger_dir)
    return 0


def cmd_import_chase_csv(args, config) -> int:
    ledger_dir = _ledger_dir(args, config)
    text = Path(args.file).read_text(encoding="utf-8-sig")
    transactions = chase_csv.parse(text, args.account)
    written, skipped = write_staged(
        ledger_dir, transactions, dedupe_against=_year_files(ledger_dir)
    )
    _report(written, skipped, ledger_dir)
    return 0


def cmd_status(args, config) -> int:
    ledger_dir = _ledger_dir(args, config)
    staging = ledger_dir / STAGING_FILENAME
    if not staging.exists():
        print("staging inbox: empty (no staging file)")
        return 0
    count = len(collect_import_ids([staging]))
    print(f"staging inbox: {count} transaction(s) awaiting categorization")
    print(f"file: {staging}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="steward")
    parser.add_argument("--config", help="path to config.toml (default: $STEWARD_CONFIG or ~/.config/steward/config.toml)")
    parser.add_argument("--ledger", help="ledger directory (default: ledger_dir from config)")
    sub = parser.add_subparsers(dest="command", required=True)

    claim = sub.add_parser("claim", help="exchange a SimpleFIN setup token for an access URL")
    claim.add_argument(
        "setup_token",
        nargs="?",
        default=None,
        help="omit to be prompted (keeps the token out of shell history)",
    )

    imp = sub.add_parser("import", help="import transactions into staging")
    imp_sub = imp.add_subparsers(dest="importer", required=True)

    imp_sub.add_parser("simplefin", help="sync bank transactions via SimpleFIN Bridge") \
        .add_argument("--days", type=int, default=30, help="lookback window (default 30)")

    wise_p = imp_sub.add_parser("wise", help="sync Wise balance statements")
    wise_p.add_argument("--start", required=True, help="YYYY-MM-DD")
    wise_p.add_argument("--end", required=True, help="YYYY-MM-DD")

    csv_p = imp_sub.add_parser("chase-csv", help="import a Chase business checking CSV export")
    csv_p.add_argument("file")
    csv_p.add_argument("--account", required=True, help="target account, e.g. Assets:Bank:Checking")

    sub.add_parser("status", help="show the staging inbox")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "claim":
            return cmd_claim(args)
        config = load_config(Path(args.config) if args.config else None)
        for warning in permission_warnings(config.path):
            print(warning, file=sys.stderr)
        if args.command == "import":
            if args.importer == "simplefin":
                return cmd_import_simplefin(args, config)
            if args.importer == "wise":
                return cmd_import_wise(args, config)
            if args.importer == "chase-csv":
                return cmd_import_chase_csv(args, config)
        if args.command == "status":
            return cmd_status(args, config)
        raise AssertionError("unreachable")
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
