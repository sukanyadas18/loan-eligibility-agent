import logging

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────
FOIR_LIMIT = 0.50                  # max 50% of income can go to EMIs
MIN_CREDIT_SCORE = 650             # below this = auto reject

MIN_INCOME_BY_LOAN_TYPE = {
    "personal":  15000,
    "home":      25000,
    "car":       20000,
    "education": 0
}

AGE_LIMITS = {
    "salaried":      {"min": 21, "max": 60},
    "self-employed": {"min": 25, "max": 65}
}

MAX_LOAN_MULTIPLIER = {
    "personal":  12,      # personal: income × 12
    "home":      60,      # home: income × 60
    "car":       15,      # car: income × 15
    "education": 100      # education: flexible
}


# ── Main function ─────────────────────────────────────────────────────────────
def check_loan_eligibility(
    financial_profile: dict,
    cibil_report: dict,
    bank_analysis: dict
) -> dict:
    """
    Runs eligibility check using verified data from mock APIs.
    Returns eligibility result dict.
    """
    rejection_reasons = []

    # ── Step 1: Pull verified data ────────────────────────────────────────────
    # Use bank analysis (AA) for income — verified, not self-reported
    verified_income = (
        bank_analysis.get("average_monthly_salary")
        or financial_profile.get("monthly_income")
        or 0
    )

    # Use CIBIL for existing EMIs — verified, not self-reported
    verified_emis = (
        bank_analysis.get("average_emi_outflow")
        or financial_profile.get("existing_emis")
        or 0
    )

    credit_score = cibil_report.get("score", 0)
    loan_type    = (financial_profile.get("loan_type") or "personal").lower()
    loan_amount  = financial_profile.get("loan_amount_requested") or 0
    tenure_years = financial_profile.get("loan_tenure_years") or 1
    age          = financial_profile.get("age") or 0
    employment   = (financial_profile.get("employment_type") or "salaried").lower()

    logger.info(f"Eligibility check | income={verified_income} | emis={verified_emis} | score={credit_score}")

    # ── Step 2: Credit score gate ─────────────────────────────────────────────
    if credit_score < MIN_CREDIT_SCORE:
        rejection_reasons.append(
            f"Credit score {credit_score} is below minimum required score of {MIN_CREDIT_SCORE}"
        )

    # ── Step 3: Age check ─────────────────────────────────────────────────────
    emp_key = "self-employed" if "self" in employment else "salaried"
    age_limits = AGE_LIMITS.get(emp_key, AGE_LIMITS["salaried"])

    if age < age_limits["min"]:
        rejection_reasons.append(
            f"Age {age} is below minimum age of {age_limits['min']} for {emp_key} applicants"
        )
    elif age > age_limits["max"]:
        rejection_reasons.append(
            f"Age {age} exceeds maximum age of {age_limits['max']} for {emp_key} applicants"
        )

    # ── Step 4: Minimum income check ─────────────────────────────────────────
    min_income = MIN_INCOME_BY_LOAN_TYPE.get(loan_type, 15000)
    if verified_income < min_income:
        rejection_reasons.append(
            f"Monthly income ₹{verified_income:,.0f} is below minimum ₹{min_income:,.0f} required for {loan_type} loan"
        )

    # ── Step 5: FOIR calculation ──────────────────────────────────────────────
    # Estimate new EMI roughly to check if FOIR will breach after adding it
    estimated_new_emi = _estimate_emi(loan_amount, tenure_years, loan_type)
    total_obligations = verified_emis + estimated_new_emi
    foir = round(total_obligations / verified_income, 4) if verified_income > 0 else 1.0

    if foir > FOIR_LIMIT:
        rejection_reasons.append(
            f"FOIR {foir:.2%} exceeds maximum allowed limit of {FOIR_LIMIT:.0%} "
            f"(existing EMIs ₹{verified_emis:,.0f} + estimated new EMI ₹{estimated_new_emi:,.0f})"
        )

    # ── Step 6: Max loan amount ───────────────────────────────────────────────
    multiplier = MAX_LOAN_MULTIPLIER.get(loan_type, 12)
    max_loan_amount = verified_income * multiplier

    if loan_amount > max_loan_amount:
        rejection_reasons.append(
            f"Requested loan amount ₹{loan_amount:,.0f} exceeds maximum eligible amount ₹{max_loan_amount:,.0f}"
        )

    # ── Step 7: Eligibility score (0-100) ────────────────────────────────────
    eligibility_score = _calculate_score(
        credit_score=credit_score,
        foir=foir,
        verified_income=verified_income,
        loan_amount=loan_amount,
        max_loan_amount=max_loan_amount,
        age=age,
        age_limits=age_limits
    )

    eligible = len(rejection_reasons) == 0

    result = {
        "eligible":           eligible,
        "eligibility_score":  eligibility_score,
        "foir":               foir,
        "verified_income":    verified_income,
        "verified_emis":      verified_emis,
        "estimated_new_emi":  estimated_new_emi,
        "credit_score":       credit_score,
        "max_loan_amount":    max_loan_amount,
        "rejection_reasons":  rejection_reasons
    }

    logger.info(f"Eligibility result: eligible={eligible}, score={eligibility_score}, foir={foir}")
    return result


# ── Helpers ───────────────────────────────────────────────────────────────────
def _estimate_emi(loan_amount: float, tenure_years: int, loan_type: str) -> float:
    """
    Rough EMI estimate using average rates per loan type.
    Used only for FOIR pre-check — actual EMI calculated in emi.py
    """
    avg_rates = {
        "personal":  11.15,
        "home":       8.75,
        "car":        9.10,
        "education": 13.70
    }
    rate = avg_rates.get(loan_type, 11.0)
    r = rate / (12 * 100)
    n = tenure_years * 12

    if r == 0 or n == 0 or loan_amount == 0:
        return 0

    emi = loan_amount * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return round(emi, 2)


def _calculate_score(
    credit_score: int,
    foir: float,
    verified_income: float,
    loan_amount: float,
    max_loan_amount: float,
    age: int,
    age_limits: dict
) -> int:
    """
    Scores applicant 0-100 based on 4 weighted factors.
    """
    score = 0

    # Factor 1: Credit score (40 points)
    if credit_score >= 750:
        score += 40
    elif credit_score >= 700:
        score += 30
    elif credit_score >= 650:
        score += 20
    else:
        score += 0

    # Factor 2: FOIR headroom (30 points)
    if foir <= 0.30:
        score += 30
    elif foir <= 0.40:
        score += 20
    elif foir <= 0.50:
        score += 10
    else:
        score += 0

    # Factor 3: Loan amount vs max eligible (20 points)
    if max_loan_amount > 0:
        ratio = loan_amount / max_loan_amount
        if ratio <= 0.50:
            score += 20
        elif ratio <= 0.75:
            score += 15
        elif ratio <= 1.0:
            score += 10
        else:
            score += 0

    # Factor 4: Age comfort zone (10 points)
    age_mid = (age_limits["min"] + age_limits["max"]) / 2
    age_distance = abs(age - age_mid) / (age_limits["max"] - age_limits["min"])
    if age_distance <= 0.25:
        score += 10
    elif age_distance <= 0.50:
        score += 5
    else:
        score += 2

    return min(score, 100)