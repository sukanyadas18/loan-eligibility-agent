import json
import logging
import os

logger = logging.getLogger(__name__)

# ── Load mock data once at startup ────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(__file__))

def _load(filename: str) -> dict:
    path = os.path.join(BASE_DIR, "data", filename)
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load {filename}: {e}")
        return {}

CIBIL_DB      = _load("mock_cibil.json")
BANK_DB       = _load("mock_bank_statements.json")
EMPLOYMENT_DB = _load("mock_employment.json")
KYC_DB        = _load("mock_kyc.json")


# ── Helper: PAN → person key ──────────────────────────────────────────────────
def _get_person_key(pan: str) -> str:
    """Maps PAN to mock DB key via mock_kyc.json"""
    pan = pan.upper().strip()
    kyc = KYC_DB.get(pan, {})
    name = kyc.get("name", "")
    return name.lower().replace(" ", "_")


# ── CIBIL Report ──────────────────────────────────────────────────────────────
def get_cibil_report(pan: str) -> dict:
    """
    MOCK: replace with TransUnion CIBIL API in production
    POST https://api.cibil.com/v2/creditreport
    headers: { Authorization: Bearer <token> }
    body: { pan, dob, consent_id }
    """
    try:
        key = _get_person_key(pan)
        if key in CIBIL_DB:
            logger.info(f"CIBIL report found for key: {key}")
            return CIBIL_DB[key]

        logger.warning(f"PAN {pan} not in mock CIBIL DB — returning default good profile")
        return _default_cibil()

    except Exception as e:
        logger.error(f"get_cibil_report failed: {e}")
        return _default_cibil()


def _default_cibil() -> dict:
    return {
        "score": 720,
        "score_band": "good",
        "active_loans": [],
        "total_outstanding": 0,
        "monthly_emi_obligations": 0,
        "credit_cards": 0,
        "credit_card_outstanding": 0,
        "dpd_history": "000000000000",
        "enquiries_last_6_months": 1,
        "oldest_account_years": 2
    }


# ── Bank Statement Analysis ───────────────────────────────────────────────────
def get_bank_statement_analysis(pan: str) -> dict:
    """
    MOCK: replace with Setu AA / Perfios Account Aggregator API in production
    POST https://api.setu.co/api/v1/aa/consent
    User consents → you receive 12 months categorized transactions
    """
    try:
        key = _get_person_key(pan)
        if key in BANK_DB:
            logger.info(f"Bank analysis found for key: {key}")
            data = BANK_DB[key]
            return data.get("derived", data)

        logger.warning(f"PAN {pan} not in mock bank DB — returning default")
        return _default_bank()

    except Exception as e:
        logger.error(f"get_bank_statement_analysis failed: {e}")
        return _default_bank()


def _default_bank() -> dict:
    return {
        "average_monthly_salary": 0,
        "salary_consistency": "unknown",
        "average_emi_outflow": 0,
        "average_balance": 0,
        "balance_drops_below_5k": 0,
        "total_credits_6months": 0,
        "total_debits_6months": 0
    }


# ── Employment Data ───────────────────────────────────────────────────────────
def get_employment_data(pan: str) -> dict:
    """
    MOCK: replace with one of these in production:
    - Salaried:      EPFO API → UAN lookup → employer + salary
    - Self-employed: GST API  → turnover | ITR API → declared income
    POST https://api.epfo.gov.in/uan/verify
    """
    try:
        key = _get_person_key(pan)
        if key in EMPLOYMENT_DB:
            logger.info(f"Employment data found for key: {key}")
            return EMPLOYMENT_DB[key]

        logger.warning(f"PAN {pan} not in mock employment DB — returning default")
        return _default_employment()

    except Exception as e:
        logger.error(f"get_employment_data failed: {e}")
        return _default_employment()


def _default_employment() -> dict:
    return {
        "employment_type": "salaried",
        "employer_name": "Unknown",
        "designation": "Unknown",
        "joining_date": None,
        "monthly_salary": 0,
        "uan_verified": False,
        "epfo_member": False
    }