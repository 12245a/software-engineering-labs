"""Fuzz the desktop application's ticket-price input parser."""

from decimal import Decimal, InvalidOperation

from hypothesis import given, settings, strategies as st

from app import Desktop
from ticketing import RuleError


price_inputs = st.one_of(
    st.text(max_size=64),
    st.from_regex(r"[+-]?[0-9]{1,6}\.[0-9]{1,60}", fullmatch=True),
)


@settings(max_examples=1000, deadline=None, derandomize=True, database=None)
@given(raw_price=price_inputs)
def test_price_is_exact_or_rejected(raw_price):
    """Accept only prices that can be expressed exactly in cents."""
    try:
        cents = Desktop.parse_price(raw_price)
    except (InvalidOperation, RuleError):
        return

    assert Decimal(f"{cents}e-2") == Decimal(raw_price.strip())


@settings(max_examples=1000, deadline=None, derandomize=True, database=None)
@given(exponent=st.integers(min_value=999_998, max_value=1_000_100))
def test_extreme_exponent_is_rejected_normally(exponent):
    """Exponent overflow must be handled like invalid form input."""
    try:
        Desktop.parse_price(f"1e{exponent}")
    except (InvalidOperation, RuleError):
        return
    raise AssertionError("Accepted an amount above the database's price range")


@settings(max_examples=1000, deadline=None, derandomize=True, database=None)
@given(cents=st.integers(min_value=0, max_value=2**63 - 1))
def test_valid_cent_amount_round_trips(cents):
    """Check that valid SQLite integers are accepted without rounding."""
    whole, fractional = divmod(cents, 100)
    assert Desktop.parse_price(f"{whole}.{fractional:02d}") == cents
