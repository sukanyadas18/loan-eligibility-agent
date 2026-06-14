import json
import logging
import os

logger = logging.getLogger(__name__)

# Load mock loan products once at startup
PRODUCTS_FILE = os.path.join(os.path.dirname(__file__), "../../data/mock_loan_products.json")

try:
    with open(PRODUCTS_FILE, "r") as f:
        ALL_PRODUCTS = json.load(f)
    logger.info(f"Loaded {len(ALL_PRODUCTS)} loan products from mock DB")
except Exception as e:
    logger.error(f"Failed to load loan products: {e}")
    ALL_PRODUCTS = []


def suggest_loan_products(
    financial_profile: dict,
    eligibility_result: dict
) -> list:
    """
    Matches user profile to suitable loan products.
    Returns top 3 matching products sorted by interest rate.
    """
    try:
        loan_type       = (financial_profile.get("loan_type") or "personal").lower()
        verified_income = eligibility_result.get("verified_income") or financial_profile.get("monthly_income") or 0
        loan_amount     = financial_profile.get("loan_amount_requested") or 0
        tenure_years    = financial_profile.get("loan_tenure_years") or 1

        logger.info(f"Matching products | type={loan_type} | income={verified_income} | amount={loan_amount}")

        matched = []

        for product in ALL_PRODUCTS:
            # ── Filter 1: Loan type must match ───────────────────────────────
            if product.get("loan_type", "").lower() != loan_type:
                continue

            # ── Filter 2: Income must meet product minimum ────────────────────
            if verified_income < product.get("min_income", 0):
                continue

            # ── Filter 3: Requested amount must not exceed product max ────────
            if loan_amount > product.get("max_loan", float("inf")):
                continue

            # ── Filter 4: Tenure must be within product limit ─────────────────
            if tenure_years > product.get("max_tenure", 0):
                continue

            # ── Calculate EMI for this product ────────────────────────────────
            emi = _calculate_emi(
                principal=loan_amount,
                annual_rate=product.get("interest_rate", 10),
                tenure_years=tenure_years
            )

            matched.append({
                "bank_name":        product.get("bank_name"),
                "product_name":     product.get("product_name"),
                "loan_type":        product.get("loan_type"),
                "interest_rate":    product.get("interest_rate"),
                "processing_fee":   product.get("processing_fee"),
                "max_tenure":       product.get("max_tenure"),
                "max_loan":         product.get("max_loan"),
                "special_features": product.get("special_features"),
                "monthly_emi":      emi
            })

        # ── Sort by interest rate (lowest first) ──────────────────────────────
        matched = sorted(matched, key=lambda x: x["interest_rate"])

        # ── Return top 3 ──────────────────────────────────────────────────────
        top3 = matched[:3]

        if not top3:
            logger.warning(f"No products matched for loan_type={loan_type}, falling back to all type products")
            top3 = _fallback_products(loan_type, loan_amount, tenure_years)

        logger.info(f"Matched {len(top3)} products for user")
        return top3

    except Exception as e:
        logger.error(f"Product suggestion failed: {e}", exc_info=True)
        return []


# ── Helpers ───────────────────────────────────────────────────────────────────
def _calculate_emi(principal: float, annual_rate: float, tenure_years: int) -> float:
    """
    Standard EMI formula.
    EMI = P * r * (1+r)^n / ((1+r)^n - 1)
    """
    if principal <= 0 or tenure_years <= 0:
        return 0.0

    r = annual_rate / (12 * 100)
    n = tenure_years * 12

    if r == 0:
        return round(principal / n, 2)

    emi = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return round(emi, 2)


def _fallback_products(loan_type: str, loan_amount: float, tenure_years: int) -> list:
    """
    If no product matches all filters, return all products
    of that loan type without income/amount filtering.
    Gives user something to see even in edge cases.
    """
    fallback = []
    for product in ALL_PRODUCTS:
        if product.get("loan_type", "").lower() != loan_type:
            continue

        emi = _calculate_emi(
            principal=loan_amount,
            annual_rate=product.get("interest_rate", 10),
            tenure_years=tenure_years
        )

        fallback.append({
            "bank_name":        product.get("bank_name"),
            "product_name":     product.get("product_name"),
            "loan_type":        product.get("loan_type"),
            "interest_rate":    product.get("interest_rate"),
            "processing_fee":   product.get("processing_fee"),
            "max_tenure":       product.get("max_tenure"),
            "max_loan":         product.get("max_loan"),
            "special_features": product.get("special_features"),
            "monthly_emi":      emi
        })

    return sorted(fallback, key=lambda x: x["interest_rate"])[:3]