from dataclasses import dataclass


@dataclass
class MortgageImpact:
    balance: float
    current_rate_pct: float
    new_rate_pct: float
    remaining_years: float

    current_monthly_payment: float
    new_monthly_payment: float
    monthly_change: float
    annual_change: float


def calculate_monthly_payment(
    balance: float,
    annual_rate_pct: float,
    remaining_years: float,
) -> float:
    if balance <= 0:
        raise ValueError(
            "Mortgage balance must be positive."
        )

    if remaining_years <= 0:
        raise ValueError(
            "Remaining years must be positive."
        )

    if annual_rate_pct < 0:
        raise ValueError(
            "Interest rate cannot be negative."
        )

    number_of_payments = int(
        remaining_years * 12
    )

    monthly_rate = (
        annual_rate_pct
        / 100
        / 12
    )

    if monthly_rate == 0:
        return (
            balance / number_of_payments
        )

    payment = (
        balance
        * monthly_rate
        * (1 + monthly_rate)
        ** number_of_payments
        / (
            (1 + monthly_rate)
            ** number_of_payments
            - 1
        )
    )

    return payment


def calculate_mortgage_impact(
    balance: float,
    current_rate_pct: float,
    remaining_years: float,
    rate_change_pct_points: float,
) -> MortgageImpact:
    new_rate_pct = (
        current_rate_pct
        + rate_change_pct_points
    )

    if new_rate_pct < 0:
        raise ValueError(
            "Resulting interest rate "
            "cannot be negative."
        )

    current_payment = (
        calculate_monthly_payment(
            balance=balance,
            annual_rate_pct=current_rate_pct,
            remaining_years=remaining_years,
        )
    )

    new_payment = (
        calculate_monthly_payment(
            balance=balance,
            annual_rate_pct=new_rate_pct,
            remaining_years=remaining_years,
        )
    )

    monthly_change = (
        new_payment
        - current_payment
    )

    return MortgageImpact(
        balance=balance,
        current_rate_pct=current_rate_pct,
        new_rate_pct=new_rate_pct,
        remaining_years=remaining_years,
        current_monthly_payment=current_payment,
        new_monthly_payment=new_payment,
        monthly_change=monthly_change,
        annual_change=monthly_change * 12,
    )