import logging
import math

logger = logging.getLogger(__name__)


def calculate_emi_breakdown(
    principal: float,
    annual_rate: float,
    tenure_years: int
) -> dict:
    """
    Calculates complete EMI breakdown.
    EMI = P * r * (1+r)^n / ((1+r)^n - 1)
    Returns monthly EMI, totals, and year-wise amortization schedule.
    """
    try:
        logger.info(f"EMI calculation | principal={principal} | rate={annual_rate} | tenure={tenure_years}yrs")

        # ── Validate inputs ───────────────────────────────────────────────────
        if principal <= 0:
            raise ValueError("Principal must be greater than 0")
        if annual_rate <= 0:
            raise ValueError("Interest rate must be greater than 0")
        if tenure_years <= 0:
            raise ValueError("Tenure must be greater than 0")

        r = annual_rate / (12 * 100)   # monthly interest rate
        n = tenure_years * 12           # total number of months

        # ── EMI formula ───────────────────────────────────────────────────────
        emi = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
        emi = round(emi, 2)

        total_amount_payable = round(emi * n, 2)
        total_interest       = round(total_amount_payable - principal, 2)

        # ── Month-wise amortization ───────────────────────────────────────────
        amortization_schedule = _build_amortization(
            principal=principal,
            emi=emi,
            r=r,
            n=n,
            tenure_years=tenure_years
        )

        result = {
            "principal":              round(principal, 2),
            "annual_rate":            annual_rate,
            "tenure_years":           tenure_years,
            "tenure_months":          n,
            "monthly_emi":            emi,
            "total_amount_payable":   total_amount_payable,
            "total_interest":         total_interest,
            "interest_to_principal":  round((total_interest / principal) * 100, 2),
            "amortization_schedule":  amortization_schedule
        }

        logger.info(f"EMI result | monthly={emi} | total_interest={total_interest} | total={total_amount_payable}")
        return result

    except Exception as e:
        logger.error(f"EMI calculation failed: {e}", exc_info=True)
        return _empty_breakdown()


# ── Helpers ───────────────────────────────────────────────────────────────────
def _build_amortization(
    principal: float,
    emi: float,
    r: float,
    n: int,
    tenure_years: int
) -> list:
    """
    Builds year-wise amortization schedule.
    Each entry shows: year, principal paid, interest paid,
    total paid that year, and closing balance.
    """
    schedule = []
    balance = principal

    for year in range(1, tenure_years + 1):
        year_principal = 0
        year_interest  = 0
        months_in_year = 12

        # Last year may have fewer months if n % 12 != 0
        if year == tenure_years:
            months_in_year = n - (tenure_years - 1) * 12

        for month in range(months_in_year):
            if balance <= 0:
                break

            interest_component  = round(balance * r, 2)
            principal_component = round(emi - interest_component, 2)

            # Guard against overpayment in last month
            if principal_component > balance:
                principal_component = balance

            balance        = round(balance - principal_component, 2)
            year_principal = round(year_principal + principal_component, 2)
            year_interest  = round(year_interest + interest_component, 2)

        schedule.append({
            "year":              year,
            "principal_paid":    year_principal,
            "interest_paid":     year_interest,
            "total_paid":        round(year_principal + year_interest, 2),
            "closing_balance":   max(balance, 0)
        })

    return schedule


def _empty_breakdown() -> dict:
    return {
        "principal":             0,
        "annual_rate":           0,
        "tenure_years":          0,
        "tenure_months":         0,
        "monthly_emi":           0,
        "total_amount_payable":  0,
        "total_interest":        0,
        "interest_to_principal": 0,
        "amortization_schedule": []
    }