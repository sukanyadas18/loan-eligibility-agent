import requests
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

SANDBOX_API_KEY    = os.getenv("SANDBOX_API_KEY")
SANDBOX_API_SECRET = os.getenv("SANDBOX_API_SECRET")
SANDBOX_BASE_URL = "https://test-api.sandbox.co.in"

# ── Auth token (cached per session) ──────────────────────────────────────────
_auth_token = None

def _get_auth_token() -> str:
    """
    Authenticates with sandbox.co.in and returns bearer token.
    Token is cached in memory — re-fetched only if missing.
    """
    global _auth_token
    if _auth_token:
        return _auth_token

    try:
        url = f"{SANDBOX_BASE_URL}/authenticate"
        headers = {
            "x-api-key":     SANDBOX_API_KEY,
            "x-api-secret":  SANDBOX_API_SECRET,   # ← add this
            "x-api-version": "1.0",
            "Content-Type":  "application/json"
        }
        response = requests.post(url, headers=headers, json={})
        response.raise_for_status()

        data = response.json()
        _auth_token = data.get("access_token")

        if not _auth_token:
            raise ValueError("No access_token in sandbox auth response")

        logger.info("Sandbox auth token obtained successfully")
        return _auth_token

    except Exception as e:
        logger.error(f"Sandbox authentication failed: {e}")
        raise RuntimeError(f"Sandbox authentication failed: {str(e)}")


def _get_headers() -> dict:
    token = _get_auth_token()
    return {
        "Authorization":  token,
        "x-api-key":      SANDBOX_API_KEY,
        "x-api-version":  "1.0",
        "Content-Type":   "application/json"
    }


# ── PAN Verification ──────────────────────────────────────────────────────────
def verify_pan(pan: str, name: str = "", dob: str = "") -> dict:
    """
    Real API call to sandbox.co.in PAN verification.
    Verifies PAN number — returns name, DOB, Aadhaar seeding status.
    Endpoint: POST /kyc/pan/verify
    """
    try:
        logger.info(f"Verifying PAN via sandbox.co.in: {pan}")

        url = f"{SANDBOX_BASE_URL}/kyc/pan/verify"
        payload = {
        "@entity":          "in.co.sandbox.kyc.pan_verification.request",
        "pan":              pan.upper().strip(),
        "name_as_per_pan":  name,           # ← required now
        "date_of_birth":    dob,            # ← required, format DD/MM/YYYY
        "consent":          "Y",
        "reason":           "Loan eligibility verification"
    }

        response = requests.post(
            url,
            headers=_get_headers(),
            json=payload,
            timeout=10
        )
        response.raise_for_status()

        data = response.json()
        logger.info(f"PAN verification response: {data}")

        # ── Parse response ────────────────────────────────────────────────────
        result = data.get("data", {})

        return {
            "pan":                  pan.upper(),
            "verified":             result.get("status") == "valid",
            "name":                 result.get("name_as_per_pan", None),
            "category":             result.get("category", None),
            "name_match":           result.get("name_as_per_pan_match", False),
            "dob_match":            result.get("date_of_birth_match", False),
            "aadhaar_seeding":      result.get("aadhaar_seeding_status", "n"),
            "status":               result.get("status", "unknown"),
            "source":               "sandbox.co.in"
        }

    except requests.exceptions.Timeout:
        logger.error("PAN verification timed out")
        return _fallback_pan(pan, "timeout")

    except requests.exceptions.HTTPError as e:
        logger.error(f"PAN verification HTTP error: {e}")
        return _fallback_pan(pan, str(e))

    except Exception as e:
        logger.error(f"PAN verification failed: {e}", exc_info=True)
        return _fallback_pan(pan, str(e))


def _fallback_pan(pan: str, reason: str) -> dict:
    """Returns a safe fallback if sandbox API is down"""
    logger.warning(f"PAN verification fallback used. Reason: {reason}")
    return {
        "pan":             pan.upper(),
        "verified":        False,
        "name":            None,
        "category":        None,
        "name_match":      False,
        "dob_match":       False,
        "aadhaar_seeding": "n",
        "status":          "unverified",
        "source":          "fallback",
        "error":           reason
    }


# ── Aadhaar Verification ──────────────────────────────────────────────────────
def verify_aadhaar(aadhaar: str) -> dict:
    """
    Real API call to sandbox.co.in Aadhaar verification.
    Verifies if Aadhaar number is valid and linked to mobile.
    Endpoint: POST /kyc/aadhaar/verify
    """
    try:
        logger.info(f"Verifying Aadhaar via sandbox.co.in: {aadhaar[:4]}XXXXXXXX")

        url = f"{SANDBOX_BASE_URL}/kyc/aadhaar/verify"
        payload = {
            "@entity":  "in.co.sandbox.kyc.aadhaar_verification.request",
            "aadhaar":  aadhaar.strip(),
            "consent":  "Y",
            "reason":   "Loan eligibility verification"
        }

        response = requests.post(
            url,
            headers=_get_headers(),
            json=payload,
            timeout=10
        )
        response.raise_for_status()

        data = response.json()
        logger.info("Aadhaar verification response received")

        result = data.get("data", {})

        return {
            "aadhaar":          aadhaar[:4] + "XXXXXXXX",  # mask for logs
            "verified":         result.get("status") == "valid",
            "name":             result.get("name", None),
            "dob":              result.get("dob", None),
            "gender":           result.get("gender", None),
            "state":            result.get("state", None),
            "mobile_linked":    result.get("mobile_hash", None) is not None,
            "status":           result.get("status", "unknown"),
            "source":           "sandbox.co.in"
        }

    except requests.exceptions.Timeout:
        logger.error("Aadhaar verification timed out")
        return _fallback_aadhaar(aadhaar, "timeout")

    except requests.exceptions.HTTPError as e:
        logger.error(f"Aadhaar verification HTTP error: {e}")
        return _fallback_aadhaar(aadhaar, str(e))

    except Exception as e:
        logger.error(f"Aadhaar verification failed: {e}", exc_info=True)
        return _fallback_aadhaar(aadhaar, str(e))


def _fallback_aadhaar(aadhaar: str, reason: str) -> dict:
    """Returns safe fallback if sandbox API is down"""
    logger.warning(f"Aadhaar verification fallback used. Reason: {reason}")
    return {
        "aadhaar":       aadhaar[:4] + "XXXXXXXX",
        "verified":      False,
        "name":          None,
        "dob":           None,
        "gender":        None,
        "state":         None,
        "mobile_linked": False,
        "status":        "unverified",
        "source":        "fallback",
        "error":         reason
    }