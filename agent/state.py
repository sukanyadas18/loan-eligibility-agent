from typing import TypedDict, Optional, List


class AgentState(TypedDict):
    # ── Form Input ────────────────────────────────────────────────────────────
    name:              str
    pan:               str
    aadhaar:           Optional[str]
    loan_type:         str        # personal / home / car / education
    loan_amount:       float
    loan_tenure_years: int
    consent:           bool

    # ── KYC Verification ─────────────────────────────────────────────────────
    kyc_result:        Optional[dict]   # sandbox.co.in PAN + Aadhaar response

    # ── Financial Profile ─────────────────────────────────────────────────────
    financial_profile: Optional[dict]
    # fields inside:
    #   name, age, employment_type, loan_type,
    #   loan_amount_requested, loan_tenure_years,
    #   monthly_income (from bank), existing_emis (from CIBIL)

    # ── Enrichment from Mock APIs ─────────────────────────────────────────────
    cibil_report:      Optional[dict]   # credit score + active loans + EMIs
    bank_analysis:     Optional[dict]   # verified salary + spending pattern
    employment_data:   Optional[dict]   # employer + employment type

    # ── Eligibility ───────────────────────────────────────────────────────────
    eligibility_result: Optional[dict]
    # fields inside:
    #   eligible, eligibility_score, foir,
    #   max_loan_amount, rejection_reasons
    #   verified_income, verified_emis, credit_score

    # ── Output ────────────────────────────────────────────────────────────────
    loan_suggestions:  Optional[List[dict]]
    emi_breakdown:     Optional[dict]
    final_report:      Optional[str]

    # ── Error ─────────────────────────────────────────────────────────────────
    error:             Optional[str]