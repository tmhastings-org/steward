"""Tests for the importer pipeline: normalize → stage → dedupe.

All fixture data is synthetic. No network calls anywhere in this suite.
"""

import datetime
from decimal import Decimal
from pathlib import Path

from steward.importers import chase_csv, simplefin, wise
from steward.importers.staging import (
    UNCATEGORIZED_ACCOUNT,
    collect_import_ids,
    render_entry,
    write_staged,
)

SIMPLEFIN_PAYLOAD = {
    "accounts": [
        {
            "id": "ACT-1001",
            "name": "Example Checking",
            "currency": "USD",
            "transactions": [
                {
                    "id": "TXN-1",
                    "posted": 1756684800,  # 2025-09-01 UTC
                    "amount": "-45.67",
                    "description": "CLOUD HOSTING INC",
                    "payee": "Cloud Hosting",
                },
                {
                    "id": "TXN-2",
                    "posted": 1756771200,
                    "amount": "100.00",
                    "description": "ONLINE DONATION",
                },
            ],
        },
        {"id": "ACT-9999", "name": "Unmapped Savings", "currency": "USD", "transactions": []},
    ]
}

WISE_STATEMENT = {
    "transactions": [
        {
            "type": "CREDIT",
            "date": "2026-08-02T14:31:00Z",
            "amount": {"value": 315000.00, "currency": "USD"},
            "totalFees": {"value": 1250.00, "currency": "USD"},
            "details": {"type": "CONVERSION", "description": "Converted 250000 GBP to USD"},
            "exchangeDetails": {
                "rate": 1.2650,
                "fromAmount": {"value": 250000.00, "currency": "GBP"},
            },
            "referenceNumber": "CONV-777",
        },
        {
            "type": "DEBIT",
            "date": "2026-08-20T09:00:00Z",
            "amount": {"value": -6000.00, "currency": "USD"},
            "details": {"type": "TRANSFER", "description": "CTO invoice 2026-08"},
            "referenceNumber": "TRANSFER-888",
        },
    ]
}

CHASE_CSV = """\
Details,Posting Date,Description,Amount,Type,Balance,Check or Slip #
DEBIT,08/20/2026,WISE INC PAYMENT,-6032.50,ACH_DEBIT,308967.50,
CREDIT,08/02/2026,"WIRE IN, EXAMPLE TRUST",315000.00,WIRE_INCOMING,315000.00,
"""


def test_simplefin_normalize_maps_and_reports_unmapped():
    txns, unmapped = simplefin.normalize(
        SIMPLEFIN_PAYLOAD, {"ACT-1001": "Assets:Bank:Checking"}
    )
    assert len(txns) == 2
    assert txns[0].account == "Assets:Bank:Checking"
    assert txns[0].amount == Decimal("-45.67")
    assert txns[0].import_id == "simplefin:ACT-1001:TXN-1"
    assert len(unmapped) == 1 and "ACT-9999" in unmapped[0]


def test_simplefin_credentials_split_out_of_url():
    bare, auth = simplefin.split_credentials(
        "https://alice:s3cret@bridge.simplefin.org/simplefin"
    )
    assert bare == "https://bridge.simplefin.org/simplefin"
    assert auth == ("alice", "s3cret")
    assert "s3cret" not in bare


def test_wise_normalize_captures_fx_documentation():
    txns = wise.normalize_statement(WISE_STATEMENT, "Assets:Bank:Wise:USD")
    assert len(txns) == 2
    conversion = txns[0]
    assert conversion.amount == Decimal("315000.0")
    assert conversion.fx is not None
    assert conversion.fx.source_amount == Decimal("250000.0")
    assert conversion.fx.source_currency == "GBP"
    assert conversion.fx.rate == Decimal("1.265")
    assert conversion.fx.fee == Decimal("1250.0")
    assert txns[1].fx is None
    assert txns[1].date == datetime.date(2026, 8, 20)


def test_chase_csv_parses_and_fingerprints_stably():
    once = chase_csv.parse(CHASE_CSV, "Assets:Bank:Checking")
    twice = chase_csv.parse(CHASE_CSV, "Assets:Bank:Checking")
    assert len(once) == 2
    assert once[0].amount == Decimal("-6032.50")
    assert once[1].memo == "WIRE IN, EXAMPLE TRUST"
    assert [t.external_id for t in once] == [t.external_id for t in twice]


def test_chase_csv_rejects_foreign_format():
    try:
        chase_csv.parse("Date,Sum\n01/01/2026,5\n", "Assets:Bank:Checking")
        raise AssertionError("should have raised")
    except ValueError as exc:
        assert "missing columns" in str(exc)


def test_render_entry_escapes_and_balances():
    txns = wise.normalize_statement(WISE_STATEMENT, "Assets:Bank:Wise:USD")
    text = render_entry(txns[0])
    assert text.startswith("2026-08-02 ! ")
    assert 'import-id: "wise:CONV-777"' in text
    assert 'fx-rate: "1.265"' in text
    assert UNCATEGORIZED_ACCOUNT in text


def test_write_staged_is_idempotent(tmp_path: Path):
    txns, _ = simplefin.normalize(SIMPLEFIN_PAYLOAD, {"ACT-1001": "Assets:Bank:Checking"})

    written, skipped = write_staged(tmp_path, txns)
    assert (written, skipped) == (2, 0)

    written, skipped = write_staged(tmp_path, txns)
    assert (written, skipped) == (0, 2)

    staged = (tmp_path / "staging.beancount").read_text()
    assert staged.count("import-id") == 2


def test_dedupe_sees_ids_already_booked_in_year_files(tmp_path: Path):
    year_file = tmp_path / "2026.beancount"
    year_file.write_text(
        """
2026-09-01 * "Cloud Hosting" "categorized already"
  import-id: "simplefin:ACT-1001:TXN-1"
  Expenses:Technology  45.67 USD
  Assets:Bank:Checking  -45.67 USD
"""
    )
    assert collect_import_ids([year_file]) == {"simplefin:ACT-1001:TXN-1"}

    txns, _ = simplefin.normalize(SIMPLEFIN_PAYLOAD, {"ACT-1001": "Assets:Bank:Checking"})
    written, skipped = write_staged(tmp_path, txns, dedupe_against=[year_file])
    assert (written, skipped) == (1, 1)
