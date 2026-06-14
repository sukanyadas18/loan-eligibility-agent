import logging
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

logger = logging.getLogger(__name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


# ── Groq narrative generator ──────────────────────────────────────────────────
def _generate_narrative(prompt: str) -> str:
    """Sends prompt to Groq and returns narrative text"""
    try:
        response = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a professional loan officer at an Indian bank. "
                        "Write clear, empathetic, and actionable loan assessment narratives. "
                        "Use simple English. Be specific with numbers. "
                        "Do not use markdown, bullet points, or headers. "
                        "Write in plain paragraphs only."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.4,
            max_tokens=500
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Groq narrative generation failed: {e}")
        return ""


# ── Eligibility summary narrative ─────────────────────────────────────────────
def _generate_eligibility_narrative(
    eligible: bool,
    profile: dict,
    eligibility: dict,
    cibil: dict
) -> str:
    name            = profile.get("name") or "the applicant"
    income          = eligibility.get("verified_income", 0)
    emis            = eligibility.get("verified_emis", 0)
    foir            = eligibility.get("foir", 0)
    score           = cibil.get("score", 0)
    loan_amount     = profile.get("loan_amount_requested", 0)
    loan_type       = profile.get("loan_type", "")
    eligibility_score = eligibility.get("eligibility_score", 0)
    rejection_reasons = eligibility.get("rejection_reasons", [])

    if eligible:
        prompt = f"""
Write a 3-4 sentence professional eligibility summary for a loan applicant.

Applicant details:
- Name: {name}
- Verified monthly income: ₹{income:,.0f} (from bank statement)
- Existing EMI obligations: ₹{emis:,.0f} (from CIBIL)
- FOIR: {foir:.2%}
- Credit score: {score} 
- Loan requested: ₹{loan_amount:,.0f} {loan_type} loan
- Eligibility score: {eligibility_score}/100

The applicant is ELIGIBLE. Write a positive, professional summary explaining 
why they qualify. Mention their strong financial indicators specifically.
"""
    else:
        reasons_text = " | ".join(rejection_reasons)
        prompt = f"""
Write a 3-4 sentence empathetic rejection explanation for a loan applicant.

Applicant details:
- Name: {name}
- Verified monthly income: ₹{income:,.0f} (from bank statement)
- Existing EMI obligations: ₹{emis:,.0f} (from CIBIL)
- FOIR: {foir:.2%}
- Credit score: {score}
- Loan requested: ₹{loan_amount:,.0f} {loan_type} loan
- Rejection reasons: {reasons_text}

Write an empathetic explanation of why the application was declined.
Be specific about which criteria were not met and what numbers need to improve.
Do NOT use the word "unfortunately". Be professional and respectful.
"""

    return _generate_narrative(prompt)


# ── Rejection advice narrative ─────────────────────────────────────────────────
def _generate_rejection_advice(
    eligibility: dict,
    cibil: dict,
    profile: dict
) -> str:
    rejection_reasons = eligibility.get("rejection_reasons", [])
    score             = cibil.get("score", 0)
    foir              = eligibility.get("foir", 0)
    income            = eligibility.get("verified_income", 0)
    loan_type         = profile.get("loan_type", "")
    reasons_text      = " | ".join(rejection_reasons)

    prompt = f"""
Write 3-4 sentences of specific, actionable advice for a loan applicant who was rejected.

Rejection reasons: {reasons_text}
Credit score: {score}
Current FOIR: {foir:.2%}
Verified income: ₹{income:,.0f}
Loan type requested: {loan_type}

Give concrete steps they can take to improve their eligibility.
Mention specific numbers where possible — e.g. "closing a loan worth X 
would reduce your FOIR by Y%". Be encouraging but realistic.
"""
    return _generate_narrative(prompt)


# ── Product recommendation narrative ──────────────────────────────────────────
def _generate_product_narrative(
    suggestions: list,
    profile: dict,
    emi: dict
) -> str:
    if not suggestions:
        return ""

    best    = suggestions[0]
    loan_amount = profile.get("loan_amount_requested", 0)
    tenure  = profile.get("loan_tenure_years", 0)
    monthly_emi = emi.get("monthly_emi", 0)
    total_interest = emi.get("total_interest", 0)

    products_text = ""
    for i, p in enumerate(suggestions, 1):
        products_text += (
            f"Option {i}: {p.get('product_name')} by {p.get('bank_name')} "
            f"at {p.get('interest_rate')}% p.a. | "
        )

    prompt = f"""
Write 3-4 sentences explaining why a specific loan product was recommended to an applicant.

Loan requested: ₹{loan_amount:,.0f} for {tenure} years
Best recommended product: {best.get('product_name')} by {best.get('bank_name')}
Interest rate: {best.get('interest_rate')}% p.a.
Monthly EMI: ₹{monthly_emi:,.0f}
Total interest payable: ₹{total_interest:,.0f}
Special features: {best.get('special_features')}
All options considered: {products_text}

Explain why this product is the best fit. Mention the interest savings 
compared to other options if relevant. Be specific with numbers.
"""
    return _generate_narrative(prompt)


# ── Main report generator ─────────────────────────────────────────────────────
def generate_report(state: dict) -> str:
    """
    Generates full eligibility report.
    Structured data formatted in Python.
    Narrative sections generated by Groq LLM.
    """
    try:
        profile     = state.get("financial_profile") or {}
        kyc         = state.get("kyc_result") or {}
        eligibility = state.get("eligibility_result") or {}
        suggestions = state.get("loan_suggestions") or []
        emi         = state.get("emi_breakdown") or {}
        cibil       = state.get("cibil_report") or {}
        employment  = state.get("employment_data") or {}

        eligible    = eligibility.get("eligible", False)
        now         = datetime.now().strftime("%d %B %Y, %I:%M %p")
        pan_data    = kyc.get("pan", {})
        aadhaar_data = kyc.get("aadhaar", {})

        lines = []

        # ── Header ────────────────────────────────────────────────────────────
        lines.append("=" * 60)
        lines.append("       LOAN ELIGIBILITY REPORT")
        lines.append("       Powered by AI Loan Eligibility Agent")
        lines.append("=" * 60)
        lines.append(f"Generated on : {now}")
        lines.append(f"Report ID    : RPT-{datetime.now().strftime('%Y%m%d%H%M%S')}")
        lines.append("")

        # ── Section 1: Applicant Profile ──────────────────────────────────────
        lines.append("─" * 60)
        lines.append("SECTION 1 — APPLICANT PROFILE")
        lines.append("─" * 60)
        lines.append(f"Name             : {profile.get('name') or pan_data.get('name') or 'N/A'}")
        lines.append(f"Age              : {profile.get('age') or 'N/A'} years")
        lines.append(f"Employment Type  : {(profile.get('employment_type') or 'N/A').title()}")
        lines.append(f"Employer         : {employment.get('employer_name') or employment.get('business_name') or 'N/A'}")
        lines.append(f"Designation      : {employment.get('designation') or 'N/A'}")
        lines.append("")

        # ── Section 2: KYC Verification ───────────────────────────────────────
        lines.append("─" * 60)
        lines.append("SECTION 2 — KYC VERIFICATION")
        lines.append("─" * 60)
        pan_verified     = "✓ Verified" if pan_data.get("verified") else "✗ Not Verified"
        aadhaar_verified = "✓ Verified" if aadhaar_data.get("verified") else "✗ Not Verified"
        pan_aadhaar_link = "✓ Linked" if pan_data.get("aadhaar_seeding") == "y" else "✗ Not Linked"
        lines.append(f"PAN Number       : {state.get('pan') or 'N/A'}  [{pan_verified}]")
        lines.append(f"Aadhaar          : XXXX-XXXX-XXXX  [{aadhaar_verified}]")
        lines.append(f"PAN-Aadhaar Link : {pan_aadhaar_link}")
        lines.append(f"Name on PAN      : {pan_data.get('name') or 'N/A'}")
        lines.append("")

        # ── Section 3: Financial Summary ──────────────────────────────────────
        lines.append("─" * 60)
        lines.append("SECTION 3 — FINANCIAL SUMMARY")
        lines.append("─" * 60)
        verified_income = eligibility.get("verified_income") or 0
        verified_emis   = eligibility.get("verified_emis") or 0
        lines.append(f"Monthly Income   : ₹{verified_income:,.0f}  [Verified via Bank Statement]")
        lines.append(f"Existing EMIs    : ₹{verified_emis:,.0f}  [Verified via CIBIL]")
        lines.append(f"Credit Score     : {cibil.get('score') or 'N/A'}  ({(cibil.get('score_band') or 'N/A').title()})")
        lines.append(f"Active Loans     : {len(cibil.get('active_loans') or [])}")
        lines.append(f"FOIR             : {eligibility.get('foir', 0):.2%}")
        lines.append("")
        lines.append(f"Loan Requested   : ₹{profile.get('loan_amount_requested', 0):,.0f}")
        lines.append(f"Loan Type        : {(profile.get('loan_type') or 'N/A').title()}")
        lines.append(f"Tenure           : {profile.get('loan_tenure_years') or 'N/A'} years")
        lines.append("")

        # ── Section 4: AI Eligibility Assessment ──────────────────────────────
        lines.append("─" * 60)
        lines.append("SECTION 4 — AI ELIGIBILITY ASSESSMENT")
        lines.append("─" * 60)

        if eligible:
            lines.append("STATUS           : ✅ ELIGIBLE FOR LOAN")
        else:
            lines.append("STATUS           : ❌ NOT ELIGIBLE FOR LOAN")

        lines.append(f"Eligibility Score: {eligibility.get('eligibility_score') or 0} / 100")
        lines.append(f"Max Loan Amount  : ₹{eligibility.get('max_loan_amount', 0):,.0f}")
        lines.append("")

        # Groq generated eligibility narrative
        logger.info("Generating eligibility narrative via Groq...")
        eligibility_narrative = _generate_eligibility_narrative(
            eligible=eligible,
            profile=profile,
            eligibility=eligibility,
            cibil=cibil
        )
        if eligibility_narrative:
            lines.append("AI Assessment:")
            lines.append(eligibility_narrative)
            lines.append("")

        # Rejection reasons + Groq advice
        if not eligible:
            lines.append("Rejection Reasons:")
            for i, reason in enumerate(eligibility.get("rejection_reasons") or [], 1):
                lines.append(f"  {i}. {reason}")
            lines.append("")

            logger.info("Generating rejection advice via Groq...")
            advice = _generate_rejection_advice(
                eligibility=eligibility,
                cibil=cibil,
                profile=profile
            )
            if advice:
                lines.append("How to Improve Your Eligibility:")
                lines.append(advice)
                lines.append("")

        # ── Section 5: Loan Products (eligible only) ──────────────────────────
        if eligible and suggestions:
            lines.append("─" * 60)
            lines.append("SECTION 5 — RECOMMENDED LOAN PRODUCTS")
            lines.append("─" * 60)

            # Groq product recommendation narrative
            logger.info("Generating product recommendation narrative via Groq...")
            product_narrative = _generate_product_narrative(
                suggestions=suggestions,
                profile=profile,
                emi=emi
            )
            if product_narrative:
                lines.append("AI Recommendation:")
                lines.append(product_narrative)
                lines.append("")

            for i, product in enumerate(suggestions, 1):
                lines.append(f"Option {i}: {product.get('product_name')}")
                lines.append(f"  Bank             : {product.get('bank_name')}")
                lines.append(f"  Interest Rate    : {product.get('interest_rate')}% p.a.")
                lines.append(f"  Monthly EMI      : ₹{product.get('monthly_emi', 0):,.0f}")
                lines.append(f"  Processing Fee   : {product.get('processing_fee')}")
                lines.append(f"  Max Tenure       : {product.get('max_tenure')} years")
                lines.append(f"  Special Features : {product.get('special_features')}")
                lines.append("")

        # ── Section 6: EMI Breakdown (eligible only) ──────────────────────────
        if eligible and emi:
            lines.append("─" * 60)
            lines.append("SECTION 6 — EMI BREAKDOWN")
            lines.append("─" * 60)
            lines.append(f"Principal Amount : ₹{emi.get('principal', 0):,.0f}")
            lines.append(f"Interest Rate    : {emi.get('annual_rate')}% p.a.")
            lines.append(f"Tenure           : {emi.get('tenure_years')} years ({emi.get('tenure_months')} months)")
            lines.append(f"Monthly EMI      : ₹{emi.get('monthly_emi', 0):,.0f}")
            lines.append(f"Total Interest   : ₹{emi.get('total_interest', 0):,.0f}")
            lines.append(f"Total Payable    : ₹{emi.get('total_amount_payable', 0):,.0f}")
            lines.append(f"Interest Ratio   : {emi.get('interest_to_principal', 0)}% of principal")
            lines.append("")

            schedule = emi.get("amortization_schedule") or []
            if schedule:
                lines.append("Year-wise Amortization:")
                lines.append(f"  {'Year':<6} {'Principal Paid':>15} {'Interest Paid':>14} {'Total Paid':>11} {'Balance':>12}")
                lines.append(f"  {'─'*6} {'─'*15} {'─'*14} {'─'*11} {'─'*12}")
                for row in schedule:
                    lines.append(
                        f"  {row['year']:<6} "
                        f"₹{row['principal_paid']:>13,.0f} "
                        f"₹{row['interest_paid']:>12,.0f} "
                        f"₹{row['total_paid']:>9,.0f} "
                        f"₹{row['closing_balance']:>10,.0f}"
                    )
                lines.append("")

        # ── Footer ────────────────────────────────────────────────────────────
        lines.append("=" * 60)
        lines.append("DISCLAIMER")
        lines.append("=" * 60)
        lines.append("This report is generated by an AI system for informational")
        lines.append("purposes only. Final loan approval is subject to the lending")
        lines.append("institution's terms, physical document verification, and")
        lines.append("internal credit policies. Mock data used for CIBIL, bank")
        lines.append("statements, and employment — replace with live APIs in")
        lines.append("production.")
        lines.append("=" * 60)

        report = "\n".join(lines)
        logger.info("Report generated successfully")
        return report

    except Exception as e:
        logger.error(f"Report generation failed: {e}", exc_info=True)
        return "Report generation failed. Please try again."