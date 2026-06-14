from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, validator
from typing import Optional
import logging

from agent.graph import run_agent

logger = logging.getLogger(__name__)

loan_router = APIRouter()


# ── Request Model ─────────────────────────────────────────────────────────────
class LoanEligibilityRequest(BaseModel):
    name:              str
    dob:               str    # format: DD/MM/YYYY
    pan:               str
    aadhaar:           Optional[str]
    loan_type:         str
    loan_amount:       float
    loan_tenure_years: int
    consent:           bool

    @validator("pan")
    def validate_pan(cls, v):
        import re
        v = v.upper().strip()
        if not re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$", v):
            raise ValueError("Invalid PAN format. Expected format: ABCDE1234F")
        return v

    @validator("loan_type")
    def validate_loan_type(cls, v):
        allowed = ["personal", "home", "car", "education"]
        if v.lower() not in allowed:
            raise ValueError(f"loan_type must be one of: {allowed}")
        return v.lower()

    @validator("loan_amount")
    def validate_loan_amount(cls, v):
        if v <= 0:
            raise ValueError("loan_amount must be greater than 0")
        return v

    @validator("loan_tenure_years")
    def validate_tenure(cls, v):
        if v <= 0 or v > 30:
            raise ValueError("loan_tenure_years must be between 1 and 30")
        return v

    @validator("aadhaar")
    def validate_aadhaar(cls, v):
        if v is None:
            return v
        import re
        v = v.strip()
        if not re.match(r"^\d{12}$", v):
            raise ValueError("Invalid Aadhaar format. Must be 12 digits")
        return v


# ── Health ────────────────────────────────────────────────────────────────────
@loan_router.get("/health")
async def health():
    return {
        "status": True,
        "message": "Loan eligibility service is running"
    }


# ── Main Endpoint ─────────────────────────────────────────────────────────────
@loan_router.post("/check-eligibility")
async def check_eligibility(request: LoanEligibilityRequest):
    try:
        # ── Consent check ─────────────────────────────────────────────────────
        if not request.consent:
            return JSONResponse(
                status_code=200,
                content={
                    "status": False,
                    "message": "User consent is required to proceed"
                }
            )

        logger.info(
            f"Eligibility request | PAN: {request.pan} | "
            f"loan: {request.loan_type} | amount: {request.loan_amount}"
        )

        # ── Run agent ─────────────────────────────────────────────────────────
        result = await run_agent(
            name=request.name,
            pan=request.pan,
            aadhaar=request.aadhaar,
            loan_type=request.loan_type,
            loan_amount=request.loan_amount,
            loan_tenure_years=request.loan_tenure_years
        )

        return JSONResponse(
            status_code=200,
            content={
                "status": True,
                "message": "Eligibility check completed",
                "data": result
            }
        )

    except Exception as e:
        logger.error(f"Eligibility check error: {e}", exc_info=True)
        return JSONResponse(
            status_code=200,
            content={
                "status": False,
                "message": f"Something went wrong: {str(e)}"
            }
        )