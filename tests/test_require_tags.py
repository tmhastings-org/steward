"""Tests for the require_tags validation plugin."""

from beancount import loader

PREAMBLE = """
option "operating_currency" "USD"
plugin "steward.plugins.require_tags" "{
    'region_required_prefixes': ['Expenses:International'],
}"

2026-01-01 custom "steward-fund" "example-grant" "restricted"

2026-01-01 open Assets:Bank:Checking            USD
2026-01-01 open Income:Contributions:Individuals USD
2026-01-01 open Income:Grants:Institutional      USD,GBP
2026-01-01 open Expenses:Office                  USD
2026-01-01 open Expenses:International:Contractors USD
"""


def load(body: str):
    _, errors, _ = loader.load_string(PREAMBLE + body)
    # Filter to our plugin's errors only (ignore unrelated loader noise).
    return [e for e in errors if "metadata" in e.message or "not declared" in e.message
            or "not one of" in e.message]


def test_fully_tagged_transaction_passes():
    errors = load("""
2026-02-01 * "Coffee shop" "Board meeting supplies"
  Expenses:Office        25.00 USD
    function: "mgmt-general"
    fund: "unrestricted"
  Assets:Bank:Checking  -25.00 USD
""")
    assert errors == []


def test_transaction_level_metadata_fallback():
    errors = load("""
2026-02-01 * "Coffee shop" "Board meeting supplies"
  function: "mgmt-general"
  fund: "unrestricted"
  Expenses:Office        25.00 USD
  Assets:Bank:Checking  -25.00 USD
""")
    assert errors == []


def test_missing_function_fails():
    errors = load("""
2026-02-01 * "Coffee shop"
  Expenses:Office        25.00 USD
    fund: "unrestricted"
  Assets:Bank:Checking  -25.00 USD
""")
    assert any("'function'" in e.message for e in errors)


def test_invalid_function_value_fails():
    errors = load("""
2026-02-01 * "Coffee shop"
  Expenses:Office        25.00 USD
    function: "programs"
    fund: "unrestricted"
  Assets:Bank:Checking  -25.00 USD
""")
    assert any("not one of" in e.message for e in errors)


def test_missing_fund_fails():
    errors = load("""
2026-02-01 * "Coffee shop"
  Expenses:Office        25.00 USD
    function: "mgmt-general"
  Assets:Bank:Checking  -25.00 USD
""")
    assert any("'fund'" in e.message for e in errors)


def test_undeclared_fund_fails():
    errors = load("""
2026-02-01 * "Coffee shop"
  Expenses:Office        25.00 USD
    function: "mgmt-general"
    fund: "mystery-grant"
  Assets:Bank:Checking  -25.00 USD
""")
    assert any("not declared" in e.message for e in errors)


def test_declared_restricted_fund_passes():
    errors = load("""
2026-02-01 * "Cloud hosting" "Program infrastructure"
  Expenses:Office        50.00 USD
    function: "program"
    fund: "example-grant"
  Assets:Bank:Checking  -50.00 USD
""")
    assert errors == []


def test_contribution_without_donor_fails():
    errors = load("""
2026-02-01 * "Individual donation"
  Assets:Bank:Checking   100.00 USD
  Income:Contributions:Individuals  -100.00 USD
    fund: "unrestricted"
""")
    assert any("'donor'" in e.message for e in errors)


def test_contribution_with_donor_passes():
    errors = load("""
2026-02-01 * "Individual donation"
  Assets:Bank:Checking   100.00 USD
  Income:Contributions:Individuals  -100.00 USD
    fund: "unrestricted"
    donor: "smith-jane"
""")
    assert errors == []


def test_foreign_expense_without_region_fails():
    errors = load("""
2026-02-01 * "Contract developer invoice #12"
  Expenses:International:Contractors  5000.00 USD
    function: "program"
    fund: "example-grant"
  Assets:Bank:Checking               -5000.00 USD
""")
    assert any("'region'" in e.message for e in errors)


def test_foreign_expense_with_region_passes():
    errors = load("""
2026-02-01 * "Contract developer invoice #12"
  Expenses:International:Contractors  5000.00 USD
    function: "program"
    fund: "example-grant"
    region: "east-asia-pacific"
  Assets:Bank:Checking               -5000.00 USD
""")
    assert errors == []
