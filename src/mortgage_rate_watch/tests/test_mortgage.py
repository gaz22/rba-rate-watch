import pytest

from mortgage_rate_watch.mortgage.calculator import (
    calculate_monthly_payment,
    calculate_mortgage_impact,
)


def test_payment_increases_when_rate_rises() -> None:
    result = calculate_mortgage_impact(
        balance=500_000,
        current_rate_pct=6.0,
        remaining_years=25,
        rate_change_pct_points=0.25,
    )

    assert (
        result.new_monthly_payment
        > result.current_monthly_payment
    )

    assert result.monthly_change > 0


def test_payment_decreases_when_rate_falls() -> None:
    result = calculate_mortgage_impact(
        balance=500_000,
        current_rate_pct=6.0,
        remaining_years=25,
        rate_change_pct_points=-0.25,
    )

    assert (
        result.new_monthly_payment
        < result.current_monthly_payment
    )

    assert result.monthly_change < 0


def test_zero_rate() -> None:
    payment = calculate_monthly_payment(
        balance=120_000,
        annual_rate_pct=0,
        remaining_years=10,
    )

    assert payment == pytest.approx(
        1000,
    )


def test_invalid_balance() -> None:
    with pytest.raises(ValueError):
        calculate_monthly_payment(
            balance=0,
            annual_rate_pct=6.0,
            remaining_years=25,
        )


def test_invalid_remaining_years() -> None:
    with pytest.raises(ValueError):
        calculate_monthly_payment(
            balance=500_000,
            annual_rate_pct=6.0,
            remaining_years=0,
        )